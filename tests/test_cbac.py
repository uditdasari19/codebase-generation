#!/usr/bin/env python3
"""
Test script for the Code Base Auto Complete (CBAC) tool
"""

import sys
import os
import time
from utils.cbac import complete_code

def test_basic_python():
    """Test basic Python code completion"""
    code_context = """
def calculate_fibonacci(n):
    if n <= 1:
        return n
    """
    
    print("Starting basic Python test...")
    start_time = time.time()
    completion, confidence = complete_code(code_context)
    end_time = time.time()
    
    print(f"== Python Function Test ==")
    print(f"Context: {code_context.strip()}")
    print(f"Completion time: {end_time - start_time:.2f} seconds")
    print(f"Completion: {completion}")
    print(f"Confidence: {confidence:.2f}")
    print()

def test_if_statement():
    """Test completion of if statement"""
    code_context = """
def validate_user(username, password):
    if len(username) < 3 or len(password) < 8:
    """
    
    completion, confidence = complete_code(code_context)
    
    print(f"== If Statement Test ==")
    print(f"Context: {code_context.strip()}")
    print(f"Completion: {completion}")
    print(f"Confidence: {confidence:.2f}")
    print()

def test_class_method():
    """Test completion of class method"""
    code_context = """
class User:
    def __init__(self, username, email):
        self.username = username
        self.email = email
        
    def get_profile(self):
    """
    
    completion, confidence = complete_code(code_context)
    
    print(f"== Class Method Test ==")
    print(f"Context: {code_context.strip()}")
    print(f"Completion: {completion}")
    print(f"Confidence: {confidence:.2f}")
    print()

def test_javascript():
    """Test JavaScript code completion"""
    code_context = """
function fetchUserData(userId) {
  return fetch(`/api/users/${userId}`)
    .then(response => {
    """
    
    completion, confidence = complete_code(code_context)
    
    print(f"== JavaScript Test ==")
    print(f"Context: {code_context.strip()}")
    print(f"Completion: {completion}")
    print(f"Confidence: {confidence:.2f}")
    print()

def test_very_simple():
    """Test an extremely simple completion to troubleshoot API issues"""
    code_context = "print('Hello"
    
    print("Starting very simple test...")
    print(f"OpenAI API Key present: {'OPENAI_API_KEY' in os.environ}")
    print(f"OpenAI API Key length: {len(os.environ.get('OPENAI_API_KEY', ''))}")
    
    try:
        start_time = time.time()
        completion, confidence = complete_code(code_context)
        end_time = time.time()
        
        print(f"== Very Simple Test ==")
        print(f"Context: {code_context}")
        print(f"Completion time: {end_time - start_time:.2f} seconds")
        print(f"Completion: {completion}")
        print(f"Confidence: {confidence:.2f}")
    except Exception as e:
        print(f"Error during simple test: {str(e)}")
        import traceback
        traceback.print_exc()
    print()

def run_all_tests():
    """Run all test cases"""
    test_basic_python()
    test_if_statement()
    test_class_method()
    test_javascript()

if __name__ == "__main__":
    # Only run the simple test for quick debugging
    test_very_simple() 