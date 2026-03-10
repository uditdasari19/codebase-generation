"""
Test file for verifying the handling of backslashes in snapshot descriptions.

This test specifically checks that the system properly handles backslashes
in user_edit_prompt strings when creating snapshot descriptions, avoiding
the f-string expression error.
"""

import os
import sys
import shutil
import unittest
from unittest.mock import patch

# Add the parent directory to the path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import necessary modules
from cdbdbg import editcb
from utils.cdbgen.filenode import FileNode
from utils.timemachine import create_snapshot

class TestBackslashHandling(unittest.TestCase):
    """Test case for verifying proper handling of backslashes in snapshot descriptions."""
    
    def setUp(self):
        """Set up a simple test environment."""
        # Define a temporary output directory
        self.test_output_dir = os.path.join(os.path.dirname(__file__), 'test_backslash_output')
        
        # Create the directory if it doesn't exist
        os.makedirs(self.test_output_dir, exist_ok=True)
        
        # Create a tiny test file
        with open(os.path.join(self.test_output_dir, 'test.txt'), 'w') as f:
            f.write("This is a test file.")
        
        # Create simple DAG and structure for editcb
        file_node = FileNode(
            filename="test.py",
            filepath="test.py",
            file_description="A test Python file",
            programming_language="Python",
            dependencies=[]
        )
        
        self.dag = {
            "test.py": {
                "info": file_node,
                "dependencies": [],
                "rawc": "print('Hello, world!')"
            }
        }
        
        self.structure = {
            "test.py": {
                "filename": "test.py",
                "filepath": "test.py",
                "description": "A test Python file",
                "programming_language": "Python",
                "rawc": "print('Hello, world!')"
            }
        }
    
    def tearDown(self):
        """Clean up after tests."""
        # Remove the test directory
        if os.path.exists(self.test_output_dir):
            shutil.rmtree(self.test_output_dir)
    
    @patch('utils.timemachine.snapshot.TimeMachine.create_snapshot')
    def test_direct_snapshot_with_backslash(self, mock_create_snapshot):
        """Test creating a snapshot with backslashes in the description."""
        # Set up the mock to return a snapshot ID
        mock_create_snapshot.return_value = "snapshot_12345"
        
        # Create a snapshot with a description containing backslashes
        description_with_backslash = r"Description with a \backslash \and \more \backslashes"
        
        try:
            snapshot_id = create_snapshot(
                source_dir=self.test_output_dir,
                description=description_with_backslash,
                operation_type="test",
                force=True
            )
            
            # Check that the snapshot was created
            self.assertEqual(snapshot_id, "snapshot_12345")
            
            # Verify the description was passed correctly (without causing an f-string error)
            mock_create_snapshot.assert_called_once()
            _, kwargs = mock_create_snapshot.call_args
            self.assertEqual(kwargs['description'], description_with_backslash)
            
        except Exception as e:
            self.fail(f"create_snapshot with backslashes raised an exception: {e}")
    
    @patch('cdbdbg.f_flow')
    @patch('utils.timemachine.create_snapshot')
    def test_editcb_with_backslash_prompt(self, mock_create_snapshot, mock_f_flow):
        """Test that editcb handles backslashes in user_edit_prompt properly."""
        # Set up the mocks
        mock_f_flow.return_value = {"edited_files": ["test.py"]}
        mock_create_snapshot.return_value = "snapshot_12345"
        
        # Debug request with backslashes
        debug_request_with_backslash = r"Fix the regex pattern from /\d+/ to /\d*/ in the code"
        
        try:
            # Run editcb with the backslash-containing prompt
            result = editcb(self.dag, self.structure, debug_request_with_backslash, output_dir=self.test_output_dir)
            
            # Check that editcb completed successfully
            self.assertIsInstance(result, dict)
            
            # Verify create_snapshot was called
            mock_create_snapshot.assert_called_once()
            
            # Check that the description in the create_snapshot call doesn't contain raw backslashes
            args, kwargs = mock_create_snapshot.call_args
            self.assertIn('description', kwargs)
            # The backslashes should have been replaced with forward slashes
            self.assertNotIn(r'\d', kwargs['description'])
            self.assertIn('/d', kwargs['description'])
            
            print("Backslash handling test passed!")
            
        except Exception as e:
            self.fail(f"editcb with backslash prompt raised an exception: {e}")

if __name__ == "__main__":
    unittest.main()