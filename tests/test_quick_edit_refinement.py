#!/usr/bin/env python3
"""
Test script for testing the quick_edit.py refinement functionality.
"""
import os
import sys
import logging
from dotenv import load_dotenv

# Add the project root to the Python path
# Get the absolute path of the current file's directory
current_dir = os.path.dirname(os.path.abspath(__file__))
# Get the parent directory (project root)
parent_dir = os.path.dirname(current_dir)
# Add the parent directory to the Python path
sys.path.insert(0, parent_dir)

# Now import from the project root
from search import search_answer_with_refinement

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# Load environment variables
load_dotenv()

def test_quick_edit_refinement():
    """Test the iterative refinement with quick_edit.py context."""
    print("\n=== Testing Quick Edit Refinement ===\n")
    
    # Test query that would benefit from refinement
    query = "Implement a function to calculate the Fibonacci sequence using dynamic programming"
    
    # Call search_answer_with_refinement with quick_edit.py context
    result = search_answer_with_refinement(
        query,
        max_iterations=3,
        source_context="quick_edit.py"
    )
    
    print(f"\n=== Quick Edit Refinement Result ===\n{result[:500]}...\n")
    return result

if __name__ == "__main__":
    test_quick_edit_refinement() 