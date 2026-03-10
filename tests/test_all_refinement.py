#!/usr/bin/env python3
"""
Run all refinement tests in sequence.
"""
import time
import sys
import os

# Add the project root to the Python path
# Get the absolute path of the current file's directory
current_dir = os.path.dirname(os.path.abspath(__file__))
# Get the parent directory (project root)
parent_dir = os.path.dirname(current_dir)
# Add the parent directory to the Python path
sys.path.insert(0, parent_dir)

# Import test functions from the same directory
from test_quick_edit_refinement import test_quick_edit_refinement
from test_complete_edit_refinement import test_complete_edit_refinement
from test_early_stopping import test_early_stopping
from test_write_code_refinement import test_write_code_refinement

def run_all_tests():
    """Run all refinement tests in sequence."""
    print("\n=== Running All Refinement Tests ===\n")
    
    # Run quick edit refinement test
    test_quick_edit_refinement()
    time.sleep(2)  # Add delay to avoid rate limiting
    
    # Run complete edit refinement test
    test_complete_edit_refinement()
    time.sleep(2)  # Add delay to avoid rate limiting
    
    # Run early stopping test
    test_early_stopping()
    time.sleep(2)  # Add delay to avoid rate limiting
    
    # Run write code refinement test
    test_write_code_refinement()
    
    print("\n=== All Tests Completed ===\n")

if __name__ == "__main__":
    run_all_tests() 