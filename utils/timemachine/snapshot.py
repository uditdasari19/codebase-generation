"""
Time machine logging module for codebase snapshots.

This module provides functionality to create and manage snapshots of the codebase
at different points in time, allowing for historical tracking and analysis.
"""

import os
import shutil
import json
import time
import glob
import datetime
import hashlib
from typing import Dict, Any, List, Optional, Tuple
import logging
import sys

# Import from models.py for AI description generation
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))
from models import call_llm, count_tokens

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('timemachine')

class TimeMachine:
    """
    Manages codebase snapshots for tracking changes over time.
    
    This class provides functionality to:
    1. Create snapshots of the codebase
    2. List available snapshots
    3. Restore previous snapshots
    4. Compare different snapshots
    """
    
    def __init__(self, base_dir: str = "timemachine_logs"):
        """
        Initialize the time machine with a base directory for storing snapshots.
        
        Args:
            base_dir: Directory where snapshots will be stored
        """
        self.base_dir = base_dir
        os.makedirs(self.base_dir, exist_ok=True)
        self.metadata_file = os.path.join(self.base_dir, "snapshot_index.json")
        self.metadata = self._load_metadata()
        
        # Check if API key is available for AI description generation
        try:
            from dotenv import load_dotenv
            load_dotenv()
            self.api_key_available = os.environ.get("OPENAI_API_KEY") is not None
        except Exception as e:
            logger.warning(f"Could not check for API key: {e}")
            self.api_key_available = False
        
        logger.info(f"TimeMachine initialized with base directory: {self.base_dir}")
    
    def generate_ai_description(self, diff_content: Dict[str, Any]) -> str:
        """
        Generate an AI description for a snapshot based on diff content.
        Uses call_llm from models.py.
        
        Args:
            diff_content: Dictionary containing diff information
            
        Returns:
            AI-generated description or empty string if generation fails
        """
        if not self.api_key_available:
            logger.warning("OpenAI API key not available for generating snapshot description")
            return ""
        
        try:
            # Prepare diff content as a string
            diff_text = ""
            
            # Add information about added files
            if diff_content.get("added_files"):
                diff_text += f"Added files ({diff_content['added_count']}):\n"
                for file in diff_content["added_files"][:20]:  # Limit to 20 files
                    diff_text += f"+ {file}\n"
                diff_text += "\n"
            
            # Add information about removed files
            if diff_content.get("removed_files"):
                diff_text += f"Removed files ({diff_content['removed_count']}):\n"
                for file in diff_content["removed_files"][:20]:  # Limit to 20 files
                    diff_text += f"- {file}\n"
                diff_text += "\n"
            
            # Add information about modified files
            if diff_content.get("modified_files"):
                diff_text += f"Modified files ({diff_content['modified_count']}):\n"
                for file in diff_content["modified_files"][:20]:  # Limit to 20 files
                    diff_text += f"* {file}\n"
                diff_text += "\n"
            
            # Add content diffs for modified files
            if diff_content.get("diff_content"):
                diff_text += "File changes:\n"
                diff_text += "\n".join(diff_content["diff_content"][:15])  # Limit content amount
            
            # Count tokens and truncate if necessary to stay within 25K tokens
            tokens = count_tokens(diff_text)
            if tokens > 25000:
                logger.warning(f"Diff content exceeds 25K tokens ({tokens}), truncating")
                # Truncate to approximately 25K tokens by character count
                # This is a rough approximation, but should be safe
                approx_chars_per_token = len(diff_text) / tokens
                target_chars = int(25000 * approx_chars_per_token)
                diff_text = diff_text[:target_chars] + "...[truncated]"
            
            # Create developer prompt for o3-mini
            developer_prompt = """
            You are a skilled developer analyzing changes made to a codebase.
            
            Your task is to write a concise 1-3 sentence description that explains WHAT changed 
            and WHY it might have changed (interpret the developer's intent).
            
            Focus on the most significant changes and be specific about what was implemented, fixed, 
            improved, or refactored. Identify patterns in the changes where possible.
            
            Your response should be strictly 1-3 sentences only, with no additional explanation.
            """
            
            # Call o3-mini with retry logic (handled internally by call_llm)
            description = call_llm(
                developer_prompt=developer_prompt,
                user_prompt=f"DIFF INFORMATION:\n{diff_text}",
                reasoning_effort="medium"
            )
            
            # Log success
            logger.info(f"Generated AI description: {description[:50]}...")
            return description
            
        except Exception as e:
            logger.error(f"Error generating AI description: {e}")
            import traceback
            logger.error(f"Exception traceback: {traceback.format_exc()}")
            return ""
    
    def _load_metadata(self) -> Dict[str, Any]:
        """Load snapshot metadata from file or create if it doesn't exist."""
        if os.path.exists(self.metadata_file):
            try:
                with open(self.metadata_file, 'r') as f:
                    return json.load(f)
            except json.JSONDecodeError:
                logger.warning(f"Corrupted metadata file: {self.metadata_file}, creating new one")
        
        # Initialize empty metadata
        metadata = {
            "snapshots": [],
            "last_updated": datetime.datetime.now().isoformat()
        }
        
        # Save initial metadata
        with open(self.metadata_file, 'w') as f:
            json.dump(metadata, f, indent=2)
        
        return metadata
    
    def _save_metadata(self):
        """Save snapshot metadata to file."""
        self.metadata["last_updated"] = datetime.datetime.now().isoformat()
        with open(self.metadata_file, 'w') as f:
            json.dump(self.metadata, f, indent=2)
    
    def _get_snapshot_dir(self, snapshot_id: str) -> str:
        """Get the directory path for a specific snapshot."""
        return os.path.join(self.base_dir, snapshot_id)
    
    def _calculate_dir_hash(self, directory: str) -> str:
        """
        Calculate a hash of the directory contents to detect changes.
        
        This hashes a sampling of files (not all files for performance) to get
        a fingerprint of the codebase state.
        """
        hasher = hashlib.md5()
        
        # Get list of files to hash (limit to reasonable number to improve performance)
        files_to_hash = []
        for root, _, files in os.walk(directory):
            for file in files:
                # Skip hidden files, cache files, and other non-essential files
                if file.startswith('.') or '__pycache__' in root or file.endswith('.pyc'):
                    continue
                
                filepath = os.path.join(root, file)
                files_to_hash.append(filepath)
        
        # Sort for consistent order
        files_to_hash.sort()
        
        # Sample files if there are too many
        if len(files_to_hash) > 100:
            # Take first 50, last 50, and every 10th file in between
            middle_files = files_to_hash[50:-50:10]
            files_to_hash = files_to_hash[:50] + middle_files + files_to_hash[-50:]
        
        # Hash each file's contents and name
        for filepath in files_to_hash:
            hasher.update(filepath.encode('utf-8'))
            try:
                with open(filepath, 'rb') as f:
                    # Read and hash in chunks to handle large files
                    chunk = f.read(65536)  # 64KB chunks
                    if not chunk:
                        continue
                    hasher.update(chunk)
            except (IOError, OSError) as e:
                logger.warning(f"Error reading file {filepath}: {e}")
        
        return hasher.hexdigest()
    
    def create_snapshot(self, 
                        source_dir: str, 
                        description: str = "", 
                        operation_type: str = "edit",
                        force: bool = False,
                        index_snapshot: bool = True,
                        auto_description: bool = True) -> Optional[str]:
        """
        Create a snapshot of the source directory.
        
        Args:
            source_dir: Directory to snapshot
            description: Description of the snapshot
            operation_type: Type of operation (gen, edit, etc.)
            force: Create snapshot even if no changes detected
            index_snapshot: Whether to index the snapshot for semantic search
            auto_description: Whether to generate description using AI if empty
            
        Returns:
            Snapshot ID if created, None if no changes detected and force is False
        """
        
        # Check if source directory exists
        if not os.path.isdir(source_dir):
            logger.error(f"Source directory does not exist: {source_dir}")
            return None
        
        # Calculate content hash to detect changes
        content_hash = self._calculate_dir_hash(source_dir)
        
        # Check if this is identical to the last snapshot
        if not force and self.metadata["snapshots"]:
            last_snapshot = self.metadata["snapshots"][-1]
            if last_snapshot.get("content_hash") == content_hash:
                logger.info("No changes detected since last snapshot, skipping")
                return None
        
        # Generate snapshot ID based on timestamp
        timestamp = int(time.time())
        snapshot_id = f"snapshot_{timestamp}"
        snapshot_dir = self._get_snapshot_dir(snapshot_id)
        
        # Create snapshot directory
        os.makedirs(snapshot_dir, exist_ok=True)
        
        # Copy files
        logger.info(f"Creating snapshot {snapshot_id} from {source_dir}")
        logger.info(f"Storing snapshot {snapshot_id} to {snapshot_dir}")
        
        try:
            # Use shutil.copytree with dirs_exist_ok for Python 3.8+
            # For older versions, we need to implement the copy differently
            for item in os.listdir(source_dir):
                source_item = os.path.join(source_dir, item)
                dest_item = os.path.join(snapshot_dir, item)
                
                # Skip system files and cache directories
                if item.startswith('.') or item == '__pycache__':
                    continue
                
                if os.path.isdir(source_item):
                    shutil.copytree(source_item, dest_item)
                else:
                    shutil.copy2(source_item, dest_item)
        except Exception as e:
            logger.error(f"Error creating snapshot: {e}")
            # Clean up in case of failure
            if os.path.exists(snapshot_dir):
                shutil.rmtree(snapshot_dir)
            return None
        
        # If we need an auto-generated description
        generated_description = ""
        if auto_description and not description and self.api_key_available and self.metadata["snapshots"]:
            # Get the previous snapshot to compare with
            prev_snapshot = self.metadata["snapshots"][-1]
            prev_snapshot_id = prev_snapshot["id"]
            
            # Generate a diff between the two snapshots
            logger.info(f"Generating diff between {prev_snapshot_id} and {snapshot_id} for AI description")
            diff_summary = self.get_diff_summary(prev_snapshot_id, snapshot_id)
            
            # Generate an AI description based on the diff
            logger.info("Generating AI description using call_llm")
            generated_description = self.generate_ai_description(diff_summary)
            
            # Use the generated description if available
            if generated_description:
                description = generated_description
        
        # Create snapshot metadata
        snapshot_metadata = {
            "id": snapshot_id,
            "timestamp": timestamp,
            "datetime": datetime.datetime.fromtimestamp(timestamp).isoformat(),
            "description": description,
            "operation_type": operation_type,
            "source_dir": os.path.abspath(source_dir),
            "content_hash": content_hash,
            "file_count": sum(1 for _ in self._list_files(snapshot_dir)),
            "indexed": False,  # Initially not indexed
            "auto_described": generated_description != ""  # Flag if we used AI description
        }
        
        # Add to metadata
        self.metadata["snapshots"].append(snapshot_metadata)
        self._save_metadata()
        
        if generated_description:
            logger.info(f"Snapshot {snapshot_id} created with AI-generated description")
        else:
            logger.info(f"Snapshot {snapshot_id} created successfully")
        
        # Index the snapshot for semantic search if requested
        if index_snapshot:
            try:
                self.index_snapshot(snapshot_id)
            except Exception as e:
                logger.error(f"Error indexing snapshot {snapshot_id}: {e}")
                # We don't fail the snapshot creation if indexing fails
        
        return snapshot_id
    
    def index_snapshot(self, snapshot_id: str) -> bool:
        """
        Index a snapshot's files for semantic search.
        
        Args:
            snapshot_id: ID of the snapshot to index
            
        Returns:
            True if successful, False otherwise
        """
        # Get the snapshot metadata
        snapshot = self.get_snapshot(snapshot_id)
        if not snapshot:
            logger.error(f"Snapshot {snapshot_id} not found")
            return False
        
        # Get the snapshot directory
        snapshot_dir = self._get_snapshot_dir(snapshot_id)
        if not os.path.isdir(snapshot_dir):
            logger.error(f"Snapshot directory not found: {snapshot_dir}")
            return False
        
        try:
            # Make sure the current directory is on the import path
            import sys
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '../..'))
            if base_dir not in sys.path:
                sys.path.insert(0, base_dir)
            
            try:
                # Import the auto indexing functions
                from utils.index.auto_index import on_codebase_created
            except ImportError as e:
                logger.error(f"Failed to import auto_index module: {str(e)}")
                # Add additional debug information
                import traceback
                logger.error(f"Import traceback: {traceback.format_exc()}")
                logger.error(f"Python path: {sys.path}")
                logger.error(f"Current working directory: {os.getcwd()}")
                return False
            
            # Index the entire codebase in the snapshot
            logger.info(f"Indexing snapshot {snapshot_id}...")
            
            # Create a separate index namespace for this snapshot
            original_index_dir = os.environ.get("INDEX_NAMESPACE", ".semantic_search_cache")
            index_dir = f".semantic_search_cache_{snapshot_id}"
            
            # logging.info("index_dir: ", index_dir)
            
            # Set environment variable for the index namespace
            os.environ["INDEX_NAMESPACE"] = index_dir
            
            # Index the codebase
            on_codebase_created(snapshot_dir)
            
            # Restore original index namespace
            # if original_index_dir:
            #     os.environ["INDEX_NAMESPACE"] = original_index_dir
            # else:
            #     os.environ.pop("INDEX_NAMESPACE", None)
            
            # Update snapshot metadata
            snapshot["indexed"] = True
            self._save_metadata()
            
            logger.info(f"Successfully indexed snapshot {snapshot_id}")
            return True
            
        except ImportError as e:
            logger.error(f"Auto indexing module not available: {str(e)}")
            return False
        except Exception as e:
            logger.error(f"Error indexing snapshot: {e}")
            import traceback
            logger.error(f"Exception traceback: {traceback.format_exc()}")
            return False
            
    def search_snapshot(self, snapshot_id: str, query: str, top_k: int = 10) -> Dict[str, Any]:
        """
        Search a specific snapshot using semantic search.
        
        Args:
            snapshot_id: ID of the snapshot to search
            query: Search query
            top_k: Maximum number of results to return
            
        Returns:
            Dict with search results
        """
        # Get the snapshot metadata
        snapshot = self.get_snapshot(snapshot_id)
        if not snapshot:
            return {"error": f"Snapshot {snapshot_id} not found"}
        
        # Check if snapshot is indexed
        if not snapshot.get("indexed", False):
            # Try to index it now
            if not self.index_snapshot(snapshot_id):
                return {"error": f"Failed to index snapshot {snapshot_id}"}
        
        try:
            # Import semantic search
            from utils.index.semantic_search import get_search_instance
            
            # Get search instance for this snapshot
            searcher = get_search_instance(snapshot_id=snapshot_id)
            
            # Perform search
            results = searcher.search(query, top_k=top_k)
            
            # Format results
            formatted_results = searcher.format_results(results)
            
            return {
                "snapshot": snapshot,
                "query": query,
                "raw_results": results,
                "formatted_results": formatted_results
            }
            
        except ImportError:
            return {"error": "Semantic search module not available"}
        except Exception as e:
            logger.error(f"Error searching snapshot: {e}")
            return {"error": f"Error searching snapshot: {str(e)}"}
    
    def index_all_snapshots(self) -> Dict[str, Any]:
        """
        Index all snapshots that haven't been indexed yet.
        
        Returns:
            Dict with results summary
        """
        results = {
            "total": len(self.metadata["snapshots"]),
            "successful": 0,
            "failed": 0,
            "already_indexed": 0,
            "failures": []
        }
        
        for snapshot in self.metadata["snapshots"]:
            snapshot_id = snapshot["id"]
            
            # Skip already indexed snapshots
            if snapshot.get("indexed", False):
                results["already_indexed"] += 1
                continue
                
            # Try to index this snapshot
            try:
                if self.index_snapshot(snapshot_id):
                    results["successful"] += 1
                else:
                    results["failed"] += 1
                    results["failures"].append({
                        "snapshot_id": snapshot_id,
                        "reason": "Unknown error"
                    })
            except Exception as e:
                results["failed"] += 1
                results["failures"].append({
                    "snapshot_id": snapshot_id,
                    "reason": str(e)
                })
        
        return results
    
    def _list_files(self, directory: str):
        """Generator that yields all files in a directory recursively."""
        for root, _, files in os.walk(directory):
            for file in files:
                yield os.path.join(root, file)
    
    def list_snapshots(self, limit: int = None) -> List[Dict[str, Any]]:
        """
        List available snapshots.
        
        Args:
            limit: Maximum number of snapshots to return (newest first)
            
        Returns:
            List of snapshot metadata
        """
        snapshots = sorted(
            self.metadata["snapshots"], 
            key=lambda x: x["timestamp"], 
            reverse=True
        )
        
        if limit is not None:
            snapshots = snapshots[:limit]
            
        return snapshots
    
    def get_snapshot(self, snapshot_id: str) -> Optional[Dict[str, Any]]:
        """
        Get metadata for a specific snapshot.
        
        Args:
            snapshot_id: ID of the snapshot
            
        Returns:
            Snapshot metadata or None if not found
        """
        for snapshot in self.metadata["snapshots"]:
            if snapshot["id"] == snapshot_id:
                return snapshot
        return None
    
    def restore_snapshot(self, snapshot_id: str, target_dir: str, create_new_snapshot: bool = True) -> bool:
        """
        Restore a snapshot to the target directory.
        
        Args:
            snapshot_id: ID of the snapshot to restore
            target_dir: Directory where to restore the snapshot
            create_new_snapshot: Whether to create a new snapshot of the current state before restoring
            
        Returns:
            True if successful, False otherwise
        """
        snapshot = self.get_snapshot(snapshot_id)
        if not snapshot:
            logger.error(f"Snapshot {snapshot_id} not found")
            return False
        
        snapshot_dir = self._get_snapshot_dir(snapshot_id)
        if not os.path.isdir(snapshot_dir):
            logger.error(f"Snapshot directory not found: {snapshot_dir}")
            return False
        
        # Create a snapshot of the current state before restoring if requested
        if create_new_snapshot and os.path.isdir(target_dir):
            try:
                # Skip snapshot creation if target_dir is empty
                if os.listdir(target_dir):
                    new_snapshot_id = self.create_snapshot(
                        source_dir=target_dir,
                        description=f"Auto-created before restoring snapshot {snapshot_id}",
                        operation_type="pre-restore"
                    )
                    if new_snapshot_id:
                        logger.info(f"Created snapshot {new_snapshot_id} of current state before restoring")
            except Exception as e:
                logger.warning(f"Failed to create snapshot of current state: {e}")
                # Continue with restore even if snapshot creation fails
        
        # Create target directory if it doesn't exist
        os.makedirs(target_dir, exist_ok=True)
        
        # Clear target directory
        for item in os.listdir(target_dir):
            item_path = os.path.join(target_dir, item)
            if os.path.isdir(item_path):
                shutil.rmtree(item_path)
            else:
                os.remove(item_path)
        
        # Copy snapshot to target directory
        try:
            for item in os.listdir(snapshot_dir):
                source_item = os.path.join(snapshot_dir, item)
                dest_item = os.path.join(target_dir, item)
                
                if os.path.isdir(source_item):
                    shutil.copytree(source_item, dest_item)
                else:
                    shutil.copy2(source_item, dest_item)
            
            # Create a snapshot of the restored state
            if create_new_snapshot:
                try:
                    restored_snapshot_id = self.create_snapshot(
                        source_dir=target_dir,
                        description=f"Restored from snapshot {snapshot_id}",
                        operation_type="restore",
                        force=True  # Force snapshot creation even if identical to another snapshot
                    )
                    if restored_snapshot_id:
                        logger.info(f"Created snapshot {restored_snapshot_id} of restored state")
                except Exception as e:
                    logger.warning(f"Failed to create snapshot of restored state: {e}")
                    
            logger.info(f"Snapshot {snapshot_id} restored to {target_dir}")
            return True
        except Exception as e:
            logger.error(f"Error restoring snapshot: {e}")
            return False
    
    def delete_snapshot(self, snapshot_id: str) -> bool:
        """
        Delete a snapshot.
        
        Args:
            snapshot_id: ID of the snapshot to delete
            
        Returns:
            True if successful, False otherwise
        """
        snapshot = self.get_snapshot(snapshot_id)
        if not snapshot:
            logger.error(f"Snapshot {snapshot_id} not found")
            return False
        
        snapshot_dir = self._get_snapshot_dir(snapshot_id)
        if os.path.isdir(snapshot_dir):
            try:
                shutil.rmtree(snapshot_dir)
            except Exception as e:
                logger.error(f"Error deleting snapshot directory: {e}")
                return False
        
        # Remove from metadata
        self.metadata["snapshots"] = [s for s in self.metadata["snapshots"] if s["id"] != snapshot_id]
        self._save_metadata()
        
        logger.info(f"Snapshot {snapshot_id} deleted")
        return True
    
    def cleanup_old_snapshots(self, max_snapshots: int = 50) -> int:
        """
        Remove old snapshots keeping only the most recent ones.
        
        Args:
            max_snapshots: Maximum number of snapshots to keep
            
        Returns:
            Number of snapshots deleted
        """
        if len(self.metadata["snapshots"]) <= max_snapshots:
            return 0
        
        # Sort snapshots by timestamp (oldest first)
        sorted_snapshots = sorted(
            self.metadata["snapshots"], 
            key=lambda x: x["timestamp"]
        )
        
        # Calculate how many to remove
        to_remove = len(sorted_snapshots) - max_snapshots
        snapshots_to_remove = sorted_snapshots[:to_remove]
        
        # Delete each snapshot
        deleted_count = 0
        for snapshot in snapshots_to_remove:
            if self.delete_snapshot(snapshot["id"]):
                deleted_count += 1
        
        logger.info(f"Cleaned up {deleted_count} old snapshots")
        return deleted_count
    
    def get_diff_summary(self, snapshot_id1: str, snapshot_id2: str) -> Dict[str, Any]:
        """
        Get a summary of differences between two snapshots.
        
        Args:
            snapshot_id1: First snapshot ID
            snapshot_id2: Second snapshot ID
            
        Returns:
            Dictionary with difference summary
        """
        snapshot1 = self.get_snapshot(snapshot_id1)
        snapshot2 = self.get_snapshot(snapshot_id2)
        
        if not snapshot1 or not snapshot2:
            return {"error": "One or both snapshots not found"}
        
        dir1 = self._get_snapshot_dir(snapshot_id1)
        dir2 = self._get_snapshot_dir(snapshot_id2)
        
        # Get file paths relative to snapshot directories
        files1 = {os.path.relpath(f, dir1) for f in self._list_files(dir1)}
        files2 = {os.path.relpath(f, dir2) for f in self._list_files(dir2)}
        
        # Find added, removed, and common files
        added = files2 - files1
        removed = files1 - files2
        common = files1 & files2
        
        # Check for modified files
        modified = set()
        modified_content = []  # Store diff content for modified files
        
        for file in common:
            file1 = os.path.join(dir1, file)
            file2 = os.path.join(dir2, file)
            
            # Compare file sizes and modification times as a quick check
            stat1 = os.stat(file1)
            stat2 = os.stat(file2)
            
            if stat1.st_size != stat2.st_size:
                modified.add(file)
                
                # Add file content for AI description generation
                try:
                    with open(file1, 'r', encoding='utf-8', errors='ignore') as f1, \
                         open(file2, 'r', encoding='utf-8', errors='ignore') as f2:
                        content1 = f1.read()
                        content2 = f2.read()
                        
                        # Simplified diff - just first few lines of each version
                        modified_content.append(f"--- {file} (before)\n+++ {file} (after)\n")
                        # Split using literal newline instead of escape sequence to avoid f-string backslash issues
                        content1_lines = content1.split("\n")[:10]
                        content2_lines = content2.split("\n")[:10]
                        modified_content.append(f"Before (first 10 lines):\n{content1_lines}")
                        modified_content.append(f"After (first 10 lines):\n{content2_lines}")
                except Exception as e:
                    logger.warning(f"Error reading files {file1} and {file2}: {e}")
                continue
            
            # For same-size files, check content
            try:
                with open(file1, 'r', encoding='utf-8', errors='ignore') as f1, \
                     open(file2, 'r', encoding='utf-8', errors='ignore') as f2:
                    content1 = f1.read()
                    content2 = f2.read()
                    
                    if content1 != content2:
                        modified.add(file)
                        
                        # Add file content for AI description generation
                        modified_content.append(f"--- {file} (before)\n+++ {file} (after)\n")
                        # Split using literal newline instead of escape sequence to avoid f-string backslash issues
                        content1_lines = content1.split("\n")[:10]
                        content2_lines = content2.split("\n")[:10]
                        modified_content.append(f"Before (first 10 lines):\n{content1_lines}")
                        modified_content.append(f"After (first 10 lines):\n{content2_lines}")
            except Exception as e:
                logger.warning(f"Error comparing files {file1} and {file2}: {e}")
                modified.add(file)  # Assume modified if there's an error
        
        # Create summary
        diff_summary = {
            "snapshot1": snapshot1,
            "snapshot2": snapshot2,
            "added_count": len(added),
            "removed_count": len(removed),
            "modified_count": len(modified),
            "unchanged_count": len(common) - len(modified),
            "added_files": sorted(list(added))[:100],  # Limit to 100 files
            "removed_files": sorted(list(removed))[:100],
            "modified_files": sorted(list(modified))[:100],
            "diff_content": modified_content  # Add content for AI description
        }
        
        return diff_summary

