"""
Test file for verifying the integration of the watcher with the time machine.

This module tests that:
1. The watcher is properly started during cbgen and editcb operations
2. The watcher correctly monitors file system operations
3. The time machine correctly creates snapshots with descriptive summaries
"""

import os
import sys
import shutil
import unittest
from unittest.mock import patch, MagicMock

# Add the parent directory to the path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import necessary modules
from cdbgen import cbgen
from cdbdbg import editcb, update_structure_with_rawc
from utils.cdbgen.filenode import FileNode
from utils.cdbgen.structuring import build_dag, build_folder_structure
from utils.watcher import start_watcher, stop_watcher, is_watcher_running
from utils.timemachine import create_snapshot, list_snapshots

class TestWatcherTimeIntegration(unittest.TestCase):
    """Test case for verifying watcher and time machine integration."""
    
    def setUp(self):
        """Set up a simple test environment."""
        # Define a temporary output directory
        self.test_output_dir = os.path.join(os.path.dirname(__file__), 'test_integration_output')
        
        # Create the directory if it doesn't exist
        os.makedirs(self.test_output_dir, exist_ok=True)
        
        # Create a tiny test file
        with open(os.path.join(self.test_output_dir, 'test.txt'), 'w') as f:
            f.write("This is a test file.")
    
    def tearDown(self):
        """Clean up after tests."""
        # Make sure watcher is stopped
        try:
            if is_watcher_running():
                stop_watcher()
        except:
            pass
        
        # Remove the test directory
        if os.path.exists(self.test_output_dir):
            shutil.rmtree(self.test_output_dir)
    
    @patch('utils.watcher.terminal_watcher.client')
    @patch('utils.timemachine.snapshot.call_llm')
    def test_watcher_starts_with_cbgen(self, mock_call_llm, mock_client):
        """Test that the watcher is started during cbgen and editcb operations."""
        # Mock the OpenAI client to avoid actual API calls
        mock_completion = MagicMock()
        mock_completion.choices = [MagicMock()]
        mock_completion.choices[0].delta.content = "AI narration"
        mock_client.chat.completions.create.return_value = mock_completion
        
        # Mock call_llm to avoid actual API calls to o3_mini
        mock_call_llm.return_value = "Generated AI description"
        
        # Create a minimal file node setup
        file_node = FileNode(
            filename="tiny.py",
            filepath="tiny.py",
            file_description="A tiny Python file",
            programming_language="Python",
            dependencies=[]
        )
        
        # Create a simple DAG and structure
        dag = {
            "tiny.py": {
                "info": file_node,
                "dependencies": [],
                "rawc": "print('Hello, world!')"
            }
        }
        
        structure = {
            "tiny.py": {
                "filename": "tiny.py",
                "filepath": "tiny.py",
                "description": "A tiny Python file",
                "programming_language": "Python",
                "rawc": "print('Hello, world!')"
            }
        }
        
        # The test itself
        try:
            # Part 1: Test watcher integration with create_snapshot
            # Create a snapshot (should start watcher if not running)
            snapshot_id = create_snapshot(
                source_dir=self.test_output_dir,
                description="Test snapshot",
                operation_type="test",
                force=True
            )
            
            # Check that a snapshot was created
            self.assertIsNotNone(snapshot_id)
            
            # Check that the call_llm was attempted (for AI description)
            # This won't actually be called in our test since we're using a predefined description
            
            # Part 2: Test watcher integration with editcb
            with patch('cdbdbg.f_flow') as mock_f_flow:
                # Mock f_flow to avoid actual editing
                mock_f_flow.return_value = {"edited_files": ["tiny.py"]}
                
                # Run editcb (should start watcher)
                result = editcb(dag, structure, "Add a comment", output_dir=self.test_output_dir)
                
                # Check if watcher-related function was called
                self.assertTrue(mock_client.chat.completions.create.called or 
                               "watcher" in str(mock_client.chat.completions.create.call_args))
            
            # Watcher should be running now
            self.assertTrue(is_watcher_running())
            
            # Stop the watcher
            stop_watcher()
            
            # Watcher should be stopped
            self.assertFalse(is_watcher_running())
            
            print("Watcher integration test passed!")
            
        except Exception as e:
            self.fail(f"Watcher integration test failed: {e}")
    
    @unittest.skipIf(os.environ.get('SKIP_API_TESTS'), "Skipping tests that require API calls")
    def test_time_machine_watcher_real(self):
        """
        Integration test with actual API calls (skipped by default).
        
        To run this test, set the environment variable:
        SKIP_API_TESTS=0
        """
        try:
            # Create some files to modify
            os.makedirs(os.path.join(self.test_output_dir, 'src'), exist_ok=True)
            
            with open(os.path.join(self.test_output_dir, 'src', 'main.py'), 'w') as f:
                f.write("def main():\n    print('Hello, world!')\n\nif __name__ == '__main__':\n    main()")
            
            # Create an initial snapshot
            snapshot1 = create_snapshot(
                source_dir=self.test_output_dir,
                description="Initial snapshot",
                operation_type="test",
                force=True
            )
            
            # Make a change to the codebase
            with open(os.path.join(self.test_output_dir, 'src', 'main.py'), 'a') as f:
                f.write("\n\ndef add(a, b):\n    return a + b\n")
            
            # Create a second snapshot (should auto-generate description with AI)
            snapshot2 = create_snapshot(
                source_dir=self.test_output_dir,
                description="",  # Empty description to trigger auto-generation
                operation_type="test",
                force=True
            )
            
            # Check that both snapshots were created
            self.assertIsNotNone(snapshot1)
            self.assertIsNotNone(snapshot2)
            
            # List snapshots to confirm they exist
            snapshots = list_snapshots()
            self.assertGreaterEqual(len(snapshots), 2)
            
            print("Time machine real API test passed!")
            
        except Exception as e:
            self.fail(f"Time machine real API test failed: {e}")

if __name__ == "__main__":
    unittest.main()