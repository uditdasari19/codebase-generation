#!/usr/bin/env python3
"""
Script to run tests with proper Python path setup.
"""

import os
import sys
import pytest

if __name__ == "__main__":
    # Add the project root to the Python path
    project_root = os.path.abspath(os.path.dirname(__file__))
    sys.path.insert(0, project_root)
    
    # Run the tests
    pytest.main(["-v", "tests/test_terminal_use_agent.py"]) 