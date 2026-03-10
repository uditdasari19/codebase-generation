#!/usr/bin/env python3
"""
Simple script to test the iterative feedback loop in write_code.py
"""

import os
import sys
import json
from unittest.mock import patch, MagicMock

# Add the parent directory to the path so we can import the modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Create mock implementations of the required functions
def mock_call_llm(developer_prompt=None, user_prompt=None, reasoning_effort=None):
    """Mock implementation of call_llm"""
    print(f"[MOCK] call_llm called with prompt: {user_prompt[:50]}...")
    
    # Check if this is a search query generation call
    if "File Description:" in user_prompt and "Implementation requirements:" in user_prompt:
        # First call returns a search query
        if not hasattr(mock_call_llm, "call_count"):
            mock_call_llm.call_count = 1
            return "Python file handling best practices"
        # Second call returns another search query
        elif mock_call_llm.call_count == 1:
            mock_call_llm.call_count += 1
            return "Python error handling in file operations"
        # Third call returns NO_MORE_QUERIES
        else:
            mock_call_llm.call_count += 1
            return "NO_MORE_QUERIES"
    
    # For other calls (like analyze_implemented_file)
    return "N"

def mock_call_37_sonnet(system_prompt=None, user_prompt=None):
    """Mock implementation of call_37_sonnet"""
    print(f"[MOCK] call_37_sonnet called with prompt: {user_prompt[:50]}...")
    
    # Return a simple file implementation
    return """#!/usr/bin/env python3
\"\"\"
Utility module for file operations with proper error handling.
\"\"\"

import os
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def read_file(filename):
    \"\"\"
    Read the contents of a file with proper error handling.
    
    Args:
        filename (str): Path to the file to read
        
    Returns:
        str: Contents of the file, or None if an error occurred
    \"\"\"
    try:
        with open(filename, 'r', encoding='utf-8') as file:
            return file.read()
    except FileNotFoundError:
        logging.error(f"File not found: {filename}")
        return None
    except PermissionError:
        logging.error(f"Permission denied when reading file: {filename}")
        return None
    except Exception as e:
        logging.error(f"Error reading file {filename}: {str(e)}")
        return None

def write_file(filename, content, mode='w'):
    \"\"\"
    Write content to a file with proper error handling.
    
    Args:
        filename (str): Path to the file to write
        content (str): Content to write to the file
        mode (str): File opening mode ('w' for write, 'a' for append)
        
    Returns:
        bool: True if successful, False otherwise
    \"\"\"
    try:
        os.makedirs(os.path.dirname(filename), exist_ok=True)
        with open(filename, mode, encoding='utf-8') as file:
            file.write(content)
        return True
    except PermissionError:
        logging.error(f"Permission denied when writing to file: {filename}")
        return False
    except Exception as e:
        logging.error(f"Error writing to file {filename}: {str(e)}")
        return False
"""

def mock_search_answer(prompt):
    """Mock implementation of search_answer"""
    print(f"[MOCK] search_answer called with prompt: {prompt}")
    return f"Search results for: {prompt}\n\nHere are some best practices for file handling in Python..."

# Create and register the mock module
import types
mock_module = types.ModuleType('utils.cbac.models')
mock_module.call_llm = mock_call_llm
mock_module.call_37_sonnet = mock_call_37_sonnet
sys.modules['utils.cbac.models'] = mock_module

# Mock the search_answer function
import search
search.search_answer = mock_search_answer

# Now import the function we want to test
from utils.cdbgen.write_code import implement_single_file

# Create a simple file node
class FileNode:
    def __init__(self, filepath, file_description, programming_language):
        self.filepath = filepath
        self.file_description = file_description
        self.programming_language = programming_language
        self.dependencies = []

# Create a test file node
test_file = FileNode(
    filepath="utils/test_file.py",
    file_description="A utility file that handles reading and writing to files with proper error handling",
    programming_language="Python"
)

# Create a simple DAG
dag = {test_file.filepath: {"info": test_file}}

# Run the implementation
print("\nStarting file implementation with iterative search...")
implement_single_file(test_file, dag)

# Check the results
if "rawc" in dag[test_file.filepath]:
    print("\n=== Generated Code ===")
    print(dag[test_file.filepath]["rawc"][:500] + "..." if len(dag[test_file.filepath]["rawc"]) > 500 else dag[test_file.filepath]["rawc"])
    print("\nImplementation successful!")
else:
    print("Implementation failed - no code was generated") 