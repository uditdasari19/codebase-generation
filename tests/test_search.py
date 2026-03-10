import unittest
from unittest.mock import patch, MagicMock
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Mock exa_py module before importing search
exa_mock = MagicMock()
sys.modules['exa_py'] = exa_mock

from search import search_answer, _answers_are_similar

class TestSearch(unittest.TestCase):
    """Test suite for search functionality"""

    def setUp(self):
        """Set up test fixtures"""
        # Reset the exa mock for each test
        exa_mock.Exa.reset_mock()

    @patch('search.exa.answer')
    def test_simple_query(self, mock_exa):
        """Test basic string query"""
        mock_exa.return_value.answer = "Initial answer about Python"
        
        # Specify max_iterations=1 for single call
        result = search_answer("What is Python?", max_iterations=1)
        self.assertIn("Python", result)
        self.assertEqual(mock_exa.call_count, 1)

    @patch('search.exa.answer')
    def test_iterative_refinement(self, mock_exa):
        """Test iterative refinement of answers"""
        # Mock different responses for each iteration
        mock_exa.return_value.answer = "First answer"
        
        with patch('search._process_single_prompt') as mock_process:
            mock_process.side_effect = [
                "Initial answer about Python",
                "More detailed answer about Python internals",
                "Comprehensive answer about Python with examples"
            ]
            
            result = search_answer(
                "What is Python?", 
                max_iterations=3,
                source_context="test_search.py:test_iterative_refinement"
            )
            
            # Should have called process 3 times
            self.assertEqual(mock_process.call_count, 3)
            self.assertIn("Comprehensive", result)

    @patch('search.exa.answer')
    def test_convergence_breaking(self, mock_exa):
        """Test that iteration stops when answers converge"""
        with patch('search._process_single_prompt') as mock_process:
            # Set up mock responses
            mock_process.side_effect = [
                "Initial answer about Python",
                "More detailed answer"
            ]
            
            result = search_answer(
                "What is Python?", 
                max_iterations=3,
                source_context="test_search.py:test_convergence_breaking"
            )
            
            # Should have stopped after 2 iterations
            self.assertEqual(mock_process.call_count, 2)
            self.assertIn("More detailed answer", result)

    def test_answer_similarity(self):
        """Test the answer similarity checker"""
        answer1 = "Python is a programming language"
        answer2 = "Python is a programming language!"  # Very similar
        answer3 = "Java is a different language"  # Different
        
        self.assertTrue(_answers_are_similar(answer1, answer2))
        self.assertFalse(_answers_are_similar(answer1, answer3))

    @patch('search.exa.answer')
    def test_structured_input(self, mock_exa):
        """Test with structured dictionary input"""
        mock_exa.return_value.answer = "Answer about code implementation"
        
        structured_input = {
            'filepath': 'test.py',
            'rawc': 'def test(): pass',
            'structure': {},
            'query': 'How to improve this code?'
        }
        
        result = search_answer(structured_input)
        self.assertIn("implementation", result)

    @patch('search.exa.answer')
    def test_batch_processing(self, mock_exa):
        """Test processing multiple queries"""
        mock_exa.return_value.answer = "Batch answer"
        
        queries = ["Query 1", "Query 2", "Query 3"]
        result = search_answer(queries)
        
        # Should contain all queries and their answers
        for query in queries:
            self.assertIn(query, result)

    @patch('search.exa.answer')
    def test_error_handling(self, mock_exa):
        """Test handling of API errors"""
        mock_exa.side_effect = ValueError("UNABLE_TO_GENERATE_RESPONSE")
        
        result = search_answer("Bad query")
        self.assertIn("We do not have an answer", result)

    @patch('search.exa.answer')
    def test_quick_edit_context(self, mock_exa):
        """Test refinement in quick_edit.py context"""
        with patch('quick_edit.generate_search_query') as mock_generate:
            mock_generate.return_value = "Refined quick edit query"
            mock_exa.return_value.answer = "Quick edit answer"
            
            result = search_answer(
                "Edit this code",
                source_context="quick_edit.py"
            )
            self.assertTrue(mock_generate.called)
            self.assertIn("Quick edit answer", result)

    @patch('search.exa.answer')
    def test_complete_edit_context(self, mock_exa):
        """Test refinement in complete_edit.py context"""
        with patch('utils.cbdbg.complete_edit.get_edit_noedit_response') as mock_edit:
            mock_edit.return_value = "Refined edit query"
            mock_exa.return_value.answer = "Complete edit answer"
            
            result = search_answer({
                'filepath': 'test.py',
                'rawc': 'def test(): pass',
                'structure': {},
                'query': 'Improve this'
            }, source_context="complete_edit.py")
            self.assertTrue(mock_edit.called)
            self.assertIn("Complete edit answer", result)

    @patch('search.exa.answer')
    def test_cb_agent_context(self, mock_exa):
        """Test refinement in cb_agent.py context"""
        mock_exa.return_value.answer = "Agent answer"
        
        # Test @ss tool
        result1 = search_answer(
            "Find code",
            source_context="cb_agent.py:search_codebase"
        )
        self.assertIn("Agent answer", result1)
        
        # Test @qa tool
        result2 = search_answer(
            "Explain code",
            source_context="cb_agent.py:search_and_answer"
        )
        self.assertIn("Agent answer", result2)

    @patch('search.exa.answer')
    def test_write_code_query_generation(self, mock_exa):
        """Test query generation in write_code.py context"""
        with patch('utils.cdbgen.write_code.implement_single_file') as mock_implement:
            mock_implement.return_value = {'search_queries': 'Generated implementation query'}
            mock_exa.return_value.answer = "Implementation answer"
            
            # Test with structured input
            result = search_answer({
                'file_node': {'some': 'data'},
                'dag': {'some': 'structure'},
                'query': 'Implement this feature'
            }, source_context="write_code.py:test_write_code_query_generation")
            
            # Verify correct query generator was used
            mock_implement.assert_called_once()
            self.assertIn("Implementation answer", result)

    @patch('search.exa.answer')
    def test_complete_edit_query_generation(self, mock_exa):
        """Test query generation in complete_edit.py context"""
        with patch('utils.cbdbg.complete_edit.get_edit_noedit_response') as mock_edit:
            with patch('search._process_single_prompt') as mock_process:
                mock_process.side_effect = [
                    "Initial answer",
                    "Refined answer 1",
                    "Refined answer 2"
                ]
                
                result = search_answer({
                    'filepath': 'test.py',
                    'rawc': 'def test(): pass',
                    'structure': {},
                    'query': 'Fix this code'
                }, source_context="complete_edit.py:test_complete_edit_query_generation", max_iterations=3)
                
                self.assertEqual(mock_process.call_count, 3)
                self.assertEqual(mock_edit.call_count, 2)
                self.assertIn("Refined answer 2", result)

    @patch('search.exa.answer')
    def test_quick_edit_query_generation(self, mock_exa):
        """Test query generation in quick_edit.py context"""
        with patch('quick_edit.generate_search_query') as mock_generate:
            mock_generate.return_value = "Generated quick edit query"
            with patch('search._process_single_prompt') as mock_process:
                mock_process.side_effect = [
                    "Initial answer",
                    "Refined answer 1",
                    "Refined answer 2"
                ]
                
                result = search_answer(
                    "Quick edit this",
                    source_context="quick_edit.py:test_quick_edit_query_generation",
                    max_iterations=3
                )
                
                # Should have 3 calls total
                self.assertEqual(mock_process.call_count, 3)
                self.assertEqual(mock_generate.call_count, 2)  # 2 refinements
                self.assertIn("Refined answer 2", result)

    @patch('search.exa.answer')
    def test_cb_agent_query_generation(self, mock_exa):
        """Test query generation in cb_agent.py context"""
        # Mock the process_single_prompt to capture the actual query
        with patch('search._process_single_prompt') as mock_process:
            mock_process.side_effect = ["Initial answer", "Refined answer"]
            
            result = search_answer(
                "Find code",
                source_context="cb_agent.py:search_codebase",
                max_iterations=2  # Explicitly set to 2
            )
            
            # Check that the refined query was correct
            calls = mock_process.call_args_list
            self.assertEqual(len(calls), 2)  # Initial + refined
            refined_query = calls[1][0][0]  # Second call's first argument
            self.assertIn("Find code examples and patterns for:", refined_query)

    @patch('search.exa.answer')
    def test_query_generator_fallback(self, mock_exa):
        """Test fallback when query generator import fails"""
        with patch('search._process_single_prompt') as mock_process:
            mock_process.side_effect = ["Initial answer", "Fallback refined answer"]
            
            result = search_answer(
                "Test query",
                source_context="unknown_file.py",
                max_iterations=2
            )
            
            # Check that fallback query was used
            calls = mock_process.call_args_list
            self.assertEqual(len(calls), 2)  # Initial + refined
            refined_query = calls[1][0][0]  # Second call's first argument
            self.assertIn("Expand on:", refined_query)
            self.assertIn("Fallback refined answer", result)

if __name__ == '__main__':
    unittest.main() 