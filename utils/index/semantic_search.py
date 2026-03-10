import os
import numpy as np
from typing import List, Dict, Optional, Union
from sentence_transformers import SentenceTransformer
from dataclasses import dataclass
import torch
import concurrent.futures
from tqdm import tqdm
import pickle
import time
import threading
import logging


# Default config values
DEFAULT_MODEL_NAME = "intfloat/e5-large-v2"  # High-quality text embeddings model
DEFAULT_CHUNK_SIZE = 5  # Number of lines per chunk
DEFAULT_OVERLAP = 2  # Number of overlapping lines between chunks
DEFAULT_TOP_K = 10  # Default number of results to return
DEFAULT_MIN_SCORE = 0.3  # Minimum similarity score to include in results

# Global instance for singleton pattern
_GLOBAL_INSTANCE = None
_INSTANCE_LOCK = threading.Lock()

# Default cache directory to use for all instances unless explicitly overridden
DEFAULT_CACHE_DIR = ".semantic_search_cache"

def get_search_instance(
    model_name: str = DEFAULT_MODEL_NAME,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP,
    cache_dir: str = None,
    device: Optional[str] = None,
    force_new: bool = False,
    snapshot_id: str = None
) -> 'SemanticCodeSearch':
    """
    Get or create a global instance of SemanticCodeSearch.
    This ensures we have a single shared instance across the application.
    
    Args:
        model_name: Name of the embedding model
        chunk_size: Number of lines per chunk
        overlap: Number of overlapping lines
        cache_dir: Directory for cache files (if None, uses environment variable or default)
        device: Device to run on (cpu, cuda)
        force_new: Force creation of a new instance even if one exists
        snapshot_id: ID of a specific snapshot to search, if any
        
    Returns:
        A SemanticCodeSearch instance
    """
    global _GLOBAL_INSTANCE
    
    # Get cache directory with consistent defaults
    if cache_dir is None:
        cache_dir = os.environ.get("INDEX_NAMESPACE", DEFAULT_CACHE_DIR)
    # logging.info("cache_dir: ", cache_dir)
    
    # For snapshots, store in the main cache dir but with a unique filename prefix
    # This avoids creating multiple directories
    if snapshot_id:
        # Don't create a new directory, just set a prefix for filenames
        snapshot_prefix = f"snapshot_{snapshot_id}_"
        force_new = True  # Always create a new instance for snapshot search
    else:
        snapshot_prefix = ""
    
    # Check for existing instance with the same cache_dir
    with _INSTANCE_LOCK:
        
        if (_GLOBAL_INSTANCE is None or 
            force_new or 
            _GLOBAL_INSTANCE.cache_dir != cache_dir):
            
            _GLOBAL_INSTANCE = SemanticCodeSearch(
                model_name=model_name,
                chunk_size=chunk_size,
                overlap=overlap,
                cache_dir=cache_dir,
                device=device,
                file_prefix=snapshot_prefix
            )
            
            
    return _GLOBAL_INSTANCE

def index_file(file_path: str, base_dir: str = None) -> None:
    """
    Index a single file using the global search instance.
    
    Args:
        file_path: Path to the file to index
        base_dir: Base directory for indexing (defaults to file's directory)
    """
    # Determine base directory if not provided
    if base_dir is None:
        base_dir = os.path.dirname(file_path)
        
    # Get the global instance
    searcher = get_search_instance()
    
    # Index the file
    searcher.index_single_file(file_path, base_dir)

@dataclass
class CodeChunk:
    """Represents a chunk of code with its metadata"""
    file_path: str
    start_line: int
    end_line: int
    content: str
    embedding: Optional[np.ndarray] = None