# Singleton instance
_time_machine_instance = None

def get_time_machine(base_dir: str = "timemachine_logs") -> TimeMachine:
    """
    Get or create the TimeMachine instance.
    
    Args:
        base_dir: Directory for storing snapshots
        
    Returns:
        TimeMachine instance
    """
    global _time_machine_instance
    
    if _time_machine_instance is None:
        _time_machine_instance = TimeMachine(base_dir)
        
    return _time_machine_instance

def create_snapshot(source_dir: str, 
                    description: str = "", 
                    operation_type: str = "edit",
                    force: bool = False,
                    index_snapshot: bool = True,
                    auto_description: bool = True) -> Optional[str]:
    """
    Create a snapshot of the source directory using the singleton TimeMachine.
    
    Args:
        source_dir: Directory to snapshot
        description: Description of the snapshot
        operation_type: Type of operation (gen, edit, etc.)
        force: Create snapshot even if no changes detected
        index_snapshot: Whether to index the snapshot for semantic search
        auto_description: Whether to generate description using AI if empty
        
    Returns:
        Snapshot ID if created, None if no changes or error
    """
    # Try to start the terminal watcher if it's not already running
    # This helps catch file system operations for better AI descriptions
    try:
        from utils.watcher import start_watcher, is_watcher_running
        if not is_watcher_running():
            start_watcher()
            logger.info("Started terminal watcher for file system operations monitoring")
    except ImportError:
        logger.debug("Terminal watcher module not available")
    except Exception as e:
        logger.warning(f"Error starting terminal watcher: {e}")
    
    return get_time_machine().create_snapshot(
        source_dir, 
        description, 
        operation_type,
        force,
        index_snapshot,
        auto_description
    )

