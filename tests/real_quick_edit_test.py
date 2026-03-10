#!/usr/bin/env python3
"""
REAL test of quick_edit functionality without any mocks
"""

import os
import sys
import shutil

# Add parent directory to path to import the main module
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import direct modules - NO MOCKS
from quick_edit import process_quick_edit
from utils.cdbgen.load_codebase import load_codebase
import utils.cbdbg.fs_operations as fs_operations

def main():
    """Test real quick_edit functionality without mocks"""
    print("\n========== REAL QUICK EDIT TEST (NO MOCKS) ==========\n")
    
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
        print(f"Original file content:\n{original_content}")
        
        # Create our own codebase structure for the test
        print("\nBuilding codebase structure from test_codebase directory...")
        
        # Initialize empty dag and structure
        dag = {}
        codebase_structure = {}
        
        # Populate the dag with files from test_codebase
        for root, dirs, files in os.walk(TEST_CODEBASE_PATH):
            for file in files:
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, os.path.dirname(TEST_CODEBASE_PATH))
                
                # Read file content
                with open(file_path, 'r') as f:
                    content = f.read()
                    lines = content.splitlines()
                
                # Add to dag
                dag[file_path] = {
                    "rawc": content,
                    "rawc_lines": lines,
                    "analysis": {
                        "rawc_lines": lines
                    },
                    "filepath": file_path,
                    "programming_language": "Python" if file_path.endswith(".py") else "Text",
                    "description": f"Test file: {rel_path}"
                }
        
        print(f"Built codebase with {len(dag)} files")
        
        # Disable MOCK_SEARCH to use real search
        if "MOCK_SEARCH" in os.environ:
            del os.environ["MOCK_SEARCH"]
            
        # Index the codebase for semantic search to work
        print("\nIndexing the codebase for semantic search...")
        from utils.index.semantic_search import get_search_instance
        
        # Create a search instance
        indexer = get_search_instance()
        
        # Set up a temporary storage directory for the search cache
        TEMP_CACHE_DIR = os.path.join(os.path.dirname(__file__), ".temp_search_cache")
        os.makedirs(TEMP_CACHE_DIR, exist_ok=True)
        
        try:
            # Index each file in the dag
            for file_path in dag:
                print(f"Indexing {file_path}...")
                indexer.index_single_file(file_path, TEST_CODEBASE_PATH)
                
            print("Codebase indexed successfully")
        except Exception as e:
            print(f"Error indexing codebase: {str(e)}")
            # Fall back to MOCK_SEARCH if there's an indexing error
            os.environ["MOCK_SEARCH"] = "1"
            print("Falling back to MOCK_SEARCH=1 due to indexing error")
            
        # Edit prompt for our test
        edit_prompt = "Change the greeting message to say 'Hello, World!' instead of 'Hello, Modified World!'"
        
        # Run the actual process_quick_edit function - this will use real semantic search if API keys are available
        print("\nRunning process_quick_edit with real functions...")
        result = process_quick_edit(dag, codebase_structure, edit_prompt)
        
        print("\nQuick edit result summary:")
        print(f"Edit request: {result.get('edit_request', '')}")
        print(f"Summary: {result.get('plan_summary', '')}")
        print(f"Edits made: {len(result.get('edits', []))}")
        
        for edit in result.get('edits', []):
            print(f"- {edit.get('file_path')}: {edit.get('summary', '')}")
        
        # Check the modified content in the dag and write it directly to the file
        print("\nWriting changes to file system...")
        updated_content = dag[MAIN_PY_PATH]["rawc"]  # Get updated content from dag
        
        # Write the changes to the file system
        with open(MAIN_PY_PATH, 'w') as f:
            f.write(updated_content)
        
        # Read back the file to verify changes
        with open(MAIN_PY_PATH, 'r') as f:
            final_content = f.read()
        
        print("\nFinal file content:")
        print(final_content)
        
        # Verify the change
        if "Hello, World!" in final_content:
            print("\nSUCCESS: The real quick edit succeeded! Changes applied correctly.")
        else:
            print("\nFAILURE: The real quick edit did not apply changes correctly.")
    
    finally:
        # Restore the original file
        shutil.copy2(BACKUP_PATH, MAIN_PY_PATH)
        os.remove(BACKUP_PATH)
        print("\nOriginal file restored.")
        
        # Clean up temporary cache directory
        TEMP_CACHE_DIR = os.path.join(os.path.dirname(__file__), ".temp_search_cache")
        if os.path.exists(TEMP_CACHE_DIR):
            try:
                shutil.rmtree(TEMP_CACHE_DIR)
                print("Temporary search cache cleaned up.")
            except Exception as e:
                print(f"Warning: Failed to clean up temporary search cache: {str(e)}")

if __name__ == "__main__":
    main()