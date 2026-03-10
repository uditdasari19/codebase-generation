from ast_hopping_impl.globals.hoptree import get_hoptree
from ast_hopping_impl.models.hoptree import HopTree
from ast_hopping_impl.globals.context import get_current_repo_id
from typing import List, Dict, Tuple
from langchain_core.tools import StructuredTool
import math
import mmh3

from ast_hopping_impl.semantic.embedding_utils import get_openai_embeddings
from ast_hopping_impl.semantic.index_utils import get_or_create_index

def calculate_token_stats(hoptree: HopTree) -> Tuple[Dict[str, int], Dict[str, int], float]:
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

async def search_handle(hoptree: HopTree, query: str, top_k: int = 10) -> List[str]:
    query_tokens = query.lower().split()

    # --- BM25 path ---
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
    print(f"[BM25] Found {len(bm25_set)} handles: {bm25_set}")

    # --- Pinecone semantic path ---
    try:
        query_vector = await get_openai_embeddings([query])
        index = get_or_create_index()
        pinecone_result = index.query(
            vector=query_vector[0],
            top_k=top_k,
            include_metadata=True,
            # filter={"current_repo_id": get_current_repo_id()}
        )
        semantic_ids = [
            match["metadata"]["handle_id"]
            for match in pinecone_result["matches"]
            if "handle_id" in match["metadata"]
        ]
        semantic_set = set(semantic_ids)
        print(f"[Semantic Search] Found {len(semantic_set)} handles: {semantic_set}")
    except Exception as e:
        print(f"[Semantic Search Error] {e}")
        semantic_ids = []
        semantic_set = set()

    # --- Merge both ---
    merged_results = list(bm25_set.union(semantic_set))
    print(f"[Merged] Total unique handles: {len(merged_results)}")

    return merged_results[:top_k]


# Register tool
search_handle_tool = StructuredTool.from_function(
    coroutine=lambda query, top_k=10: search_handle(get_hoptree(), query, top_k),
    name="search_handle_tool",
    description="Search for handles matching a query using both keyword relevance (BM25) and semantic similarity."
)
