import unittest
import os
import sys
import json
import shutil
from unittest.mock import patch, MagicMock

# Add parent directory to path to import the main module
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.index.semantic_search import SemanticCodeSearch
from quick_edit import perform_semantic_search, generate_context_search_queries, plan_edits

class TestSemanticSearchQuickEdit(unittest.TestCase):
    """Test case for semantic search and quick edit functionality"""
    
    def setUp(self):
        """Set up test environment"""
        # Set test environment variables
        os.environ["MOCK_SEARCH"] = "1"
        self.test_codebase_path = os.path.join(os.path.dirname(__file__), 'test_codebase')
        self.original_codebase = {}
        
        # Save original content
        for root, dirs, files in os.walk(self.test_codebase_path):
            for file in files:
                file_path = os.path.join(root, file)
                with open(file_path, 'r') as f:
                    self.original_codebase[file_path] = f.read()
    
    def tearDown(self):
        """Clean up after tests"""
        # Restore original files
        for file_path, content in self.original_codebase.items():
            with open(file_path, 'w') as f:
                f.write(content)
        
        # Remove test environment variables
        if "MOCK_SEARCH" in os.environ:
            del os.environ["MOCK_SEARCH"]
    
    def test_semantic_search_mock(self):
        """Test basic semantic search functionality with mock mode"""
        # Set mock search environment variable
        os.environ["MOCK_SEARCH"] = "1"
        
        # Test the search function with mocked results
        results = perform_semantic_search(["test query"])
        
        # Verify we get the expected mock result
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["file_path"], "/path/to/file.py")
        self.assertEqual(results[0]["content"], "def example_function():\n    return 'Hello World'")
        self.assertEqual(results[0]["score"], 0.9)
    
    @patch('quick_edit.call_llm')
    def test_generate_context_search_queries(self, mock_call_llm):
        """Test that generate_context_search_queries works properly"""
        # Setup mock response
        mock_call_llm.return_value = json.dumps([
            "main function implementation", 
            "printing functionality"
        ])
        
        # Call the function
        edit_prompt = "Change the greeting message"
        result = generate_context_search_queries(edit_prompt)
        
        # Verify results
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0], "main function implementation")
        self.assertEqual(result[1], "printing functionality")
        
        # Verify the LLM was called correctly
        mock_call_llm.assert_called_once()
        args, kwargs = mock_call_llm.call_args
        self.assertIn(edit_prompt, kwargs.get('user_prompt', ''))
    
    @patch('quick_edit.call_llm')
    def test_plan_edits(self, mock_call_llm):
        """Test plan_edits function to ensure it creates a proper edit plan"""
        # Mock LLM response with a sample edit plan
        mock_plan = {
            "requires_fs_operations": False,
            "fs_operations": [],
            "code_edits": [
                {
                    "file_path": os.path.join(self.test_codebase_path, 'main.py'),
                    "edit_type": "modify",
                    "start_line": 0,
                    "end_line": 0,
                    "original_code": "print('Hello, Modified World!')",
                    "new_code": "print('Hello, Test World!')",
                    "description": "Updated greeting message"
                }
            ],
            "summary": "Updated the greeting message to 'Test World'"
        }
        mock_call_llm.return_value = json.dumps(mock_plan)
        
        # Create sample test data
        edit_prompt = "Change the greeting message to 'Test World'"
        edit_snippets = [{
            "file_path": os.path.join(self.test_codebase_path, 'main.py'),
            "start_line": 0,
            "end_line": 0,
            "content": "print('Hello, Modified World!')",
            "score": 0.9
        }]
        context_snippets = [{
            "file_path": os.path.join(self.test_codebase_path, 'main.py'),
            "start_line": 0,
            "end_line": 7,
            "content": "print('Hello, Modified World!')\n\ndef main():\n    print('Running main')\n\nif __name__ == '__main__':\n    main()",
            "score": 0.9
        }]
        mock_dag = {}
        mock_structure = {
            "files": {
                os.path.join(self.test_codebase_path, 'main.py'): {
                    "type": "file",
                    "children": []
                }
            }
        }
        
        # Call plan_edits
        result = plan_edits(edit_prompt, edit_snippets, context_snippets, mock_structure, mock_dag)
        
        # Verify the LLM was called correctly
        mock_call_llm.assert_called_once()
        
        # Verify the result matches the expected plan
        self.assertEqual(result, mock_plan)
        self.assertFalse(result["requires_fs_operations"])
        self.assertEqual(len(result["code_edits"]), 1)
        self.assertEqual(result["code_edits"][0]["edit_type"], "modify")
        self.assertEqual(result["code_edits"][0]["new_code"], "print('Hello, Test World!')")
        self.assertEqual(result["summary"], "Updated the greeting message to 'Test World'")


if __name__ == '__main__':
    unittest.main()