class SemanticCodeSearch:
    """
    A semantic code search engine that uses embeddings to find relevant code.
    """
    
    def __init__(
        self, 
        model_name: str = DEFAULT_MODEL_NAME,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        overlap: int = DEFAULT_OVERLAP,
        cache_dir: str = DEFAULT_CACHE_DIR,
        device: Optional[str] = None,
        file_prefix: str = ""
    ):
        """
        Initialize the semantic code search engine.
        
        Args:
            model_name: The name of the model to use for embeddings
            chunk_size: Number of lines per code chunk
            overlap: Number of overlapping lines between chunks
            cache_dir: Directory to store cache files
            device: Device to run the model on ('cpu', 'cuda', etc.)
                   If None, will use CUDA if available
            file_prefix: Optional prefix for cache filenames (used for snapshots)
        """
        self.model_name = model_name
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.cache_dir = cache_dir
        self.file_prefix = file_prefix
        
        # Create cache directory if it doesn't exist
        os.makedirs(cache_dir, exist_ok=True)
        
        # Set device
        if device is None:
            self.device = "cuda" if torch.cuda.is_available() else "cpu"
        else:
            self.device = device
            
        # Initialize model
        print(f"Loading model {model_name} on {self.device}...")
        self.model = SentenceTransformer(model_name, device=self.device)
        
        # Initialize code chunks
        self.code_chunks = []
        self.files_indexed = set()
        self.last_indexed_time = None
    
    def _get_cache_path(self) -> str:
        """Get the path to the cache file based on current parameters"""
        sanitized_model = self.model_name.replace('/', '_')
        return os.path.join(
            self.cache_dir, 
            f"{self.file_prefix}{sanitized_model}_c{self.chunk_size}_o{self.overlap}.pkl"
        )
    
    def _filter_file(self, file_path: str) -> bool:
        """Filter out files that shouldn't be indexed"""
        # Skip binary files, hidden files, cache files
        excluded_extensions = {
            '.pyc', '.class', '.o', '.so', '.a', '.lib', '.dll', '.exe',
            '.png', '.jpg', '.jpeg', '.gif', '.bmp', '.ico', '.svg',
            '.zip', '.tar', '.gz', '.rar', '.7z', '.pdf', '.doc', '.docx',
            '.ppt', '.pptx', '.xls', '.xlsx', '.db', '.sqlite', '.pkl'
        }
        
        excluded_dirs = {
            '__pycache__', 'node_modules', '.git', '.idea', '.vscode',
            'venv', 'env', '.env', 'dist', 'build', '.semantic_search_cache'
        }
        
        # Check extension
        _, ext = os.path.splitext(file_path)
        if ext.lower() in excluded_extensions:
            return False
        
        # Check directories
        for excluded_dir in excluded_dirs:
            if f'/{excluded_dir}/' in file_path or file_path.startswith(f'{excluded_dir}/'):
                return False
        
        return True
    
    def _chunk_file(self, file_path: str) -> List[CodeChunk]:
        """Split a file into overlapping chunks of code"""
        if not self._filter_file(file_path):
            return []
            
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
            
            # If file is empty or couldn't be read as text
            if not lines:
                return []
                
            chunks = []
            for i in range(0, len(lines), self.chunk_size - self.overlap):
                end_idx = min(i + self.chunk_size, len(lines))
                content = ''.join(lines[i:end_idx]).strip()
                
                # Skip empty chunks
                if not content:
                    continue
                    
                # Using 0-indexed line numbers internally for consistency
                chunks.append(CodeChunk(
                    file_path=file_path,
                    start_line=i,  # 0-indexed line numbers for consistency
                    end_line=end_idx - 1,  # 0-indexed end line
                    content=content,
                    embedding=None
                ))
                
                # If we've reached the end of the file, break
                if end_idx == len(lines):
                    break
                    
            return chunks
            
        except Exception as e:
            print(f"Error processing file {file_path}: {str(e)}")
            return []
    
    def _compute_embeddings(self, chunks: List[CodeChunk]) -> None:
        """Compute embeddings for a list of code chunks"""
        if not chunks:
            return
            
        contents = [chunk.content for chunk in chunks]
        
        # Create embeddings in batches to avoid OOM issues
        batch_size = 32
        all_embeddings = []
        
        for i in range(0, len(contents), batch_size):
            batch = contents[i:i+batch_size]
            batch_embeddings = self.model.encode(batch, convert_to_numpy=True)
            all_embeddings.extend(batch_embeddings)
        
        # Assign embeddings back to chunks
        for i, embedding in enumerate(all_embeddings):
            chunks[i].embedding = embedding
    
    def _save_cache(self) -> None:
        """Save the current index to cache"""
        cache_path = self._get_cache_path()
        
        # Create a lightweight copy with just the essential data
        cache_data = {
            'code_chunks': self.code_chunks,
            'files_indexed': self.files_indexed,
            'last_indexed_time': self.last_indexed_time,
            'model_name': self.model_name,
            'chunk_size': self.chunk_size,
            'overlap': self.overlap
        }
        
        with open(cache_path, 'wb') as f:
            pickle.dump(cache_data, f)
            
        print(f"Index cached to {cache_path}")
    
    def _load_cache(self) -> bool:
        """Load the index from cache if available"""
        cache_path = self._get_cache_path()
        
        if not os.path.exists(cache_path):
            return False
            
        try:
            with open(cache_path, 'rb') as f:
                cache_data = pickle.load(f)
                
            # Verify the cache is compatible
            if (cache_data['model_name'] == self.model_name and
                cache_data['chunk_size'] == self.chunk_size and
                cache_data['overlap'] == self.overlap):
                
                self.code_chunks = cache_data['code_chunks']
                self.files_indexed = cache_data['files_indexed']
                self.last_indexed_time = cache_data['last_indexed_time']
                
                print(f"Loaded {len(self.code_chunks)} chunks from cache ({len(self.files_indexed)} files)")
                return True
                
        except Exception as e:
            print(f"Error loading cache: {str(e)}")
            
        return False
        
    def index_single_file(self, file_path: str, base_dir: str) -> None:
        """
        Index a single file and update the search index.
        
        Args:
            file_path: Path to the file to index
            base_dir: Base directory for relative path calculations
        """
        # Check if the file should be indexed
        if not self._filter_file(file_path):
            return
            
        # Load cache if not already loaded and not empty
        if not self.code_chunks and not self._load_cache():
            # If no cache was loaded, but the index is still empty, we need to initialize it
            pass
        
        # Check if file is already indexed and get its modification time
        file_mtime = os.path.getmtime(file_path)
        file_already_indexed = file_path in self.files_indexed
        needs_reindex = file_already_indexed and file_mtime > self.last_indexed_time
        
        # Skip if already indexed and not modified
        if file_already_indexed and not needs_reindex:
            return
        
        # Remove previous chunks for this file if it was already indexed
        if file_already_indexed:
            self.code_chunks = [chunk for chunk in self.code_chunks 
                              if chunk.file_path != file_path]
            
        # Process the file
        chunks = self._chunk_file(file_path)
        
        # Skip if no chunks were created
        if not chunks:
            return
            
        # Compute embeddings for the new chunks
        self._compute_embeddings(chunks)
        
        # Add new chunks to the index
        self.code_chunks.extend(chunks)
        
        # Update indexed files
        self.files_indexed.add(file_path)
        
        # Update indexing time
        self.last_indexed_time = time.time()
        
        # Save to cache
        self._save_cache()
        
        print(f"Indexed file: {file_path}")
    
    def index_codebase(self, base_dir: str, force_reindex: bool = False, verbose: bool = True) -> None:
        """
        Index all code files in the given directory.
        
        Args:
            base_dir: Base directory to index
            force_reindex: If True, reindex files even if they are already indexed
            verbose: Whether to print progress messages
        """
        start_time = time.time()
        
        # Try to load from cache first
        if not force_reindex and self._load_cache():
            # Check if any files were modified since last indexing
            if self.last_indexed_time:
                needs_reindex = False
                for root, _, files in os.walk(base_dir):
                    for file in files:
                        file_path = os.path.join(root, file)
                        if self._filter_file(file_path):
                            mtime = os.path.getmtime(file_path)
                            if mtime > self.last_indexed_time:
                                needs_reindex = True
                                break
                    if needs_reindex:
                        break
                
                if not needs_reindex:
                    if verbose:
                        print(f"Cache is up to date. {len(self.code_chunks)} chunks from {len(self.files_indexed)} files.")
                    return
                    
                if verbose:
                    print("Files modified since last indexing, reindexing...")
        
        # Collect all text files in the directory
        all_files = []
        for root, _, files in os.walk(base_dir):
            for file in files:
                file_path = os.path.join(root, file)
                if self._filter_file(file_path):
                    # Only reindex if file is not in index or force_reindex is True
                    if force_reindex or file_path not in self.files_indexed:
                        all_files.append(file_path)
        
        # Skip if no files to index
        if not all_files:
            if verbose:
                print("No new files to index.")
            return
            
        if verbose:
            print(f"Indexing {len(all_files)} files...")
        
        # Process files in parallel
        all_chunks = []
        
        with concurrent.futures.ThreadPoolExecutor() as executor:
            if verbose:
                chunk_results = list(tqdm(
                    executor.map(self._chunk_file, all_files),
                    total=len(all_files),
                    desc="Chunking files"
                ))
            else:
                chunk_results = list(executor.map(self._chunk_file, all_files))
                
            for chunks in chunk_results:
                all_chunks.extend(chunks)
        
        if verbose:
            print(f"Created {len(all_chunks)} chunks from {len(all_files)} files")
        
        # Compute embeddings for new chunks
        if verbose:
            print("Computing embeddings...")
        self._compute_embeddings(all_chunks)
        
        # Add new chunks to the index
        self.code_chunks.extend(all_chunks)
        
        # Update indexed files
        self.files_indexed.update(all_files)
        
        # Update indexing time
        self.last_indexed_time = time.time()
        
        # Save to cache
        self._save_cache()
        
        elapsed = time.time() - start_time
        if verbose:
            print(f"Indexing completed in {elapsed:.2f} seconds. Index contains {len(self.code_chunks)} chunks from {len(self.files_indexed)} files.")
    
    def search(
        self, 
        query: Union[str, Dict[str, str]], 
        top_k: int = DEFAULT_TOP_K, 
        min_score: float = DEFAULT_MIN_SCORE,
        top_p: Optional[float] = None,
        max_per_file: Optional[int] = None
    ) -> Union[List[Dict], Dict[str, List[Dict]]]:
        """
        Search for code related to the query or queries.
        
        Args:
            query: The search query as a string, or a dictionary of query_id: query_text
            top_k: Maximum number of results to return
            min_score: Minimum similarity score to include in results
            top_p: If specified, return results with cumulative probability mass <= top_p
            max_per_file: Maximum number of results to return per file
            
        Returns:
            If query is a string: List of search results with file, line numbers, content, and scores
            If query is a dict: Dictionary mapping query_ids to lists of search results
        """
        if not self.code_chunks:
            raise ValueError("No code has been indexed. Call index_codebase() first.")
        
        # Handle multiple queries case
        if isinstance(query, dict):
            return self._search_multiple(query, top_k, min_score, top_p, max_per_file)
        
        # Single query case
        return self._search_single(query, top_k, min_score, top_p, max_per_file)
    
    def _search_single(
        self, 
        query: str, 
        top_k: int = DEFAULT_TOP_K, 
        min_score: float = DEFAULT_MIN_SCORE,
        top_p: Optional[float] = None,
        max_per_file: Optional[int] = None
    ) -> List[Dict]:
        """Handles a single query search"""
        # Get embedding for the query
        query_embedding = self.model.encode(query, convert_to_numpy=True)
        
        # Calculate similarity scores
        all_embeddings = np.vstack([chunk.embedding for chunk in self.code_chunks])
        similarity_scores = np.dot(all_embeddings, query_embedding) / (
            np.linalg.norm(all_embeddings, axis=1) * np.linalg.norm(query_embedding)
        )
        
        # Get indices of top results
        if top_p is not None and top_p < 1.0:
            # Sort scores in descending order
            sorted_indices = np.argsort(-similarity_scores)
            sorted_scores = similarity_scores[sorted_indices]
            
            # Filter by min_score
            mask = sorted_scores >= min_score
            sorted_indices = sorted_indices[mask]
            sorted_scores = sorted_scores[mask]
            
            # Calculate cumulative probability (normalize scores to pseudo-probabilities)
            if len(sorted_scores) > 0:
                exp_scores = np.exp(sorted_scores)
                probs = exp_scores / np.sum(exp_scores)
                cum_probs = np.cumsum(probs)
                
                # Take results until we reach top_p cumulative probability
                top_p_idx = np.searchsorted(cum_probs, top_p, side='right') + 1
                k = min(top_p_idx, top_k, len(sorted_indices))
                top_indices = sorted_indices[:k]
            else:
                top_indices = []
        else:
            # Just use top_k
            top_indices = np.argsort(-similarity_scores)[:top_k]
            
            # Filter by min_score
            top_indices = [i for i in top_indices if similarity_scores[i] >= min_score]
        
        # Prepare results
        results = []
        files_seen = {}  # Track results per file
        
        for idx in top_indices:
            chunk = self.code_chunks[idx]
            score = similarity_scores[idx]
            
            # Handle max_per_file constraint
            if max_per_file is not None:
                if chunk.file_path not in files_seen:
                    files_seen[chunk.file_path] = 1
                else:
                    if files_seen[chunk.file_path] >= max_per_file:
                        continue
                    files_seen[chunk.file_path] += 1
            
            results.append({
                'file_path': chunk.file_path,
                'start_line': chunk.start_line,
                'end_line': chunk.end_line,
                'content': chunk.content,
                'score': float(score)
            })
        
        return results
    
    def _search_multiple(
        self, 
        queries: Dict[str, str], 
        top_k: int = DEFAULT_TOP_K, 
        min_score: float = DEFAULT_MIN_SCORE,
        top_p: Optional[float] = None,
        max_per_file: Optional[int] = None
    ) -> Dict[str, List[Dict]]:
        """
        Process multiple queries concurrently
        
        Args:
            queries: Dictionary mapping query_ids to query_texts
            Other parameters same as search()
            
        Returns:
            Dictionary mapping query_ids to lists of search results
        """
        results = {}
        
       
        # Process queries in batches with concurrent execution
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
            # Map queries to future results
            future_to_query_id = {}
            for query_id, query_text in queries.items():
                future = executor.submit(
                    self._search_single, 
                    query_text, 
                    top_k, 
                    min_score,
                    top_p,
                    max_per_file
                )
                future_to_query_id[future] = query_id
          
            # Process completed queries
            for future in concurrent.futures.as_completed(future_to_query_id):
                query_id = future_to_query_id[future]
                try:
                    results[query_id] = future.result()
                except Exception as e:
                    print(f"Error processing query '{query_id}': {str(e)}")
                    results[query_id] = []
        
        return results
    
    def auto_search(
        self,
        query: str,
        dynamic_k: bool = True,
        dynamic_p: bool = True,
        dynamic_per_file: bool = True
    ) -> List[Dict]:
        """
        Perform an auto-tuned search, adjusting parameters based on the query.
        
        Args:
            query: The search query
            dynamic_k: Auto-adjust top_k based on query complexity
            dynamic_p: Auto-adjust top_p based on query
            dynamic_per_file: Auto-adjust max results per file
            
        Returns:
            List of search results with auto-tuned parameters
        """
        # Base parameters
        top_k = DEFAULT_TOP_K
        top_p = 0.85  # Default top_p for auto search
        min_score = DEFAULT_MIN_SCORE
        max_per_file = 3  # Default max results per file
        
        # Adjust parameters based on query complexity
        query_words = len(query.split())
        
        if dynamic_k:
            # Adjust top_k based on query length
            if query_words <= 3:
                top_k = 5  # Very short queries: fewer results
            elif query_words <= 6:
                top_k = 8  # Short queries
            elif query_words <= 12:
                top_k = 12  # Medium queries
            else:
                top_k = 15  # Long, complex queries
        
        if dynamic_p:
            # Adjust top_p based on query specificity
            if query_words <= 3:
                top_p = 0.7  # Short queries tend to need fewer results
            elif query_words >= 10:
                top_p = 0.9  # Long queries may need more diverse results
        
        if dynamic_per_file:
            # Adjust max_per_file based on query specificity
            if query_words <= 3:
                max_per_file = 2  # For simple queries, fewer results per file
            elif query_words >= 8:
                max_per_file = 4  # More complex queries may need more context
        
        # Execute the search with auto-tuned parameters
        return self.search(
            query=query,
            top_k=top_k,
            min_score=min_score,
            top_p=top_p,
            max_per_file=max_per_file
        )
    
    def format_results(self, results: List[Dict], add_line_numbers: bool = True) -> str:
        """
        Format search results for display.
        
        Args:
            results: List of search results from search() or auto_search()
            add_line_numbers: Whether to add line numbers to the results
            
        Returns:
            Formatted string with search results
        """
        if not results:
            return "No results found."
            
        output = []
        for i, result in enumerate(results):
            file_path = result['file_path']
            start_line = result['start_line']
            end_line = result['end_line']
            content = result['content']
            score = result['score']
            
            # Format the content with line numbers if requested
            if add_line_numbers:
                content_lines = content.splitlines()
                numbered_lines = []
                for j, line in enumerate(content_lines):
                    # Adjust line number for display (adding 1 to convert from 0-indexed to 1-indexed for display)
                    line_num = start_line + j + 1
                    numbered_lines.append(f"{line_num:4d} | {line}")
                formatted_content = '\n'.join(numbered_lines)
            else:
                formatted_content = content
            
            # Add result to output
            output.append(f"Result {i+1} (Score: {score:.4f})")
            # Display lines as 1-indexed to users (converting from internal 0-indexed)
            output.append(f"File: {file_path} (Lines {start_line+1}-{end_line+1})")
            output.append("```")
            output.append(formatted_content)
            output.append("```")
            output.append("")
        
        # Return the formatted results without printing
        return '\n'.join(output)
    
    

# x = get_search_instance()
# x.index_codebase("timemachine_logs/snapshot_1744038964", False, True)

# print(x.search("what is the main function in the codebase"))