def list_snapshots(limit: int = None) -> List[Dict[str, Any]]:
    """
    List available snapshots using the singleton TimeMachine.
    
    Args:
        limit: Maximum number of snapshots to return (newest first)
        
    Returns:
        List of snapshot metadata
    """
    return get_time_machine().list_snapshots(limit)

def restore_snapshot(snapshot_id: str, target_dir: str, create_new_snapshot: bool = True) -> bool:
    """
    Restore a snapshot to the target directory using the singleton TimeMachine.
    
    Args:
        snapshot_id: ID of the snapshot to restore
        target_dir: Directory where to restore the snapshot
        create_new_snapshot: Whether to create a new snapshot of the current state before and after restoring
        
    Returns:
        True if successful, False otherwise
    """
    return get_time_machine().restore_snapshot(snapshot_id, target_dir, create_new_snapshot)

def cleanup_old_snapshots(max_snapshots: int = 50) -> int:
    """
    Remove old snapshots keeping only the most recent ones using the singleton TimeMachine.
    
    Args:
        max_snapshots: Maximum number of snapshots to keep
        
    Returns:
        Number of snapshots deleted
    """
    return get_time_machine().cleanup_old_snapshots(max_snapshots)

def index_snapshot(snapshot_id: str) -> bool:
    """
    Index a snapshot for semantic search.
    
    Args:
        snapshot_id: ID of the snapshot to index
        
    Returns:
        True if successful, False otherwise
    """
    return get_time_machine().index_snapshot(snapshot_id)

def index_all_snapshots() -> Dict[str, Any]:
    """
    Index all snapshots that haven't been indexed yet.
    
    Returns:
        Dict with results summary
    """
    return get_time_machine().index_all_snapshots()

def search_snapshot(snapshot_id: str, query: str, top_k: int = 10) -> Dict[str, Any]:
    """
    Search a specific snapshot using semantic search.
    
    Args:
        snapshot_id: ID of the snapshot to search
        query: Search query
        top_k: Maximum number of results to return
        
    Returns:
        Dict with search results
    """
    return get_time_machine().search_snapshot(snapshot_id, query, top_k)