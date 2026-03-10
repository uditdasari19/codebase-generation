#!/usr/bin/env python3
"""
Migration script to clean up semantic search cache directories and consolidate them.
This script:
1. Finds all semantic search cache directories
2. Moves all valid cache files into the main .semantic_search_cache directory
3. Deletes empty directories
4. Renames snapshot cache files with proper prefixes
"""

import os
import shutil
import glob
import re

# Main cache directory
MAIN_CACHE_DIR = ".semantic_search_cache"

def main():
    print("Starting semantic search cache cleanup...")
    
    # Get base directory (assuming this script is run from project root)
    base_dir = os.getcwd()
    
    # Ensure main cache directory exists
    main_cache_path = os.path.join(base_dir, MAIN_CACHE_DIR)
    os.makedirs(main_cache_path, exist_ok=True)
    
    # Find all semantic search cache directories
    search_pattern = os.path.join(base_dir, ".semantic_search_cache*")
    cache_dirs = glob.glob(search_pattern)
    
    print(f"Found {len(cache_dirs)} semantic search cache directories")
    
    # Process each directory
    for cache_dir in cache_dirs:
        # Skip the main cache directory
        if cache_dir == main_cache_path:
            continue
        
        print(f"Processing {cache_dir}...")
        
        # Check if it's a snapshot directory
        snapshot_match = re.search(r'_snapshot_(\d+)$', cache_dir)
        snapshot_id = snapshot_match.group(1) if snapshot_match else None
        
        # Get all pkl files in the directory
        pkl_files = glob.glob(os.path.join(cache_dir, "*.pkl"))
        
        if not pkl_files:
            print(f"  No cache files found in {cache_dir}, deleting directory...")
            try:
                os.rmdir(cache_dir)
                print(f"  Deleted {cache_dir}")
            except OSError as e:
                print(f"  Error deleting directory: {e}")
            continue
        
        # Process each cache file
        for file_path in pkl_files:
            file_name = os.path.basename(file_path)
            
            # If it's a snapshot, add prefix to filename
            if snapshot_id:
                new_file_name = f"snapshot_{snapshot_id}_{file_name}"
            else:
                new_file_name = file_name
            
            new_file_path = os.path.join(main_cache_path, new_file_name)
            
            # Copy the file to the main cache directory
            try:
                print(f"  Moving {file_name} to {new_file_path}")
                shutil.copy2(file_path, new_file_path)
                
                # Delete the original file
                os.remove(file_path)
                print(f"  Deleted original file {file_path}")
            except Exception as e:
                print(f"  Error processing file {file_path}: {e}")
        
        # Try to delete the now-empty directory
        try:
            os.rmdir(cache_dir)
            print(f"  Deleted directory {cache_dir}")
        except OSError as e:
            print(f"  Error deleting directory: {e}")
    
    print("Semantic search cache cleanup complete")

if __name__ == "__main__":
    main()