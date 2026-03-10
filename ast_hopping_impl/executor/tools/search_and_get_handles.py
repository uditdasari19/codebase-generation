from ast_hopping_impl.globals.hoptree import get_hoptree
from ast_hopping_impl.models.hoptree import HopTree
from ast_hopping_impl.globals.context import get_current_repo_id
from typing import List, Dict, Tuple, Any, Optional
from langchain_core.tools import StructuredTool
import math
import mmh3

from ast_hopping_impl.semantic.embedding_utils import get_openai_embeddings
from ast_hopping_impl.semantic.index_utils import get_or_create_index


def calculate_token_stats(hoptree: HopTree) -> Tuple[Dict[str, int], Dict[str, int], float]:
    """Calculate token statistics for BM25 scoring."""
    token_counts = {}
    total_tokens = 0
    handle_token_counts = {}

    for handle_id, handle in hoptree.handles.items():
        tokens = handle.identifier_prefix
        fingerprint_repr = [handle.token_fingerprint.hex()[:8]] if handle.token_fingerprint else []
        all_tokens = tokens + fingerprint_repr
        handle_token_counts[handle_id] = len(all_tokens)
        total_tokens += len(all_tokens)
        for token in all_tokens:
            token_counts[token] = token_counts.get(token, 0) + 1

    avg_doc_len = total_tokens / max(1, len(hoptree.handles))
    return token_counts, handle_token_counts, avg_doc_len


def calculate_idfs(query_tokens: List[str], token_counts: Dict[str, int], n_docs: int) -> Dict[str, float]:
    """Calculate IDF scores for query tokens."""
    idfs = {}
    for token in query_tokens:
        n_docs_with_token = token_counts.get(token, 0)
        idf = math.log(1 + (n_docs - n_docs_with_token + 0.5) / (n_docs_with_token + 0.5))
        idfs[token] = idf
    return idfs


def calculate_bm25_score(
    handle,
    query_tokens: List[str],
    idfs: Dict[str, float],
    doc_len: int,
    avg_doc_len: float,
    k1: float = 1.5,
    b: float = 0.75
) -> float:
    """Calculate BM25 score for a handle given query tokens."""
    score = 0
    handle_tokens = handle.identifier_prefix
    fingerprint_match = 0
    if handle.token_fingerprint:
        for token in query_tokens:
            token_hash = mmh3.hash_bytes(token.encode())
            if token_hash[:2] == handle.token_fingerprint[:2]:
                fingerprint_match += 0.5

    for q_token in query_tokens:
        tf = sum(1 for token in handle_tokens if q_token.lower() in token.lower())
        numerator = tf * (k1 + 1)
        denominator = tf + k1 * (1 - b + b * doc_len / avg_doc_len)
        score += idfs.get(q_token, 0) * (numerator / max(denominator, 0.001))

    score += fingerprint_match
    if any(token.lower() in handle.qualified_name.lower() for token in query_tokens):
        score *= 1.5

    return score


def get_handle_details(hoptree: HopTree, handle_id: str, return_raw_content: bool = False) -> Optional[Dict[str, Any]]:
    """Get detailed information about a single handle."""
    if handle_id not in hoptree.handles:
        return None
        
    handle = hoptree.handles[handle_id]
    
    # Convert handle to dictionary
    handle_dict = {
        "id": handle.id,
        "type": handle.element_type,
        "name": handle.qualified_name,
        "signature": handle.signature,
        "docstring": handle.docstring_summary,
        "parent_id": handle.parent_id,
        "byte_span": {
            "start": handle.byte_span[0] if handle.byte_span else None,
            "end": handle.byte_span[1] if handle.byte_span else None
        },
        "identifier_prefix": handle.identifier_prefix,
        "token_fingerprint": handle.token_fingerprint.hex() if handle.token_fingerprint else None,
        "child_ids": handle.child_ids
    }
    
    # Include raw content only if requested
    if return_raw_content and handle.raw_content is not None:
        handle_dict["raw_content"] = handle.raw_content
    
    return handle_dict


