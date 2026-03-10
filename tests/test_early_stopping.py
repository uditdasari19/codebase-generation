#!/usr/bin/env python3
"""
Test script for testing the early stopping functionality.
"""
import os
import logging
import sys
from dotenv import load_dotenv

# Add the project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from search import search_answer_with_refinement
import quick_edit

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

# Load environment variables
load_dotenv()

def test_early_stopping():
    """Test early stopping in iterative refinement."""
    print("\n=== Testing Early Stopping ===\n")
    
    # Save the original function
    original_generate_search_query = quick_edit.generate_search_query
    
    # Replace with mock function
    quick_edit.generate_search_query = lambda query, context=None: "N"
    
    try:
        # Test query
        query = "What is Python?"
        
        # Call search_answer_with_refinement with quick_edit.py context
        result = search_answer_with_refinement(
            query,
            max_iterations=3,
            source_context="quick_edit.py"
        )
        
        print(f"\n=== Early Stopping Result ===\n{result[:500]}...\n")
        return result
    finally:
        # Restore the original function
        quick_edit.generate_search_query = original_generate_search_query

if __name__ == "__main__":
    test_early_stopping() 