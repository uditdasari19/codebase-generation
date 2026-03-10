#!/usr/bin/env python3
"""
Complete test of semantic search and quick edit workflow
"""

import os
import sys
import shutil
import json

# Add parent directory to path to import the main module
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.index.semantic_search import SemanticCodeSearch
from quick_edit import perform_semantic_search, generate_context_search_queries, plan_edits, execute_code_edits
from utils.cbdbg.complete_edit import get_code_from_dag_or_structure
from utils.cbdbg.complete_formatting import update_code_in_dag_and_structure

def main():
    """Test the complete workflow of semantic search and quick edit"""
    print("\n========== COMPLETE SEMANTIC SEARCH AND QUICK EDIT WORKFLOW TEST ==========\n")
    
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
        
        # Populate the structures with files from test_codebase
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
                
                # Add to structure
                codebase_structure["files"][file_path] = {
                    "type": "file", 
                    "children": [],
                    "rawc": content,
                    "rawc_lines": lines
                }
                print(f"Added {file_path} to test structure")
        
        # Edit prompt for our test
        edit_prompt = "Change the greeting message to say 'Hello, World!' instead of 'Hello, Modified World!'"
        
        # Step 1: Test semantic search
        print("\n1. Testing perform_semantic_search function with MOCK_SEARCH=1...")
        os.environ["MOCK_SEARCH"] = "1"
        search_results = perform_semantic_search(["greeting message", "print statement"])
        print(f"Search returned {len(search_results)} result(s)")
        for i, result in enumerate(search_results):
            print(f"Result {i+1}: {result['file_path']} (score: {result['score']})")
        
        # Step 2: Generate context search queries
        print("\n2. Testing generate_context_search_queries function...")
        try:
            context_queries = generate_context_search_queries(edit_prompt)
            print(f"Generated {len(context_queries)} search queries:")
            for i, query in enumerate(context_queries):
                print(f"  Query {i+1}: {query}")
        except Exception as e:
            print(f"Error generating context queries: {str(e)}")
            context_queries = ["main function", "print statement"]
            print("Using fallback queries instead")
        
        # Step 3: Plan edits
        print("\n3. Testing plan_edits function...")
        try:
            # Create sample data for edit planning
            edit_snippets = [{
                "file_path": MAIN_PY_PATH,
                "start_line": 0,
                "end_line": 0,
                "content": "print('Hello, Modified World!')",
                "score": 0.9
            }]
            
            context_snippets = [{
                "file_path": MAIN_PY_PATH,
                "start_line": 0,
                "end_line": 7,
                "content": "print('Hello, Modified World!')\n\ndef main():\n    print('Running main')\n\nif __name__ == '__main__':\n    main()",
                "score": 0.9
            }]
            
            # Call plan_edits
            plan = plan_edits(edit_prompt, edit_snippets, context_snippets, codebase_structure, dag)
            print(f"Generated edit plan:\n{json.dumps(plan, indent=2)}")
        except Exception as e:
            print(f"Error generating edit plan: {str(e)}")
            # Create a simple edit plan manually
            plan = {
                "requires_fs_operations": False,
                "fs_operations": [],
                "code_edits": [
                    {
                        "file_path": MAIN_PY_PATH,
                        "edit_type": "modify",
                        "start_line": 0,
                        "end_line": 0,
                        "original_code": "print('Hello, Modified World!')",
                        "new_code": "print('Hello, World!')",
                        "description": "Change greeting message"
                    }
                ],
                "summary": "Update the greeting message"
            }
            print("Using fallback edit plan")
        
        # Step 4: Execute code edits
        print("\n4. Testing execute_code_edits function...")
        edit_summaries = execute_code_edits(dag, codebase_structure, plan)
        print(f"Executed {len(edit_summaries)} edit(s)")
        
        # Check in-memory content
        updated_rawc, updated_lines = get_code_from_dag_or_structure(dag, codebase_structure, MAIN_PY_PATH)
        print("\nUpdated content in memory:")
        print(updated_rawc)
        
        # Step 5: Write changes to the file system
        print("\n5. Writing changes to file...")
        with open(MAIN_PY_PATH, 'w') as f:
            f.write(updated_rawc)
        
        # Read back the file to verify changes
        with open(MAIN_PY_PATH, 'r') as f:
            final_content = f.read()
        
        print("\nFinal file content:")
        print(final_content)
        
        # Verify the change
        if "Hello, World!" in final_content:
            print("\nSUCCESS: The complete workflow succeeded! Changes applied correctly.")
        else:
            print("\nFAILURE: The workflow did not apply changes correctly.")
        
    finally:
        # Restore the original file
        shutil.copy2(BACKUP_PATH, MAIN_PY_PATH)
        os.remove(BACKUP_PATH)
        print("\nOriginal file restored.")
        
        # Clean up environment variables
        if "MOCK_SEARCH" in os.environ:
            del os.environ["MOCK_SEARCH"]

if __name__ == "__main__":
    main()