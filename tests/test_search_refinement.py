import unittest
from unittest.mock import patch, MagicMock
import sys
import os

# Add the project root to path to import modules
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from search import search_answer_with_refinement, _process_single_prompt

class TestSearchRefinement(unittest.TestCase):
    """Test suite for the search refinement feature"""

    @patch('search._process_single_prompt')
    def test_quick_edit_refinement(self, mock_process):
        """Test refinement with quick_edit.py context"""
        # Mock the process_single_prompt to return different answers
        mock_process.side_effect = [
            "Initial answer about Python",
            "More detailed answer about Python"
        ]
        
        # Mock the generate_search_query function
        with patch('quick_edit.generate_search_query') as mock_generate:
            mock_generate.return_value = "Refined query about Python"
            
            # Call the function with quick_edit.py context
            result = search_answer_with_refinement(
                "What is Python?",
                max_iterations=2,
                source_context="quick_edit.py"
            )
            
            # Verify the result is the refined answer
            self.assertEqual(result, "More detailed answer about Python")
            
            # Verify generate_search_query was called with the right parameters
            mock_generate.assert_called_once()
            args = mock_generate.call_args[0]
            self.assertEqual(args[0], "What is Python?")
            self.assertIn("Previous answer: Initial answer about Python", args[1])

    @patch('search._process_single_prompt')
    def test_complete_edit_refinement(self, mock_process):
        """Test refinement with complete_edit.py context"""
        # Mock the process_single_prompt to return different answers
        mock_process.side_effect = [
            "Initial answer about editing",
            "More detailed answer about editing"
        ]
        
        # Mock the get_edit_noedit_response function
        with patch('utils.cbdbg.complete_edit.get_edit_noedit_response') as mock_generate:
            mock_generate.return_value = "Refined query about editing"
            
            # Call the function with complete_edit.py context
            result = search_answer_with_refinement(
                {
                    'filepath': 'test.py',
                    'rawc': 'def test(): pass',
                    'structure': {},
                    'query': 'How to edit this function?'
                },
                max_iterations=2,
                source_context="utils/cbdbg/complete_edit.py"
            )
            
            # Verify the result is the refined answer
            self.assertEqual(result, "More detailed answer about editing")
            
            # Verify get_edit_noedit_response was called with the right parameters
            mock_generate.assert_called_once()

    @patch('search._process_single_prompt')
    def test_early_stopping(self, mock_process):
        """Test early stopping when query generator returns 'N'"""
        # Mock the process_single_prompt to return different answers
        mock_process.side_effect = [
            "Initial answer about Python",
            "This should not be called"
        ]
        
        # Mock the generate_search_query function to return 'N'
        with patch('quick_edit.generate_search_query') as mock_generate:
            mock_generate.return_value = "N"
            
            # Call the function with quick_edit.py context
            result = search_answer_with_refinement(
                "What is Python?",
                max_iterations=2,
                source_context="quick_edit.py"
            )
            
            # Verify the result is the initial answer
            self.assertEqual(result, "Initial answer about Python")
            
            # Verify process_single_prompt was called only once
            self.assertEqual(mock_process.call_count, 1)

if __name__ == '__main__':
    unittest.main() 