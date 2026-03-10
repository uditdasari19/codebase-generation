#!/usr/bin/env python3
"""
Simple direct file editing test
"""

import os
import sys

# Path to test codebase
TEST_CODEBASE_PATH = os.path.join(os.path.dirname(__file__), 'test_codebase')
MAIN_PY_PATH = os.path.join(TEST_CODEBASE_PATH, 'main.py')

def main():
    """Simple test that directly modifies the main.py file"""
    print("\n========== SIMPLE DIRECT EDIT TEST ==========\n")
    
    # 1. Read the current content
    print(f"Reading file: {MAIN_PY_PATH}")
    with open(MAIN_PY_PATH, 'r') as f:
        content = f.read()
    
    print("Original content:")
    print(content)
    
    # 2. Modify the content
    print("\nModifying content...")
    new_content = content.replace(
        "print('Hello, Modified World!')", 
        "print('Hello, World!')"
    )
    
    # 3. Write the modified content
    print("Writing modified content...")
    with open(MAIN_PY_PATH, 'w') as f:
        f.write(new_content)
    
    # 4. Read it back to verify
    print("\nVerifying changes...")
    with open(MAIN_PY_PATH, 'r') as f:
        updated_content = f.read()
    
    print("Updated content:")
    print(updated_content)
    
    # 5. Check if the change was applied
    if "Hello, World!" in updated_content:
        print("\nSUCCESS: The edit was applied correctly!")
    else:
        print("\nFAILURE: The edit was not applied correctly.")
    
    # 6. Restore the original content
    print("\nRestoring original content...")
    with open(MAIN_PY_PATH, 'w') as f:
        f.write(content)
    
    print("Test completed.")

if __name__ == "__main__":
    main()