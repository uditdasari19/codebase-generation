import os
import sys
import difflib
import logging
from typing import List, Dict, Any, Union, Tuple
import filecmp
import shutil

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(message)s',  # Simple format focusing on the message only
    handlers=[logging.StreamHandler(sys.stdout)]
)

def wait_for_user_input(prompt_text):
    """
    Ensure the prompt is visible and get user input
    Uses direct stdout write for immediate visibility of prompts
    """
    # Use direct stdout to bypass any capture
    sys.__stdout__.write(prompt_text)
    sys.__stdout__.flush()
    return input()

def compare_codebase(codebase_dir: str, snapshot_dir: str) -> List[Dict[str, Any]]:
    """
    Compare two codebases directories and identify differences.
    
    Args:
        codebase_dir: Path to the current codebase directory (more recent state)
        snapshot_dir: Path to the snapshot directory (original state)
        
    Returns:
        List of change objects representing differences between the directories
    """
    diff = []
    
    # Directories to ignore during comparison
    ignore_dirs = ['.cb_metadata', 'timemachine_logs', 'watcher_logs', 'wireframe_output']
    
    # Helper function to recursively get all files in a directory
    def get_all_files(dir_path: str, base_path: str = None) -> Dict[str, str]:
        if base_path is None:
            base_path = dir_path
            
        files_dict = {}
        
        for root, dirs, files in os.walk(dir_path):
            # Remove ignored directories from dirs list to prevent traversal
            for ignore_dir in ignore_dirs:
                if ignore_dir in dirs:
                    dirs.remove(ignore_dir)
            
            for file in files:
                abs_path = os.path.join(root, file)
                # Create relative path for comparison
                rel_path = os.path.relpath(abs_path, base_path)
                
                # Skip paths that contain any of the ignored directories
                if any(ignore_dir in rel_path.split(os.sep) for ignore_dir in ignore_dirs):
                    continue
                
                try:
                    with open(abs_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    files_dict[rel_path] = content
                except UnicodeDecodeError:
                    # Skip binary files or files with encoding issues
                    logging.debug(f"Skipping binary file: {abs_path}")
                    pass
                    
        return files_dict
    
    # Get all files from both directories
    logging.debug(f"Reading files from codebase directory: {codebase_dir}")
    codebase_files = get_all_files(codebase_dir)
    logging.debug(f"Reading files from snapshot directory: {snapshot_dir}")
    snapshot_files = get_all_files(snapshot_dir)
    
    # Find modifications and deletions (files that were in snapshot but changed or removed in codebase)
    for rel_path, snapshot_content in snapshot_files.items():
        if rel_path in codebase_files:
            # File exists in both - check for modifications
            codebase_content = codebase_files[rel_path]
            if codebase_content != snapshot_content:
                # Calculate diff
                diff_lines = list(difflib.unified_diff(
                    snapshot_content.splitlines(keepends=True),
                    codebase_content.splitlines(keepends=True),
                    fromfile=f"snapshot/{rel_path}",
                    tofile=f"codebase/{rel_path}"
                ))
                diff_text = ''.join(diff_lines)
                
                # File was modified
                diff.append({
                    'type': 'modified',
                    'path': rel_path,
                    'old_content': snapshot_content,  # Original content from snapshot
                    'new_content': codebase_content,  # Modified content in codebase
                    'diff': diff_text,
                    'snapshot_path': os.path.join(snapshot_dir, rel_path),
                    'codebase_path': os.path.join(codebase_dir, rel_path)
                })
                logging.debug(f"Found modified file: {rel_path}")
        else:
            # File exists in snapshot but not in codebase - it was deleted
            diff.append({
                'type': 'deleted',
                'path': rel_path,
                'content': snapshot_content,
                'snapshot_path': os.path.join(snapshot_dir, rel_path),
                'codebase_path': None
            })
            logging.debug(f"Found deleted file: {rel_path}")
    
    # Find additions (files that are in codebase but weren't in snapshot)
    for rel_path, codebase_content in codebase_files.items():
        if rel_path not in snapshot_files:
            # File exists only in codebase - it's a new addition
            diff.append({
                'type': 'added',
                'path': rel_path,
                'content': codebase_content,
                'snapshot_path': None,
                'codebase_path': os.path.join(codebase_dir, rel_path)
            })
            logging.debug(f"Found added file: {rel_path}")
    
    return diff

def user_selection(diff: List[Dict]) -> List[Dict]:
    """
    Prompt the user to accept or reject each change.
    The changes are framed as "Do you want to keep this change from the original snapshot?"
    
    Args:
        diff: List of change objects from compare_codebase
        
    Returns:
        List of accepted change objects
    """
    accepted_changes = []
    
    # Convert to logging for informational messages
    logging.info(f"\nFound {len(diff)} changes between snapshot (original) and codebase (current).")
    
    for i, change in enumerate(diff):
        change_type = change['type']
        path = change['path']
        
        # Convert to logging for status information
        logging.info(f"\n[{i+1}/{len(diff)}] {change_type.upper()}: {path}")
        
        if change_type == 'modified':
            # Show a condensed version of the diff
            logging.info("Diff preview (+ is current codebase, - is original snapshot):")
            diff_lines = change['diff'].splitlines()
            # Show at most 10 lines of diff
            preview_lines = 10
            if len(diff_lines) > preview_lines:
                logging.info('\n'.join(diff_lines[:preview_lines]))
                logging.info(f"... and {len(diff_lines) - preview_lines} more lines")
            else:
                logging.info(change['diff'])
            prompt = f"Keep this modification in {path}? (y=keep change, n=revert to snapshot): "
        elif change_type == 'added':
            logging.info("This file is new in your codebase (not in original snapshot)")
            prompt = f"Keep this new file {path}? (y=keep file, n=remove): "
        elif change_type == 'deleted':
            logging.info("This file was in the snapshot but has been deleted in your codebase")
            prompt = f"Keep deletion of {path}? (y=keep deleted, n=restore from snapshot): "
        
        # Still use wait_for_user_input for direct interaction
        while True:
            decision = wait_for_user_input(prompt + "(d to see detailed diff/q to quit): ").lower()
            
            if decision == 'y':
                accepted_changes.append(change)
                logging.debug(f"User accepted change for: {path}")
                break
            elif decision == 'n':
                logging.debug(f"User rejected change for: {path}")
                break
            elif decision == 'd' and change_type == 'modified':
                logging.info("\nDetailed diff:")
                logging.info(change['diff'])
            elif decision == 'q':
                logging.info("User chose to quit selection process")
                return accepted_changes
            else:
                logging.warning("Invalid choice. Please try again.")
    
    return accepted_changes

def apply_changes(accepted_changes: List[Dict], codebase_dir: str, snapshot_dir: str) -> None:
    """
    Apply the accepted changes to the codebase directory.
    For rejected changes, restore from snapshot.
    
    Args:
        accepted_changes: List of accepted change objects
        codebase_dir: Path to the codebase directory
        snapshot_dir: Path to the snapshot directory
    """
    for change in accepted_changes:
        change_type = change['type']
        path = change['path']
        
        logging.info(f"Keeping {change_type}: {path}")
        # No action needed for accepted changes as they're already in the codebase
    
    # Get all changes and find the rejected ones
    all_changes = compare_codebase(codebase_dir, snapshot_dir)
    rejected_changes = [c for c in all_changes if not any(
        ac['path'] == c['path'] and ac['type'] == c['type'] for ac in accepted_changes
    )]
    
    for change in rejected_changes:
        change_type = change['type']
        path = change['path']
        codebase_path = os.path.join(codebase_dir, path)
        snapshot_path = os.path.join(snapshot_dir, path)
        
        logging.info(f"Reverting {change_type}: {path}")
        
        if change_type == 'modified':
            # Restore original file from snapshot
            os.makedirs(os.path.dirname(codebase_path), exist_ok=True)
            shutil.copy2(snapshot_path, codebase_path)
        elif change_type == 'added':
            # Remove new file that wasn't in snapshot
            if os.path.exists(codebase_path):
                os.remove(codebase_path)
                # Clean up empty directories
                dir_path = os.path.dirname(codebase_path)
                while dir_path != codebase_dir:
                    if not os.listdir(dir_path):
                        os.rmdir(dir_path)
                        dir_path = os.path.dirname(dir_path)
                    else:
                        break
        elif change_type == 'deleted':
            # Restore deleted file from snapshot
            os.makedirs(os.path.dirname(codebase_path), exist_ok=True)
            shutil.copy2(snapshot_path, codebase_path)

def normalize_path(path):
    """
    Convert Windows paths to Linux paths
    - Replaces backslashes with forward slashes
    - Handles drive letters (C:\ becomes /mnt/c/)
    """
    # Replace backslashes with forward slashes
    path = path.replace('\\', '/')
    
    # Handle Windows drive letters (C:/ becomes /mnt/c/)
    if len(path) >= 2 and path[1] == ':':
        drive_letter = path[0].lower()
        path = f"/mnt/{drive_letter}{path[2:]}"
    
    return path

def compare_codebase_and_execute_changes(codebase_dir: str, snapshot_dir: str) -> bool:
    """
    Compare the codebase with the snapshot and apply the changes.
    
    Args:
        codebase_dir: Path to the current codebase directory
        snapshot_dir: Path to the snapshot directory
        
    Returns:
        Boolean indicating if all changes were accepted
    """
    logging.info(f"Comparing current codebase ({codebase_dir}) with original snapshot ({snapshot_dir})...")
    diff = compare_codebase(codebase_dir, snapshot_dir)
    accepted_changes = user_selection(diff)
    total_changes = len(diff)
    accepted_count = len(accepted_changes)
    all_changes_accepted = (accepted_count == total_changes)
    logging.info(f"\nKeeping {accepted_count} changes and reverting {total_changes - accepted_count} changes...")
    apply_changes(accepted_changes, codebase_dir, snapshot_dir)
    logging.info("Changes applied successfully!")
    return all_changes_accepted

def main():
    """
    Main function to run the codebase comparison and change application process
    """
    # Example usage - Use wait_for_user_input for direct interaction
    codebase_dir = wait_for_user_input("Enter the path to the codebase directory: ")
    snapshot_dir = wait_for_user_input("Enter the path to the snapshot directory: ")
    
    # Normalize paths (convert Windows paths to Linux paths if needed)
    codebase_dir = normalize_path(codebase_dir)
    snapshot_dir = normalize_path(snapshot_dir)
    
    # Compare the codebases
    logging.info(f"Comparing current codebase ({codebase_dir}) with original snapshot ({snapshot_dir})...")
    diff = compare_codebase(codebase_dir, snapshot_dir)
    
    # Get user selections
    accepted_changes = user_selection(diff)
    
    # Apply changes (keep accepted changes, revert rejected ones)
    total_changes = len(diff)
    accepted_count = len(accepted_changes)
    logging.info(f"\nKeeping {accepted_count} changes and reverting {total_changes - accepted_count} changes...")
    apply_changes(accepted_changes, codebase_dir, snapshot_dir)
    logging.info("Changes applied successfully!")

if __name__ == "__main__":
    main()