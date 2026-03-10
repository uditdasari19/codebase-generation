import os
import sys
import unittest
from unittest.mock import patch, MagicMock, mock_open
import json

# Add the project root to path to import modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import quick_edit
from models import call_llm, call_37_sonnet
from utils.index.semantic_search import get_search_instance
from search import search_answer


class TestQuickEdit(unittest.TestCase):
    """Test suite for the quick edit feature"""

    def setUp(self):
        """Set up test fixtures"""
        # Create mock dag
        self.mock_dag = {
            "/path/to/file.py": {
                "rawc": "def example_function():\n    return 'Hello World'\n",
                "rawc_lines": ["def example_function():", "    return 'Hello World'"],
                "info": MagicMock()
            }
        }
        
        # Create mock codebase structure
        self.mock_structure = {
            "path": {
                "to": {
                    "file.py": {
                        "filename": "file.py",
                        "filepath": "/path/to/file.py",
                        "description": "Example file",
                        "rawc": "def example_function():\n    return 'Hello World'\n",
                        "rawc_lines": ["def example_function():", "    return 'Hello World'"]
                    }
                }
            }
        }
        
        # Mock semantic search result
        self.mock_search_result = [
            {
                "file_path": "/path/to/file.py",
                "start_line": 0,
                "end_line": 1,
                "content": "def example_function():\n    return 'Hello World'",
                "score": 0.9
            }
        ]

    @patch('quick_edit.call_llm')
    def test_generate_context_search_queries(self, mock_call_llm):
        """Test generation of context search queries"""
        # Mock the model response
        mock_call_llm.return_value = '["query1", "query2", "query3"]'
        
        # Call the function
        result = quick_edit.generate_context_search_queries("Add error handling to function")
        
        # Verify results
        self.assertEqual(len(result), 3)
        self.assertEqual(result, ["query1", "query2", "query3"])
        mock_call_llm.assert_called_once()

    @patch('quick_edit.call_llm')
    def test_generate_context_search_queries_error(self, mock_call_llm):
        """Test error handling in search query generation"""
        # Mock an invalid JSON response
        mock_call_llm.return_value = 'invalid json'
        
        # Call the function
        result = quick_edit.generate_context_search_queries("Add error handling to function")
        
        # Verify it falls back to the default query
        self.assertEqual(len(result), 1)
        self.assertEqual(result, ["Add error handling to function"])

    @patch('quick_edit.get_search_instance')
    @patch('os.environ')
    def test_perform_semantic_search(self, mock_environ, mock_get_search_instance):
        """Test semantic search for code snippets"""
        # Ensure MOCK_SEARCH is NOT set
        mock_environ.get.return_value = None
        
        # Setup mock search instance
        mock_search = MagicMock()
        mock_search.search.return_value = {
            "query_0": [self.mock_search_result[0]],
            "query_1": [self.mock_search_result[0]]  # Duplicate result
        }
        mock_get_search_instance.return_value = mock_search
        
        # Call the function
        result = quick_edit.perform_semantic_search(["query1", "query2"])
        
        # Verify results have duplicates removed
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["file_path"], "/path/to/file.py")
        
        # Verify search was called once with both queries (concurrent search)
        mock_search.search.assert_called_once()
        
        # Verify query dictionary format (both queries at once)
        call_args = mock_search.search.call_args[0][0]
        self.assertEqual(len(call_args), 2)
        self.assertEqual(call_args["query_0"], "query1")
        self.assertEqual(call_args["query_1"], "query2")

    @patch('quick_edit.call_llm')
    def test_plan_edits(self, mock_call_llm):
        """Test edit planning functionality"""
        # Mock the model response
        mock_plan = {
            "requires_fs_operations": False,
            "fs_operations": [],
            "code_edits": [
                {
                    "file_path": "/path/to/file.py",
                    "edit_type": "modify",
                    "start_line": 0,
                    "end_line": 1,
                    "original_code": "def example_function():\n    return 'Hello World'",
                    "new_code": "def example_function():\n    print('Executing function')\n    return 'Hello World'",
                    "description": "Add logging to function"
                }
            ],
            "summary": "Added logging to example_function"
        }
        mock_call_llm.return_value = json.dumps(mock_plan)
        
        # Call the function
        result = quick_edit.plan_edits(
            "Add logging", 
            self.mock_search_result, 
            self.mock_search_result, 
            self.mock_structure, 
            self.mock_dag
        )
        
        # Verify results
        self.assertEqual(result["requires_fs_operations"], False)
        self.assertEqual(len(result["code_edits"]), 1)
        self.assertEqual(result["summary"], "Added logging to example_function")
        mock_call_llm.assert_called_once()

    def test_execute_code_edits(self):
        """Test execution of code edits"""
        # Create edit plan
        edit_plan = {
            "code_edits": [
                {
                    "file_path": "/path/to/file.py",
                    "edit_type": "modify",
                    "start_line": 0,
                    "end_line": 1,
                    "original_code": "def example_function():\n    return 'Hello World'",
                    "new_code": "def example_function():\n    print('Executing function')\n    return 'Hello World'",
                    "description": "Add logging to function"
                }
            ]
        }
        
        # Mock the required functions
        with patch('quick_edit.get_code_from_dag_or_structure') as mock_get_code:
            mock_get_code.return_value = (
                "def example_function():\n    return 'Hello World'\n",
                ["def example_function():", "    return 'Hello World'"]
            )
            
            # Mock update_code_in_dag_and_structure which is imported inside the function
            with patch('utils.cbdbg.complete_formatting.update_code_in_dag_and_structure') as mock_update:
                
                # Call the function
                result = quick_edit.execute_code_edits(self.mock_dag, self.mock_structure, edit_plan)
                
                # Verify results
                self.assertEqual(len(result), 1)
                self.assertEqual(result[0]["file_path"], "/path/to/file.py")
                self.assertEqual(result[0]["edit_type"], "modify")
                mock_update.assert_called_once()

    @patch('quick_edit.call_llm')
    def test_summarize_edit(self, mock_call_llm):
        """Test edit summarization"""
        # Mock the model response
        mock_call_llm.return_value = "Added logging statement to function"
        
        # Call the function
        result = quick_edit.summarize_edit(
            "def example_function():\n    return 'Hello World'",
            "def example_function():\n    print('Executing function')\n    return 'Hello World'",
            "/path/to/file.py"
        )
        
        # Verify results
        self.assertEqual(result, "Added logging statement to function")
        mock_call_llm.assert_called_once()

    @patch('quick_edit.extract_questions')
    @patch('quick_edit.call_37_sonnet')
    def test_edit_with_questions(self, mock_call_37_sonnet, mock_extract_questions):
        """Test the editing with questions workflow"""
        # Setup mocks
        mock_extract_questions.return_value = ["How does the logging system work?"]
        mock_call_37_sonnet.side_effect = [
            "I need more information <QUESTION>How does the logging system work?</QUESTION>",
            "```python\ndef example_function():\n    print('Executing function')\n    return 'Hello World'\n```"
        ]
        
        # Mock answer_search_questions
        with patch('quick_edit.answer_search_questions') as mock_answer:
            mock_answer.return_value = {
                "How does the logging system work?": "The system uses print statements for basic logging."
            }
            
            # Create simplified process_quick_edit environment
            with patch('quick_edit.extract_final_code') as mock_extract_code:
                mock_extract_code.return_value = "def example_function():\n    print('Executing function')\n    return 'Hello World'"
                
                # Create test data
                edit_plan = {
                    "code_edits": [
                        {
                            "file_path": "/path/to/file.py",
                            "edit_type": "modify",
                            "start_line": 0,
                            "end_line": 1,
                            "original_code": "def example_function():\n    return 'Hello World'",
                            "description": "Add logging to function"
                        }
                    ],
                    "summary": "Adding logging to functions"
                }
                
                # Mock key components needed for test
                with patch('quick_edit.detect_fs_operations') as mock_detect_fs:
                    mock_detect_fs.return_value = {"requires_fs_operations": False}
                    
                    with patch('quick_edit.generate_context_search_queries') as mock_gen_queries:
                        mock_gen_queries.return_value = ["query1"]
                        
                        with patch('quick_edit.perform_semantic_search') as mock_search:
                            mock_search.return_value = self.mock_search_result
                            
                            with patch('quick_edit.generate_edit_search_queries') as mock_gen_edit_queries:
                                mock_gen_edit_queries.return_value = ["edit_query1"]
                                
                                with patch('quick_edit.plan_edits') as mock_plan:
                                    mock_plan.return_value = edit_plan
                                    
                                    with patch('quick_edit.execute_code_edits') as mock_execute:
                                        # Use a more generic expected summary - simply assert it exists rather than exact matching
                                        mock_execute.return_value = [{
                                            "file_path": "/path/to/file.py",
                                            "edit_type": "modify",
                                            "summary": "Added a print statement at the beginning of the function before returning the value."
                                        }]
                                        
                                        # Mock summarize_edit to return what we need
                                        with patch('quick_edit.summarize_edit') as mock_summarize:
                                            mock_summarize.return_value = "Added a print statement at the beginning of the function before returning the value."
                                            
                                            # Call the function
                                            result = quick_edit.process_quick_edit(
                                                self.mock_dag,
                                                self.mock_structure,
                                                "Add logging to example_function"
                                            )
                                            
                                            # Verify results
                                            self.assertEqual(len(result["edits"]), 1)
                                            # Verify the summary correctly matches what we expect
                                            self.assertEqual(
                                                result["edits"][0]["summary"], 
                                                "Added a print statement at the beginning of the function before returning the value."
                                            )
                                            mock_answer.assert_called_once()
                                            # Verify 37_sonnet called twice (initial + after answers)
                                            self.assertEqual(mock_call_37_sonnet.call_count, 2)

    def test_extract_questions(self):
        """Test extraction of questions from editor response"""
        # Test with single question
        text = "I need more information about this <QUESTION>How does the logging system work?</QUESTION>"
        result = quick_edit.extract_questions(text)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0], "How does the logging system work?")
        
        # Test with multiple questions
        text = """
        I have multiple questions:
        <QUESTION>How does the config system work?</QUESTION>
        <QUESTION>What's the format for log messages?</QUESTION>
        """
        result = quick_edit.extract_questions(text)
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0], "How does the config system work?")
        self.assertEqual(result[1], "What's the format for log messages?")
        
        # Test with no questions
        text = "I have all the information I need."
        result = quick_edit.extract_questions(text)
        self.assertEqual(len(result), 0)

    def test_extract_final_code(self):
        """Test extraction of final code from editor response"""
        # Test with code block - note that we're using the actual spacing from the function
        # implementation in quick_edit.py
        text = """
        Here's my implementation:
        
        ```python
        def example_function():
            print('Executing function')
            return 'Hello World'
        ```
        """
        result = quick_edit.extract_final_code(text)
        # Verify the content without exact whitespace matching
        self.assertIn("def example_function()", result)
        self.assertIn("print('Executing function')", result)
        self.assertIn("return 'Hello World'", result)
        
        # Test with multiple code blocks (should take the last one)
        text = """
        I first thought of:
        
        ```python
        def example_function():
            print('First version')
            return 'Hello World'
        ```
        
        But this is better:
        
        ```python
        def example_function():
            print('Final version')
            return 'Hello World'
        ```
        """
        result = quick_edit.extract_final_code(text)
        # Verify the content without exact whitespace matching
        self.assertIn("def example_function()", result)
        self.assertIn("print('Final version')", result)
        self.assertIn("return 'Hello World'", result)
        
        # Test with no code blocks
        text = "I implemented the function as requested."
        result = quick_edit.extract_final_code(text)
        self.assertEqual(result, "I implemented the function as requested.")

    def test_remove_rawc_from_structure(self):
        """Test removal of rawc and rawc_lines from structure"""
        # Create test structure
        structure = {
            "file1.py": {
                "filename": "file1.py",
                "filepath": "/path/to/file1.py",
                "rawc": "code content",
                "rawc_lines": ["code", "content"],
                "description": "Description"
            },
            "dir": {
                "file2.py": {
                    "filename": "file2.py",
                    "filepath": "/path/to/dir/file2.py",
                    "rawc": "more code",
                    "rawc_lines": ["more", "code"],
                    "description": "Another description"
                }
            }
        }
        
        # Remove rawc and rawc_lines
        result = quick_edit.remove_rawc_from_structure(structure)
        
        # Verify they're removed
        self.assertNotIn("rawc", result["file1.py"])
        self.assertNotIn("rawc_lines", result["file1.py"])
        self.assertEqual(result["file1.py"]["description"], "Description")
        
        self.assertNotIn("rawc", result["dir"]["file2.py"])
        self.assertNotIn("rawc_lines", result["dir"]["file2.py"])
        self.assertEqual(result["dir"]["file2.py"]["description"], "Another description")


if __name__ == '__main__':
    unittest.main()