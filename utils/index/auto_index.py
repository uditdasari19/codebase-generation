"""
Auto-indexing module for semantic code search.

This module hooks into codebase generation and file editing to automatically
index files for semantic search and trigger automatic linting.
"""

import os
import threading
import sys
from typing import List, Optional

# Add parent directory to path to ensure imports work
parent_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

try:
    from utils.index.semantic_search import get_search_instance, index_file
except ImportError as e:
    print(f"Failed to import semantic_search: {e}")
    raise

# Import linting functionality if available
try:
    from utils.cbdbg.intelligent_lint import on_file_created_or_edited
    LINT_AVAILABLE = True
except ImportError:
    LINT_AVAILABLE = False

# Background indexing thread pool
_INDEXING_IN_PROGRESS = threading.Event()

def index_files_in_background(file_paths: List[str], base_dir: str) -> None:
    """
    Index multiple files in a background thread to avoid blocking.
    
    Args:
        file_paths: Paths to the files to index
        base_dir: Base directory for indexing
    """
    def _index_worker():
        searcher = get_search_instance()
        for file_path in file_paths:
            if os.path.exists(file_path):
                try:
                    # Use verbose=False to avoid excessive output
                    searcher.index_single_file(file_path, base_dir)
                except Exception as e:
                    print(f"Error indexing file {file_path}: {str(e)}")
        _INDEXING_IN_PROGRESS.clear()
    
    # If indexing is already in progress, wait for it to finish
    if _INDEXING_IN_PROGRESS.is_set():
        # Don't block, but skip this indexing request
        print("Indexing already in progress, skipping new request")
        return
    
    # Set the flag to indicate indexing is in progress
    _INDEXING_IN_PROGRESS.set()
    
    # Start a new thread for indexing
    thread = threading.Thread(target=_index_worker)
    thread.daemon = True  # Allow the process to exit even if the thread is running
    thread.start()

def index_directory_in_background(directory: str, force_reindex: bool = False) -> None:
    """
    Index an entire directory in the background.
    
    Args:
        directory: Directory to index
        force_reindex: Whether to force reindexing of all files
    """
    def _index_dir_worker():
        searcher = get_search_instance()
        try:
            # Use verbose=False to avoid excessive output
            searcher.index_codebase(directory, force_reindex=force_reindex, verbose=False)
        except Exception as e:
            print(f"Error indexing directory {directory}: {str(e)}")
        _INDEXING_IN_PROGRESS.clear()
    
    # If indexing is already in progress, wait for it to finish
    if _INDEXING_IN_PROGRESS.is_set():
        # Don't block, but skip this indexing request
        print("Indexing already in progress, skipping new request")
        return
    
    # Set the flag to indicate indexing is in progress
    _INDEXING_IN_PROGRESS.set()
    
    # Start a new thread for indexing
    thread = threading.Thread(target=_index_dir_worker)
    thread.daemon = True  # Allow the process to exit even if the thread is running
    thread.start()

# Adding a blocking call to index directory
def index_directory(directory: str, force_reindex: bool = False) -> None:
    """
    Index an entire directory. This is a blocking operation that will complete
    before returning.
    
    Args:
        directory: Directory to index
        force_reindex: Whether to force reindexing of all files
    """
    # Set the flag to indicate indexing is in progress
    _INDEXING_IN_PROGRESS.set()
    
    try:
        searcher = get_search_instance()
        print("Starting indexing of directory:", directory)
        
        # This will run synchronously in the current thread
        searcher.index_codebase(directory, force_reindex=force_reindex, verbose=False)
        
        print("Indexing completed successfully")
    except Exception as e:
        print(f"Error indexing directory {directory}: {str(e)}")
    finally:
        # Make sure we always clear the flag when done
        _INDEXING_IN_PROGRESS.clear()

def on_file_created(file_path: str, base_dir: Optional[str] = None) -> None:
    """
    Hook function called when a file is created.
    
    Args:
        file_path: Path to the created file
        base_dir: Base directory for indexing (optional)
    """
    # Determine base directory if not provided
    if base_dir is None:
        base_dir = os.path.dirname(file_path)
    
    # Start background indexing for this file
    index_files_in_background([file_path], base_dir)
    
    # Also trigger linting if available
    if LINT_AVAILABLE:
        try:
            # Create an empty dag and structure since the lint function requires them 
            # but doesn't actually use them for file operations
            empty_dag = {}
            empty_structure = {}
            on_file_created_or_edited(file_path, empty_dag, empty_structure)
        except Exception as e:
            print(f"Error auto-linting file {file_path}: {str(e)}")

def on_file_edited(file_path: str, base_dir: Optional[str] = None) -> None:
    """
    Hook function called when a file is edited.
    
    Args:
        file_path: Path to the edited file
        base_dir: Base directory for indexing (optional)
    """
    # Determine base directory if not provided
    if base_dir is None:
        base_dir = os.path.dirname(file_path)
    
    # Start background indexing for this file
    index_files_in_background([file_path], base_dir)
    
    # Note: We don't need to trigger linting here because linting
    # is already integrated into the edit_code.py process

def on_codebase_created(directory: str) -> None:
    """
    Hook function called when a codebase is created.
    
    Args:
        directory: Path to the created codebase
    """
    index_directory(directory)