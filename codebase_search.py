#!/usr/bin/env python3
"""
Codebase Semantic Search

This script provides a simple interface to semantically search through your codebase.
It uses the same semantic search functionality found in the quick_edit feature, but
without performing any edits.
"""

import os
import json
import argparse
from typing import List, Dict, Union
import logging

# Import necessary functions from the existing codebase
# Assuming these modules are in the same directory structure as in paste.txt
from models import call_llm
from utils.index.semantic_search import get_search_instance
import re

def generate_search_queries(search_query: str) -> Dict[str, List[str]]:
    """
    Generate optimized semantic and regex search queries from the user's input query.
    
    Args:
        search_query: The user's search query
        
    Returns:
        Dictionary with 'regex' and 'semantic' lists of search queries
    """
    # Developer prompt for generating search queries
    developer_prompt = """
    You are an expert software engineer tasked with finding relevant code in a codebase.

    Given a search request, generate TWO TYPES OF SEARCH QUERIES:
    
    1. REGEX PATTERNS: Create precise regex patterns to match specific code constructs
       - These should be valid regular expressions that can be used for exact matching
       - Focus on class names, function signatures, variable definitions, imports, etc.
    
    2. SEMANTIC QUERIES: Create natural language queries for semantic search
       - These should describe concepts and functionality in plain language
       - Focus on the purpose, behavior, and relationships of code elements
       - Use descriptive phrases that capture the meaning rather than exact syntax
    
    Output a JSON object with two arrays:
    
    {
        "regex": [
            "regex pattern 1", 
            "regex pattern 2",
            "..."
        ],
        "semantic": [
            "semantic query 1",
            "semantic query 2",
            "..."
        ]
    }
    
    Aim for 3-5 queries of each type that will thoroughly search the codebase.
    """
    
    # Call the model to generate search queries
    query_response = call_llm(
        developer_prompt=developer_prompt,
        user_prompt=f"Search Request: {search_query}",
        reasoning_effort="medium"
    )
    
    # Parse the response to extract queries
    try:
        queries = json.loads(query_response.strip())
        print(f"Generated {len(queries.get('regex', []))} regex patterns and {len(queries.get('semantic', []))} semantic queries")
        return queries
    except json.JSONDecodeError:
        print("Error parsing search queries, using default query")
        # If parsing fails, use simple default queries
        return {
            "regex": [
                r"class\s+\w+",
                r"def\s+\w+",
                r"import\s+\w+"
            ],
            "semantic": [search_query]
        }

def perform_semantic_search(queries: Union[List[str], Dict[str, List[str]]], top_k: int = 15) -> List[Dict]:
    """
    Performs semantic search and regex search on the codebase for the given queries.
    
    Args:
        queries: List of search queries or Dict with 'regex' and 'semantic' query lists
        top_k: Maximum number of results to return per query
        
    Returns:
        Combined list of search results
    """
    all_results = []
    
    # Get search instance
    search = get_search_instance()
    
    # Handle different query format types
    regex_patterns = []
    semantic_queries = []
    
    if isinstance(queries, dict):
        # Format with separate regex and semantic queries
        regex_patterns = queries.get('regex', [])
        semantic_queries = queries.get('semantic', [])
    else:
        # Treat all as semantic queries
        semantic_queries = queries
    
    # 1. Process regex patterns - use direct regex matching
    if regex_patterns:
        print("\nPERFORMING REGEX SEARCH:")
        for i, pattern in enumerate(regex_patterns):
            print(f"  {i+1}. Pattern: {pattern}")
            # Use regex to find matches in indexed files
            try:
                compiled_pattern = re.compile(pattern)
                matches = []
                
                # Search through the code chunks in the searcher
                for chunk in search.code_chunks:
                    if re.search(compiled_pattern, chunk.content):
                        matches.append({
                            'file_path': chunk.file_path,
                            'start_line': chunk.start_line,
                            'end_line': chunk.end_line,
                            'content': chunk.content,
                            'score': 1.0,  # Exact match gets maximum score
                            'match_type': 'regex'
                        })
                
                print(f"    Found {len(matches)} matches")
                all_results.extend(matches)
            except re.error as e:
                print(f"    Error in regex pattern: {str(e)}")
    
    # 2. Process semantic queries
    if semantic_queries:
        print("\nPERFORMING SEMANTIC SEARCH:")
        
        # Print search queries for debugging
        for i, query in enumerate(semantic_queries):
            print(f"  {i+1}. Query: {query}")
        
        # Create query dictionary
        query_dict = {f"query_{i}": query for i, query in enumerate(semantic_queries)}

        # Perform search with all queries at once (concurrent)
        results_dict = search.search(query_dict, top_k=top_k, min_score=0.6)
        
        # Process semantic search results
        for query_key, results in results_dict.items():
            query_idx = int(query_key.split('_')[1])
            query = semantic_queries[query_idx]
            print(f"  Results for: {query}")
            
            for result in results:
                # Add match type to result
                result['match_type'] = 'semantic'
                print(f"    {result['file_path']} (Lines {result['start_line']+1}-{result['end_line']+1}) - Score: {result['score']:.3f}")
                all_results.append(result)
    
    # 3. Deduplicate results
    deduplicated_results = []
    seen_locations = set()
    
    for result in all_results:
        # Create a unique identifier for this code snippet
        location_key = f"{result['file_path']}:{result['start_line']}-{result['end_line']}"
        
        # Only add if not already seen, or if this is a regex match (which we prioritize)
        if location_key not in seen_locations or result['match_type'] == 'regex':
            # If we've seen this location before, but this is a regex match, replace the previous entry
            if location_key in seen_locations:
                # Remove the previous semantic match
                deduplicated_results = [r for r in deduplicated_results 
                                      if f"{r['file_path']}:{r['start_line']}-{r['end_line']}" != location_key]
            
            seen_locations.add(location_key)
            deduplicated_results.append(result)
    
    # Sort results - regex matches first, then by score
    deduplicated_results.sort(key=lambda x: (-1 if x.get('match_type') == 'regex' else 0, -x['score']))
    
    # Print deduplicated and sorted results
    print(f"\nDEDUPLICATED RESULTS: {len(deduplicated_results)} unique results")
    for i, result in enumerate(deduplicated_results):
        match_type = result.get('match_type', 'unknown').upper()
        print(f"\n{i+1}. [{match_type}] {result['file_path']} (Lines {result['start_line']+1}-{result['end_line']+1}) - Score: {result['score']:.3f}")
        print("---")
        print(result['content'])
        print("---")
    
    return deduplicated_results




