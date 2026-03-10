import os
import asyncio
from dotenv import load_dotenv
from openai import AsyncOpenAI
from langchain_text_splitters import RecursiveCharacterTextSplitter

from ast_hopping_impl.models.handle import Handle
from ast_hopping_impl.models.hoptree import HopTree
from ast_hopping_impl.semantic.index_utils import get_or_create_index
from ast_hopping_impl.globals.context import get_current_repo_id

# Load env and initialize async OpenAI client
load_dotenv()
client = AsyncOpenAI(api_key=os.getenv("OPENAI_API_KEY"))

async def get_openai_embeddings(texts: list[str]) -> list[list[float]]:
    """Asynchronously get embeddings for a batch of texts."""
    if not texts:
        return []
        
    # Clean texts to avoid embedding issues
    clean_texts = []
    for text in texts:
        if not text or not text.strip():
            clean_texts.append(" ")  # Use space instead of empty string
        else:
            # Limit text length to avoid API issues
            clean_text = text.strip()[:8000]  # OpenAI has ~8192 token limit
            clean_texts.append(clean_text)
    
    try:
        response = await client.embeddings.create(
            input=clean_texts,
            model="text-embedding-ada-002"
        )
        
        embeddings = [r.embedding for r in response.data]
        
        # Validate embeddings
        valid_embeddings = []
        for i, embedding in enumerate(embeddings):
            if _validate_embedding(embedding, i):
                valid_embeddings.append(embedding)
            else:
                # Use zero vector as fallback
                print(f"[WARNING] Using zero vector for invalid embedding at index {i}")
                valid_embeddings.append([0.0] * 1536)
                
        return valid_embeddings
        
    except Exception as e:
        print(f"[ERROR] Failed to get OpenAI embeddings: {e}")
        # Return zero vectors as fallback
        return [[0.0] * 1536 for _ in clean_texts]

def _validate_embedding(embedding: list[float], index: int) -> bool:
    """Validate an embedding to prevent downstream issues"""
    import math
    
    if not isinstance(embedding, list):
        print(f"[ERROR] Embedding at index {index} is not a list")
        return False
        
    if len(embedding) != 1536:
        print(f"[ERROR] Embedding at index {index} has wrong dimension: {len(embedding)}")
        return False
        
    for i, val in enumerate(embedding):
        if not isinstance(val, (int, float)):
            print(f"[ERROR] Embedding value at {index}[{i}] is not a number")
            return False
        if math.isnan(val) or math.isinf(val):
            print(f"[ERROR] Embedding value at {index}[{i}] is NaN or infinite")
            return False
            
    return True

async def ingest_handle(handle: Handle, current_repo_id: str) -> list[dict]:
    if handle.level > 5:
        #print(f"[DEBUG] Skipping handle {handle.id} due to level > 5")
        return []

    splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
    chunks = splitter.split_text(handle.raw_content)
    chunked_texts = [chunk for chunk in chunks if chunk.strip()]

    if not chunked_texts:
        print(f"[DEBUG] No content to index for handle: {handle.id}")
        return []

    #print(f"[DEBUG] Chunking for handle: {handle.id} (level={handle.level})")

    embeddings = await get_openai_embeddings(chunked_texts)

    vectors = []
    for i, (chunk, embedding) in enumerate(zip(chunked_texts, embeddings)):
        vectors.append({
            "id": f"{handle.id}_{i}",
            "values": embedding,
            "metadata": {
                "handle_id": handle.id,
                "chunk_index": i,
                "text": chunk,
                "file_path": handle.id.split(":")[1],  # Extract file_path from handle_id
                "current_repo_id": current_repo_id,
            },
        })

    #print(f"[INFO] Indexed {len(vectors)} chunks for handle: {handle.id}")
    return vectors

async def ingest_single_file(file_hoptree: HopTree, current_repo_id: str):
    index = get_or_create_index()
    root_handles = file_hoptree.root_handles

    if len(root_handles) != 1:
        raise ValueError("Expected exactly one root handle for file.")

    to_process = []
    visited = set()

    def collect_handles(handle_id, level):
        if handle_id in visited or level > 5:
            return
        visited.add(handle_id)
        handle = file_hoptree.handles[handle_id]
        to_process.append((handle, level))
        for child_id in handle.child_ids:
            collect_handles(child_id, level + 1)

    collect_handles(root_handles[0], 0)

    # Parallel ingestion for all handles
    tasks = [
        ingest_handle(handle, current_repo_id=get_current_repo_id())
        for handle, _ in to_process
    ]
    results = await asyncio.gather(*tasks)
    vectors = [v for r in results for v in r]

    if vectors:
        index.upsert(vectors)
        print(f"[INFO] Indexed {len(vectors)} chunks for file: {file_hoptree.root_handles[0].split(':')[1]}")
    else:
        print("[INFO] No vectors to index.")

def remove_indexes_for_file(file_path: str):
    index = get_or_create_index()
    try:
        current_repo_id = get_current_repo_id()
        # Filter by both file_path and current_repo_id for safer deletion
        filter_dict = {"file_path": file_path}
        if current_repo_id:
            filter_dict["current_repo_id"] = current_repo_id
            print(f"[INFO] Deleting Pinecone vectors for file_path: {file_path} in repo: {current_repo_id}")
        else:
            print(f"[WARNING] No current_repo_id available, deleting by file_path only: {file_path}")
            
        index.delete(filter=filter_dict)
        print(f"[INFO] Successfully deleted Pinecone vectors for file_path: {file_path}")
    except Exception as e:
        print(f"[ERROR] Failed to delete vectors for {file_path} - {e}")
