#!/usr/bin/env python3
"""
Test runner for the cb project.

This script discovers and runs all tests in the 'tests' directory.
It sets up proper environment variables and test dependencies.
"""

import os
import sys
import unittest
import argparse

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

def run_tests(pattern=None, skip_integration=True, skip_api=True, skip_persistent_indexer=True, 
           run_quick_edit=False, mock_model=False, run_real_tests=False):
    """
    Run the tests with the given pattern.
    
    Args:
        pattern: Test pattern to match (default: 'test_*.py')
        skip_integration: Whether to skip integration tests
        skip_api: Whether to skip tests that make API calls
        skip_persistent_indexer: Whether to skip persistent indexer tests (which have encryption issues)
        run_quick_edit: Whether to specifically run only quick edit tests
        mock_model: Whether to mock LLM model calls in tests
        run_real_tests: Whether to run tests with real function calls (no mocking)
    """
    # Set environment variables for tests
    if skip_integration:
        os.environ['SKIP_INTEGRATION_TESTS'] = '1'
    else:
        os.environ.pop('SKIP_INTEGRATION_TESTS', None)
        
    if skip_api:
        os.environ['SKIP_API_TESTS'] = '1'
    else:
        os.environ.pop('SKIP_API_TESTS', None)
        
    if skip_persistent_indexer:
        os.environ['SKIP_PERSISTENT_INDEXER_TESTS'] = '1'
    else:
        os.environ.pop('SKIP_PERSISTENT_INDEXER_TESTS', None)
    
    # Set mock model environment variable
    if mock_model:
        os.environ['MOCK_MODEL'] = '1'
        os.environ['MOCK_MODEL_CALLS'] = '1'
    else:
        os.environ.pop('MOCK_MODEL', None)
        os.environ.pop('MOCK_MODEL_CALLS', None)
        
    # Set environment variable to mock semantic search
    if run_quick_edit and not run_real_tests:
        os.environ['MOCK_SEARCH'] = '1'
    else:
        os.environ.pop('MOCK_SEARCH', None)
        
    # Set environment variable to skip real function tests
    if not run_real_tests:
        os.environ['SKIP_REAL_TESTS'] = '1'
    else:
        os.environ.pop('SKIP_REAL_TESTS', None)
    
    # Discover and run tests
    if run_quick_edit:
        # Import test modules for quick edit feature
        from tests.test_quick_edit import TestQuickEdit
        from tests.integration_test_quick_edit import TestQuickEditIntegration, TestQuickEditRealFunctions

        # Create test suite specifically for quick edit tests
        test_suite = unittest.TestSuite()
        test_suite.addTest(unittest.makeSuite(TestQuickEdit))
        test_suite.addTest(unittest.makeSuite(TestQuickEditIntegration))
        
        # Add real function tests if specified
        if run_real_tests:
            test_suite.addTest(unittest.makeSuite(TestQuickEditRealFunctions))
    else:
        # Discover and run all tests based on pattern
        test_loader = unittest.TestLoader()
        if pattern:
            test_suite = test_loader.discover('tests', pattern=pattern)
        else:
            test_suite = test_loader.discover('tests')
    
    test_runner = unittest.TextTestRunner(verbosity=2)
    result = test_runner.run(test_suite)
    
    return 0 if result.wasSuccessful() else 1

def main():
    """Main entry point for the test runner."""
    parser = argparse.ArgumentParser(description='Run CB project tests')
    parser.add_argument('--pattern', '-p', type=str, default='test_*.py',
                        help='Test file pattern to run (default: test_*.py)')
    parser.add_argument('--integration', '-i', action='store_true',
                        help='Run integration tests (slower)')
    parser.add_argument('--api', '-a', action='store_true',
                        help='Run tests that make API calls (requires API keys)')
    parser.add_argument('--persistent-indexer', '-pi', action='store_true',
                        help='Run persistent indexer tests (may have encryption issues)')
    parser.add_argument('--quick-edit', '-q', action='store_true',
                        help='Run only quick edit tests')
    parser.add_argument('--mock-model', '-m', action='store_true',
                        help='Mock LLM model calls to avoid API calls')
    parser.add_argument('--real-tests', '-r', action='store_true',
                        help='Run tests with real function calls (no mocking)')
    
    args = parser.parse_args()
    
    return run_tests(
        pattern=args.pattern,
        skip_integration=not args.integration,
        skip_api=not args.api,
        skip_persistent_indexer=not args.persistent_indexer,
        run_quick_edit=args.quick_edit,
        mock_model=args.mock_model,
        run_real_tests=args.real_tests
    )

if __name__ == '__main__':
    sys.exit(main())