async def search_and_get_handles_batch(
    hoptree: HopTree, 
    query: str, 
    top_k: int = 10, 
    return_raw_content: bool = False
) -> Dict[str, Any]:
    """
    Search for handles matching a query and automatically get their details in one operation.
    
    This combines the functionality of search_handle_tool and get_handle_tool into a single
    efficient batch operation that:
    1. Searches for handles using both BM25 keyword matching and semantic similarity
    2. Automatically retrieves detailed information for all found handles
    3. Returns everything in a structured format
    
    Args:
        hoptree: The HopTree containing all handles
        query: Natural language query to search for code elements
        top_k: Maximum number of handles to return (default: 10)
        return_raw_content: Whether to include raw source code (default: False)
        
    Returns:
        Dictionary containing:
        - search_query: The original query used for searching
        - total_found: Number of handles found by the search
        - handles: Dict mapping handle_id -> detailed handle information
        - search_methods_used: List of search methods that found results
        - not_found: List of handle IDs that were found in search but couldn't be retrieved (should be empty)
    """
    query_tokens = query.lower().split()
    search_methods_used = []

    # --- BM25 keyword search ---
    token_counts, handle_token_counts, avg_doc_len = calculate_token_stats(hoptree)
    idfs = calculate_idfs(query_tokens, token_counts, len(hoptree.handles))

    bm25_scores = {}
    for handle_id, handle in hoptree.handles.items():
        doc_len = handle_token_counts[handle_id]
        score = calculate_bm25_score(handle, query_tokens, idfs, doc_len, avg_doc_len)
        bm25_scores[handle_id] = score

    bm25_results = sorted(bm25_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
    bm25_handle_ids = [handle_id for handle_id, _ in bm25_results]
    bm25_set = set(bm25_handle_ids)
    
    if bm25_set:
        search_methods_used.append("BM25_keyword_search")
    print(f"[BM25] Found {len(bm25_set)} handles: {bm25_set}")

    # --- Semantic search using Pinecone ---
    semantic_set = set()
    try:
        query_vector = await get_openai_embeddings([query])
        index = get_or_create_index()
        
        # Get current repo ID to filter results
        current_repo_id = get_current_repo_id()
        print(f"[Semantic Search] Using repo filter: {current_repo_id}")
        
        pinecone_result = index.query(
            vector=query_vector[0],
            top_k=top_k,
            include_metadata=True,
            filter={"current_repo_id": current_repo_id} if current_repo_id else None
        )
        semantic_ids = [
            match["metadata"]["handle_id"]
            for match in pinecone_result["matches"]
            if "handle_id" in match["metadata"]
        ]
        semantic_set = set(semantic_ids)
        if semantic_set:
            search_methods_used.append("semantic_similarity_search")
        print(f"[Semantic Search] Found {len(semantic_set)} handles: {semantic_set}")
    except Exception as e:
        print(f"[Semantic Search Error] {e}")

    # --- Merge results from both search methods ---
    all_found_handle_ids = list(bm25_set.union(semantic_set))[:top_k]
    print(f"[Combined Search] Total unique handles found: {len(all_found_handle_ids)}")

    # --- Get detailed information for all found handles ---
    handles_details = {}
    not_found = []
    
    for handle_id in all_found_handle_ids:
        handle_details = get_handle_details(hoptree, handle_id, return_raw_content)
        if handle_details is not None:
            handles_details[handle_id] = handle_details
        else:
            not_found.append(handle_id)
    
    return {
        "search_query": query,
        "total_found": len(handles_details),
        "handles": handles_details,
        "search_methods_used": search_methods_used,
        "not_found": not_found,
        "top_k_requested": top_k,
        "return_raw_content": return_raw_content
    }


# Register the combined tool
search_and_get_handles_tool = StructuredTool.from_function(
    coroutine=lambda query, top_k=10, return_raw_content=False: search_and_get_handles_batch(
        get_hoptree(), query, top_k, return_raw_content
    ),
    name="search_and_get_handles_tool",
    description="""
    Search for code elements and get their details in one efficient batch operation.
    
    This tool combines search and retrieval into a single call:
    1. Searches using both keyword matching (BM25) and semantic similarity
    2. Automatically retrieves detailed information for all found handles
    3. Returns everything in a structured format
    
    Args:
        query: Natural language description of what to find (e.g., "exponential method in Calculator class")
        top_k: Maximum number of results to return (default: 10)
        return_raw_content: Whether to include source code in results (default: False)
        
    Returns a dictionary with search results and detailed handle information.
    """,
    args_schema=None  # Will infer from function signature
) 