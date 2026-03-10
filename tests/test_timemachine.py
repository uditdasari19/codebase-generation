#!/usr/bin/env python3
"""
Test script for the time machine functionality.
"""

import os
import sys
import time
import random
import string

# Add the project root directory to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.timemachine import (
    get_time_machine,
    create_snapshot,
    list_snapshots
)

def random_string(length=10):
    """Generate a random string."""
    return ''.join(random.choice(string.ascii_letters) for _ in range(length))

def create_random_file(base_dir, path, content=None):
    """Create a random file with specified path and optional content."""
    full_path = os.path.join(base_dir, path)
    
    # Create parent directories if they don't exist
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    
    # Create content if not provided
    if content is None:
        content = f"This is a random file: {random_string(20)}\n"
        content += f"Created at: {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
        content += f"With some random content: {random_string(50)}\n"
    
    # Write the file
    with open(full_path, 'w') as f:
        f.write(content)
    
    return full_path

def main():
    """Test the time machine functionality."""
    test_dir = "test_codebase"
    
    print("=== Time Machine Test ===")
    
    # Create a test directory
    print(f"\nCreating test directory: {test_dir}")
    os.makedirs(test_dir, exist_ok=True)
    
    # Create some initial files
    print("\nCreating initial files...")
    create_random_file(test_dir, "main.py", "print('Hello, World!')\n")
    create_random_file(test_dir, "utils/helper.py", "def helper():\n    return 'Helper function'\n")
    create_random_file(test_dir, "data/config.json", '{"version": "1.0", "name": "test_config"}\n')
    
    # Create the first snapshot
    print("\nCreating first snapshot...")
    snapshot1 = create_snapshot(
        source_dir=test_dir,
        description="Initial version with basic files",
        operation_type="test",
        force=True
    )
    print(f"Created snapshot: {snapshot1}")
    
    # Modify some files and add new ones
    print("\nModifying files for second snapshot...")
    create_random_file(test_dir, "main.py", "print('Hello, Modified World!')\n\ndef main():\n    print('Running main')\n\nif __name__ == '__main__':\n    main()\n")
    create_random_file(test_dir, "utils/new_module.py", "def new_function():\n    return 'New function'\n")
    
    # Create the second snapshot
    print("\nCreating second snapshot...")
    snapshot2 = create_snapshot(
        source_dir=test_dir,
        description="Added main function and new module",
        operation_type="test"
    )
    print(f"Created snapshot: {snapshot2}")
    
    # Make more changes
    print("\nMaking more changes for third snapshot...")
    os.remove(os.path.join(test_dir, "data/config.json"))  # Delete a file
    create_random_file(test_dir, "data/new_config.yaml", "version: 1.0\nname: test_config\n")
    create_random_file(test_dir, "tests/test_main.py", "def test_main():\n    assert True\n")
    
    # Create the third snapshot
    print("\nCreating third snapshot...")
    snapshot3 = create_snapshot(
        source_dir=test_dir,
        description="Replaced config file and added tests",
        operation_type="test"
    )
    print(f"Created snapshot: {snapshot3}")
    
    # List all snapshots
    print("\nListing all snapshots:")
    snapshots = list_snapshots()
    for i, snapshot in enumerate(snapshots):
        timestamp = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(snapshot['timestamp']))
        print(f"{i+1}. {snapshot['id']} - {timestamp} - {snapshot['description']}")
    
    # Get the time machine instance for more operations
    print("\nGetting time machine instance for advanced operations...")
    tm = get_time_machine()
    
    # Show diff between first and last snapshot
    print("\nComparing first and last snapshots:")
    if snapshot1 and snapshot3:
        diff = tm.get_diff_summary(snapshot1, snapshot3)
        print(f"  Added files: {diff['added_count']}")
        print(f"  Removed files: {diff['removed_count']}")
        print(f"  Modified files: {diff['modified_count']}")
        print(f"  Unchanged files: {diff['unchanged_count']}")
        
        if diff['added_files']:
            print("\n  Files added:")
            for file in diff['added_files']:
                print(f"    + {file}")
                
        if diff['removed_files']:
            print("\n  Files removed:")
            for file in diff['removed_files']:
                print(f"    - {file}")
                
        if diff['modified_files']:
            print("\n  Files modified:")
            for file in diff['modified_files']:
                print(f"    * {file}")
    
    print("\nTime machine test completed successfully!")

if __name__ == "__main__":
    main()