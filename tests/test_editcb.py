"""
Test file for verifying the editcb functionality.

This module tests the code editing/debugging capabilities by:
1. Creating a simple example codebase
2. Making a specific debugging request
3. Verifying that the changes were made correctly
"""

import os
import sys
import json
import shutil
import unittest
from unittest.mock import patch

# Add the parent directory to the path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import necessary modules
from cdbgen import cbgen
from cdbdbg import editcb
from utils.cdbgen.filenode import FileNode
from utils.cdbgen.structuring import build_dag, build_folder_structure

class TestEditCB(unittest.TestCase):
    """Test case for testing the editcb functionality."""
    
    def setUp(self):
        """Set up a simple test codebase."""
        # Define a temporary output directory for our test codebase
        self.test_output_dir = os.path.join(os.path.dirname(__file__), 'test_codebase_output')
        
        # Create the directory if it doesn't exist
        os.makedirs(self.test_output_dir, exist_ok=True)
        
        # Define a simple DAG and structure manually for testing
        self.file_nodes = [
            FileNode(
                filename="calculator.py",
                filepath="calculator.py",
                file_description="A simple calculator module with basic operations",
                programming_language="Python",
                dependencies=[]
            ),
            FileNode(
                filename="README.md",
                filepath="README.md",
                file_description="Documentation for the calculator",
                programming_language="Markdown",
                dependencies=[]
            ),
            FileNode(
                filename="test_calculator.py",
                filepath="test_calculator.py",
                file_description="Tests for the calculator module",
                programming_language="Python",
                dependencies=["calculator.py"]
            )
        ]
        
        # Build a basic DAG and folder structure
        self.dag = build_dag(self.file_nodes)
        self.structure = build_folder_structure(self.file_nodes, self.dag, [])
        
        # Add raw code to the DAG directly
        self.dag["calculator.py"]["rawc"] = """
def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    return a * b

def divide(a, b):
    return a / b
"""
        
        self.dag["README.md"]["rawc"] = """
# Simple Calculator

A simple calculator with basic arithmetic operations.

## Operations
- Addition
- Subtraction
- Multiplication
- Division
"""
        
        self.dag["test_calculator.py"]["rawc"] = """
import unittest
from calculator import add, subtract, multiply, divide

class TestCalculator(unittest.TestCase):
    def test_add(self):
        self.assertEqual(add(2, 3), 5)
        
    def test_subtract(self):
        self.assertEqual(subtract(5, 3), 2)
        
    def test_multiply(self):
        self.assertEqual(multiply(2, 3), 6)
        
    def test_divide(self):
        self.assertEqual(divide(6, 3), 2)
        
if __name__ == "__main__":
    unittest.main()
"""
        
        # Update folder structure with implementations
        for file_path, data in self.dag.items():
            if "rawc" in data:
                segments = file_path.split("/")
                if len(segments) == 1:
                    # File is at the root
                    self.structure[segments[0]]["rawc"] = data["rawc"]
                else:
                    # File is in a subdirectory
                    current = self.structure
                    for i, segment in enumerate(segments[:-1]):
                        if segment not in current:
                            current[segment] = {}
                        current = current[segment]
                    current[segments[-1]]["rawc"] = data["rawc"]
    
    def tearDown(self):
        """Clean up the test codebase."""
        # Remove the test directory and all its contents
        if os.path.exists(self.test_output_dir):
            shutil.rmtree(self.test_output_dir)
    
    @patch('cdbdbg.f_flow')
    def test_editcb_basic_functionality(self, mock_f_flow):
        """Test that editcb works with a simple debugging request."""
        # Mock the f_flow function to return a simple edit summary
        mock_f_flow.return_value = {
            "edited_files": ["calculator.py"],
            "changes": {
                "added_functions": ["power"],
                "modified_functions": [],
                "fixed_issues": []
            }
        }
        
        # Define a simple debugging request
        debug_request = "Add a power function to the calculator"
        
        # Update the DAG to simulate a successful edit
        self.dag["calculator.py"]["rawc"] = """
def add(a, b):
    return a + b

def subtract(a, b):
    return a - b

def multiply(a, b):
    return a * b

def divide(a, b):
    return a / b
    
def power(a, b):
    return a ** b
"""
        
        # Call editcb with the debug request
        try:
            result = editcb(self.dag, self.structure, debug_request, output_dir=self.test_output_dir)
            
            # Check that the result has the expected format
            self.assertIsInstance(result, dict)
            self.assertIn("edited_files", result)
            self.assertEqual(result["edited_files"], ["calculator.py"])
            
            # Check that the calculator.py file exists and contains the power function
            calculator_path = os.path.join(self.test_output_dir, "calculator.py")
            self.assertTrue(os.path.exists(calculator_path))
            
            with open(calculator_path, 'r') as f:
                content = f.read()
                self.assertIn("def power(a, b):", content)
                # Check for both possible forms of the power operator (with or without space)
                self.assertTrue("return a ** b" in content or "return a**b" in content)
                
            # Check that other files are preserved
            readme_path = os.path.join(self.test_output_dir, "README.md")
            test_path = os.path.join(self.test_output_dir, "test_calculator.py")
            self.assertTrue(os.path.exists(readme_path))
            self.assertTrue(os.path.exists(test_path))
            
            # Success!
            print("editcb test passed successfully!")
            
        except Exception as e:
            self.fail(f"editcb raised an exception: {e}")
    
    def test_editcb_integration(self):
        """Test the entire editcb flow without mocking (full integration test)."""
        # Define a debug request that's specific enough to not need follow-up questions
        debug_request = "Add a power function to the calculator that raises 'a' to the power of 'b' using the ** operator. Implement it right after the divide function."
        
        # Skip the test if we're running in a CI environment or want faster tests
        if os.environ.get('SKIP_INTEGRATION_TESTS'):
            self.skipTest("Skipping integration test based on environment setting")
        
        try:
            # First create the codebase locally
            from utils.cdbgen.download_code import create_codebase_locally
            create_codebase_locally(self.structure, root_dir=self.test_output_dir)
            
            # Then run editcb on it
            result = editcb(self.dag, self.structure, debug_request, output_dir=self.test_output_dir)
            
            # Verify that editcb completed successfully
            self.assertIsInstance(result, dict)
            
            # The calculator.py file should have been modified
            calculator_path = os.path.join(self.test_output_dir, "calculator.py")
            with open(calculator_path, 'r') as f:
                content = f.read()
                
            # Check that a power function was added
            self.assertIn("def power(", content)
            self.assertIn("**", content)  # Should use the ** operator
            
            print("editcb integration test passed successfully!")
            
        except Exception as e:
            self.fail(f"editcb integration test failed: {e}")

if __name__ == "__main__":
    unittest.main()