import asyncio
from ast_hopping_impl.semantic.embedding_utils import ingest_handle
from ast_hopping_impl.globals.hoptree import get_hoptree
from ast_hopping_impl.semantic.index_utils import get_or_create_index, safe_clear_index

# Limit concurrency
SEM = asyncio.Semaphore(10)

async def safe_ingest_handle(handle, current_repo_id: str):
    async with SEM:
        return await ingest_handle(handle, current_repo_id=current_repo_id)

async def ingest_all_handles(current_repo_id: str):
    hoptree = get_hoptree()
    print("🔄 Safely clearing index to avoid Pinecone API timeouts...")
    index = safe_clear_index()

    print("[INFO] Ingesting handles into Pinecone.")
    print("[DEBUG] Number of handles:", len(hoptree.handles))

    # Ingest each handle concurrently
    tasks = [
        safe_ingest_handle(handle, current_repo_id)
        for handle in hoptree.handles.values()
    ]
    all_results = await asyncio.gather(*tasks)

    # Flatten results: List[List[dict]] -> List[dict]
    vectors = [v for result in all_results for v in result]

    if vectors:
        # Smart batching to stay under 2MB limit
        batch_size = _calculate_optimal_batch_size(vectors)
        print(f"[INFO] Using batch size of {batch_size} vectors to stay under 2MB limit")
        
        total_batches = (len(vectors) + batch_size - 1) // batch_size
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i+batch_size]
            batch_num = (i // batch_size) + 1
            
            try:
                index.upsert(batch)
                print(f"[INFO] Upserted batch {batch_num}/{total_batches}: {len(batch)} vectors")
            except Exception as e:
                if "exceeds the maximum supported size" in str(e):
                    # If still too large, try smaller batch
                    smaller_batch_size = max(1, batch_size // 2)
                    print(f"[WARNING] Batch too large, retrying with size {smaller_batch_size}")
                    _upsert_with_smaller_batches(index, batch, smaller_batch_size)
                else:
                    print(f"[ERROR] Failed to upsert batch {batch_num}: {e}")
                    raise
        
        print(f"[INFO] Successfully upserted {len(vectors)} vectors to Pinecone in {total_batches} batches.")
    else:
        print("[INFO] No vectors to upsert.")

def _calculate_optimal_batch_size(vectors: list) -> int:
    """Calculate optimal batch size to stay under 2MB limit"""
    if not vectors:
        return 1
    
    # Estimate size of one vector (1536 floats + metadata + JSON overhead)
    sample_vector = vectors[0]
    
    # Rough estimation:
    # - 1536 floats * 8 bytes (JSON number) = ~12KB
    # - Metadata text = ~1-2KB  
    # - JSON overhead = ~1KB
    # Total per vector ≈ 15KB
    estimated_size_per_vector = 15 * 1024  # 15KB
    
    # Leave some safety margin (use 1.5MB instead of 2MB)
    max_batch_size_bytes = 1.5 * 1024 * 1024  # 1.5MB
    
    optimal_batch_size = int(max_batch_size_bytes / estimated_size_per_vector)
    
    # Ensure reasonable bounds
    return max(1, min(optimal_batch_size, 50))  # Between 1 and 50 vectors

def _upsert_with_smaller_batches(index, vectors: list, batch_size: int):
    """Recursively upsert with smaller batches if needed"""
    for i in range(0, len(vectors), batch_size):
        small_batch = vectors[i:i+batch_size]
        try:
            index.upsert(small_batch)
            print(f"[INFO] Small batch upserted: {len(small_batch)} vectors")
        except Exception as e:
            if "exceeds the maximum supported size" in str(e) and batch_size > 1:
                # Go even smaller
                _upsert_with_smaller_batches(index, small_batch, max(1, batch_size // 2))
            else:
                print(f"[ERROR] Failed even with small batch: {e}")
                raise

    print("[DONE] Semantic vector ingestion completed.")
