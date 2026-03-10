#!/usr/bin/env python3
"""
Test script for testing the write_code.py refinement functionality.
"""
import os
import logging
import sys
from dotenv import load_dotenv

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from search import search_answer_with_refinement

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# Load environment variables
load_dotenv()

def test_write_code_refinement():
    """Test write_code.py refinement functionality using a simplified approach."""
    print("\n=== Testing Write Code Refinement ===\n")
    
    # Use a simple string query instead of a complex structure
    query = "Implement a simple calculator with add, subtract, multiply, and divide functions"
    
    # Call search_answer_with_refinement with a modified source context
    result = search_answer_with_refinement(
        query,
        max_iterations=3,
        source_context="utils/cdbgen/write_code.py:simplified"
    )
    
    print(f"\n=== Write Code Refinement Result ===\n{result[:500]}...\n")
    return result

if __name__ == "__main__":
    test_write_code_refinement() 