def summarize_results(search_query: str, results: List[Dict]) -> str:
    """
    Generate an improved summary of the search results, with cleaner file paths.
    
    Args:
        search_query: The original search query
        results: The search results
        
    Returns:
        A detailed summary of what was found
    """
    if not results:
        return "No results found for the search query."
    
    # Clean file paths by removing the snapshot prefix
    for result in results:
        if 'file_path' in result:
            # Remove the snapshot prefix from file paths
            path_parts = result['file_path'].split('/')
            try:
                # Find the index after "snapshot_XXXXXXXXX"
                snapshot_index = next(i for i, part in enumerate(path_parts) if part.startswith("snapshot_"))
                result['clean_path'] = '/'.join(path_parts[snapshot_index + 1:])
            except (StopIteration, IndexError):
                # If we can't find the pattern, keep the original path
                result['clean_path'] = result['file_path']
    
    # Developer prompt for summarizing search results
    developer_prompt = """
    You are an expert software engineer tasked with summarizing search results for code.
    
    Given a search query and code snippets from the search results, provide an informative summary that:
    
    1. Identifies the main components, functions, or patterns found and their exact file locations
    2. Explains clearly how these components relate to the search query with specific code examples
    3. Highlights the most important implementation details (e.g., "uses number % 2 == 0 pattern")
    4. Makes connections between the results when relevant
    5. Provides a brief assessment of the quality and completeness of the implementation
    
    Your summary should be 4-6 sentences, focus on technical details, and include EXACT file paths 
    of where the relevant code was found.
    """
    
    # Prepare the top results for summarization, including clean file paths
    top_results = results[:5]  # Use top 5 results for summary
    results_text = "\n\n".join([
        f"File: {result['clean_path']} (Lines {result['start_line']+1}-{result['end_line']+1})\n```\n{result['content']}\n```"
        for result in top_results
    ])
    
    # Call the model to generate the summary
    summary_response = call_llm(
        developer_prompt=developer_prompt,
        user_prompt=f"""
        Search Query: {search_query}
        
        Search Results:
        {results_text}
        """,
        reasoning_effort="high"  # Increased reasoning effort for better summaries
    )
    
    return summary_response.strip()




def semantic_codebase_search(query: str, top_k: int = 15):
    """
    Perform a semantic search through the codebase and summarize the results.
    
    Args:
        query: The search query
        top_k: Maximum number of results to return per query
    """
    # Generate search queries
    queries = generate_search_queries(query)
    
    # Perform semantic search
    results = perform_semantic_search(queries, top_k=top_k)
    
    if results:
        summary = summarize_results(query, results)
        logging.info(summary)
        return summary

def main():
    parser = argparse.ArgumentParser(description='Semantically search through your codebase')
    parser.add_argument('query', type=str, help='Search query')
    parser.add_argument('--top-k', type=int, default=15, help='Maximum number of results to return per query')
    parser.add_argument('--summarize', action='store_true', help='Generate a summary of the search results')
    args = parser.parse_args()
    
    print(f"Searching for: {args.query}")
    from utils.timemachine.snapshot import create_snapshot
    create_snapshot("/mnt/c/codebase-generation/tests/test_codebase", force=True)
    # Generate search queries
    queries = generate_search_queries(args.query)
    
    # Perform semantic search
    results = perform_semantic_search(queries, top_k=args.top_k)
    
    if results:
        print("\n--- SEARCH SUMMARY ---")
        summary = summarize_results(args.query, results)
        print(summary)

if __name__ == "__main__":
    main()