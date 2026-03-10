#!/usr/bin/env python3
"""
Test for the iterative feedback loop in apply_edit_with_search_queries function
"""

import os
import sys
import unittest
from unittest.mock import patch, MagicMock, call

# Add the parent directory to the path so we can import the modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Mock tiktoken before importing any modules that might use it
sys.modules['tiktoken'] = MagicMock()

# Import the complete module first
import utils.cbdbg.complete_edit as complete_edit

class TestApplyEditFeedbackLoop(unittest.TestCase):
    """Test case for the iterative feedback loop in apply_edit_with_search_queries"""

    @patch('utils.cbdbg.complete_edit.request_codebase_search_queries')
    @patch('utils.cbdbg.complete_edit.request_external_search_queries')
    @patch('utils.cbdbg.complete_edit.retrieve_search_info')
    @patch('models.call_37_sonnet')  # Patch the actual module where call_37_sonnet is defined
    def test_apply_edit_iterative_feedback(self, mock_call_37_sonnet, 
                                          mock_retrieve_search_info, mock_request_external_queries, 
                                          mock_request_codebase_queries):
        """Test that apply_edit_with_search_queries performs iterative search refinement"""
        # Setup mocks
        mock_request_codebase_queries.return_value = ["Python error handling patterns"]
        
        # Mock external queries with a sequence of responses to simulate iterations
        mock_request_external_queries.side_effect = [
            ["Python file handling best practices"],  # First iteration
            ["Python exception hierarchy"],           # Second iteration
            "NO_MORE_QUERIES"                         # Third iteration - no more queries
        ]
        
        # Mock search results
        mock_retrieve_search_info.side_effect = [
            "Search results for file handling best practices",
            "Search results for exception hierarchy"
        ]
        
        # Mock call_37_sonnet to return updated code
        mock_call_37_sonnet.return_value = "def read_file(filename):\n    try:\n        with open(filename, 'r') as f:\n            return f.read()\n    except FileNotFoundError:\n        return None"
        
        # Test code to edit
        code_to_edit = [
            "def read_file(filename):",
            "    with open(filename, 'r') as f:",
            "        return f.read()"
        ]
        
        # Call the function
        result = complete_edit.apply_edit_with_search_queries(code_to_edit, "Add error handling for file not found")
        if isinstance(result, tuple):
            if len(result) >= 1:
                updated_code = result[0]
            if len(result) >= 2:
                search_results = result[1]
        else:
            updated_code = result
            search_results = ""
        
        # Verify the function performed iterative search
        self.assertEqual(mock_request_external_queries.call_count, 3, 
                         "request_external_queries should be called 3 times for iterative refinement")
        
        # Verify retrieve_search_info was called multiple times
        self.assertEqual(mock_retrieve_search_info.call_count, 2, 
                         "retrieve_search_info should be called twice (once per query batch)")
        
        # Verify the calls to request_external_queries with different previous results
        # First call has no previous results
        self.assertNotIn("previous_results", mock_request_external_queries.call_args_list[0][1],
                        "First call should have no previous results")
        
        # Second call should include first search results
        self.assertIn("Search results for file handling best practices", 
                     str(mock_request_external_queries.call_args_list[1]),
                     "Second call should include first search results")
        
        # Third call should include both first and second search results
        self.assertIn("Search results for exception hierarchy", 
                     str(mock_request_external_queries.call_args_list[2]),
                     "Third call should include second search results")
        
        # Verify the updated code
        if isinstance(updated_code, list):
            # If updated_code is a list of strings, check if any line contains "try:"
            self.assertTrue(any("try:" in line for line in updated_code), 
                           "Updated code should include error handling")
        else:
            # If updated_code is a string, check if it contains "try:"
            self.assertIn("try:", updated_code, "Updated code should include error handling")
        
        if isinstance(updated_code, list):
            self.assertTrue(any("except FileNotFoundError:" in line for line in updated_code),
                           "Updated code should handle FileNotFoundError")
        else:
            self.assertIn("except FileNotFoundError:", updated_code,
                         "Updated code should handle FileNotFoundError")
        
        print("✅ apply_edit_with_search_queries iterative feedback loop is working correctly!")
        print(f"  - Number of external search iterations: {mock_request_external_queries.call_count - 1}")
        print(f"  - Number of search results collected: {mock_retrieve_search_info.call_count}")

    @patch('utils.cbdbg.complete_edit.request_codebase_search_queries')
    @patch('utils.cbdbg.complete_edit.request_external_search_queries')
    @patch('utils.cbdbg.complete_edit.retrieve_search_info')
    @patch('models.call_37_sonnet')  # Patch the actual module where call_37_sonnet is defined
    def test_apply_edit_no_more_queries_immediately(self, mock_call_37_sonnet, 
                                                  mock_retrieve_search_info, mock_request_external_queries, 
                                                  mock_request_codebase_queries):
        """Test that apply_edit_with_search_queries handles NO_MORE_QUERIES immediately"""
        # Setup mocks
        mock_request_codebase_queries.return_value = ["Python error handling patterns"]
        
        # Mock external queries to immediately return NO_MORE_QUERIES
        mock_request_external_queries.return_value = "NO_MORE_QUERIES"
        
        # Mock call_37_sonnet to return updated code
        mock_call_37_sonnet.return_value = "def read_file(filename):\n    try:\n        with open(filename, 'r') as f:\n            return f.read()\n    except FileNotFoundError:\n        return None"
        
        # Test code to edit
        code_to_edit = [
            "def read_file(filename):",
            "    with open(filename, 'r') as f:",
            "        return f.read()"
        ]
        
        # Call the function
        result = complete_edit.apply_edit_with_search_queries(code_to_edit, "Add error handling for file not found")
        if isinstance(result, tuple):
            if len(result) >= 1:
                updated_code = result[0]
            if len(result) >= 2:
                search_results = result[1]
        else:
            updated_code = result
            search_results = ""
        
        # Verify the function only called request_external_queries once
        self.assertEqual(mock_request_external_queries.call_count, 1, 
                         "request_external_queries should be called only once when NO_MORE_QUERIES is returned immediately")
        
        # Verify retrieve_search_info was not called
        self.assertEqual(mock_retrieve_search_info.call_count, 0, 
                         "retrieve_search_info should not be called when NO_MORE_QUERIES is returned immediately")
        
        print("✅ apply_edit_with_search_queries handles NO_MORE_QUERIES immediately correctly!")

if __name__ == "__main__":
    unittest.main() 