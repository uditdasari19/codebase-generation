#!/usr/bin/env python3
"""
Direct test for execute_code_edits function to fix file editing issues
"""

import os
import sys

# Add parent directory to path to import the main module
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from quick_edit import execute_code_edits
from utils.cbdbg.complete_edit import get_code_from_dag_or_structure
from utils.cbdbg.complete_formatting import update_code_in_dag_and_structure
import shutil

def main():
    """Test execute_code_edits directly"""
    print("\n========== DIRECT EXECUTE_CODE_EDITS TEST ==========\n")
    
    # Path to test codebase
    TEST_CODEBASE_PATH = os.path.join(os.path.dirname(__file__), 'test_codebase')
    MAIN_PY_PATH = os.path.join(TEST_CODEBASE_PATH, 'main.py')
    
    # Create a backup of the original file
    BACKUP_PATH = MAIN_PY_PATH + '.bak'
    shutil.copy2(MAIN_PY_PATH, BACKUP_PATH)
    
    try:
        # Read the file content
        with open(MAIN_PY_PATH, 'r') as f:
            original_content = f.read()
            original_lines = original_content.splitlines()
        print(f"Original file content:\n{original_content}")
        
        # Create minimal working dag and codebase_structure
        dag = {}
        codebase_structure = {
            "files": {}
        }
        
        # Set up the file in both structures directly
        dag[MAIN_PY_PATH] = {
            "rawc": original_content,
            "rawc_lines": original_lines,
            "analysis": {
                "rawc_lines": original_lines
            },
            "filepath": MAIN_PY_PATH,
            "programming_language": "Python",
            "description": "Test main.py file"
        }
        
        codebase_structure["files"][MAIN_PY_PATH] = {
            "type": "file",
            "children": [],
            "rawc": original_content,
            "rawc_lines": original_lines
        }
        
        # Create a simple edit plan
        edit_plan = {
            "requires_fs_operations": False,
            "fs_operations": [],
            "code_edits": [
                {
                    "file_path": MAIN_PY_PATH,
                    "edit_type": "modify",
                    "start_line": 0,  # First line (0-indexed)
                    "end_line": 0,    # First line (0-indexed)
                    "original_code": "print('Hello, Modified World!')",
                    "new_code": "print('Hello, World!')",
                    "description": "Change greeting message"
                }
            ],
            "summary": "Update the greeting message"
        }
        
        # Execute the edits
        print("\nExecuting code edits...")
        edit_summaries = execute_code_edits(dag, codebase_structure, edit_plan)
        print(f"Executed {len(edit_summaries)} edit(s)")
        
        # Check dag and codebase_structure to see if they were updated
        updated_rawc, updated_lines = get_code_from_dag_or_structure(dag, codebase_structure, MAIN_PY_PATH)
        print("\nUpdated content in memory:")
        print(updated_rawc)
        
        # Now write the changes to the actual file to test end-to-end
        print("\nWriting changes to file...")
        with open(MAIN_PY_PATH, 'w') as f:
            f.write(updated_rawc)
            
        # Read back the file to verify changes
        with open(MAIN_PY_PATH, 'r') as f:
            final_content = f.read()
        
        print("\nFinal file content:")
        print(final_content)
        
        # Verify the change
        if "Hello, World!" in final_content:
            print("\nSUCCESS: The edit was applied correctly!")
        else:
            print("\nFAILURE: The edit was not applied correctly.")
    
    finally:
        # Restore the original file
        shutil.copy2(BACKUP_PATH, MAIN_PY_PATH)
        os.remove(BACKUP_PATH)
        print("\nOriginal file restored.")

if __name__ == "__main__":
    main()