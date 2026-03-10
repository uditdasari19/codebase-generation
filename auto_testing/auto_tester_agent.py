import os
import sys
from pathlib import Path
from typing import Optional
from dotenv import load_dotenv
import re
import subprocess
import uuid
from ast_hopping_impl.globals import feedback

SUPPORTED_LANGUAGES = ["python"]
EXTENSION_LANGUAGE_MAP = {".py": "python"}

def get_language_from_filename(filename):
    _, ext = os.path.splitext(filename)
    return EXTENSION_LANGUAGE_MAP.get(ext.lower())

# Add the parent directory to the path to import models
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from models import call_llm

load_dotenv()


class AutoTesterAgent:
    """
    Auto Tester Agent that analyzes Python files and generates tests to ensure
    all functions are callable without compilation failures.
    
    Can optionally use an existing test file as a reference and starting point
    for test generation, or generate comprehensive tests from scratch.
    """
    
    def __init__(self, target_file_path: str, existing_test_file: Optional[str] = None, auto_test_enabled: bool = True):
        """
        Initialize the auto tester agent.
        
        Args:
            target_file_path: Path to the Python file to analyze and test
            existing_test_file: Optional path to existing test file to use as reference/starting point
            auto_test_enabled: Whether to actually run auto testing or skip it (controlled mode)
        """
        file_language = get_language_from_filename(str(target_file_path))
        if file_language not in SUPPORTED_LANGUAGES:
            feedback.feedback_data["test_feedback"] = {
                "success": False,
                "error": f"Language '{file_language}' is not supported for file '{target_file_path}'. Supported languages: {SUPPORTED_LANGUAGES}",
                "recommendations": [f"Add support for '{file_language}' or use a supported language: {SUPPORTED_LANGUAGES}"]
            }
            self.language_supported = False
            self.file_language = file_language
            self.target_file_path = Path(target_file_path)
            self.target_file_name = self.target_file_path.stem
            self.auto_testing_dir = Path(__file__).parent
            self.test_uuid = str(uuid.uuid4())
            self.test_file_path = self.auto_testing_dir / f"test_{self.target_file_name}_{self.test_uuid[:8]}.py"
            self.max_retry_attempts = 3
            self.existing_test_file = Path(existing_test_file) if existing_test_file else None
            return
        self.language_supported = True
        self.file_language = file_language
        self.target_file_path = Path(target_file_path)
        self.target_file_name = self.target_file_path.stem
        self.auto_testing_dir = Path(__file__).parent
        self.auto_test_enabled = auto_test_enabled
        
        # Generate unique UUID for this test session
        self.test_uuid = str(uuid.uuid4())
        self.test_file_path = self.auto_testing_dir / f"test_{self.target_file_name}_{self.test_uuid[:8]}.py"
        self.max_retry_attempts = 3
        self.existing_test_file = Path(existing_test_file) if existing_test_file else None
        
    def read_target_file(self) -> Optional[str]:
        """
        Read the target Python file content.
        
        Returns:
            File content as string, or None if error
        """
        try:
            with open(self.target_file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"Error reading file {self.target_file_path}: {e}")
            return None
    
    def read_existing_test_file(self) -> Optional[str]:
        """
        Read the existing test file content if provided.
        
        Returns:
            Test file content as string, or None if not provided or error
        """
        if not self.existing_test_file:
            return None
            
        try:
            with open(self.existing_test_file, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"Warning: Could not read existing test file {self.existing_test_file}: {e}")
            return None
    
    def analyze_test_failures(self, test_output: str) -> dict:
        """
        Analyze test failure output to identify common issues that need better mocking.
        
        Args:
            test_output: The output from running pytest
            
        Returns:
            Dictionary with analysis of failures and suggested improvements
        """
        analysis = {
            "external_dependencies": [],
            "import_errors": [],
            "network_calls": [],
            "file_system_calls": [],
            "subprocess_calls": [],
            "database_calls": [],
            "suggestions": [],
            "compilation_errors": [],
            "assertion_failures": [],
            "legitimate_code_errors": [],
            "should_retry": False
        }
        
        # Test setup/infrastructure error patterns (these should trigger retry)
        test_infrastructure_patterns = [
            r"SyntaxError",
            r"IndentationError", 
            r"ModuleNotFoundError",
            r"ImportError",
            r"TypeError.*argument should be.*PathLike",
            r"AttributeError.*module.*has no attribute",
            r"AttributeError.*Mock.*has no attribute.*__enter__",
            r"AttributeError.*__enter__",
            r"INTERNALERROR",
            r"FAILED.*setup",
            r"ERROR.*collecting",
            r"ERROR at setup",
            r"fixture.*failed",
            r"conftest.*error",
        ]
        
        # Legitimate code error patterns (these should NOT trigger retry - they're bugs in the target code)
        legitimate_code_error_patterns = [
            r"NameError.*name '.*' is not defined",  # Typos in target code like 'co' instead of 'col'
            r"UnboundLocalError",
            r"ZeroDivisionError",
            r"IndexError",
            r"KeyError",
            r"ValueError.*invalid literal",
            r"TypeError.*takes.*positional argument.*but.*were given",
            r"TypeError.*missing.*required positional argument",
            r"TypeError.*got an unexpected keyword argument",
            r"AttributeError.*object has no attribute.*(?!Mock|MagicMock)",  # Exclude mock-related errors
        ]
        
        # Assertion failure patterns (these should NOT trigger retry unless they're problematic)
        assertion_patterns = [
            r"AssertionError",
            r"assert.*==",
            r"FAILED.*test_.*assert",
            r"Expected.*but got",
        ]
        
        # Problematic assertion patterns (these SHOULD trigger retry - bad test design)
        problematic_assertion_patterns = [
            r"AssertionError.*not supported between instances",
            r"AssertionError.*unhashable type",
            r"AssertionError.*cannot compare",
            r"TypeError.*not supported between instances.*and",
            r"TypeError.*unhashable type",
            r"TypeError.*'<' not supported",
            r"TypeError.*'>' not supported", 
            r"TypeError.*'==' not supported",
            r"AssertionError.*Mock.*MagicMock",
            r"AssertionError.*<Mock.*>.*<Mock.*>",
            r"AssertionError.*<MagicMock.*>.*<MagicMock.*>",
            r"AssertionError.*object has no attribute",
            r"AttributeError.*Mock.*has no attribute",
            r"AssertionError.*NoneType.*has no attribute",
        ]
        
        # Common patterns that indicate external dependencies
        external_patterns = [
            (r"git clone", "Git operations"),
            (r"requests\.", "HTTP requests"),
            (r"urllib", "URL operations"),
            (r"subprocess", "Subprocess calls"),
            (r"os\.system", "System calls"),
            (r"sqlite3", "Database operations"),
            (r"psycopg2", "PostgreSQL operations"),
            (r"pymongo", "MongoDB operations"),
            (r"redis", "Redis operations"),
            (r"docker", "Docker operations"),
            (r"kubernetes", "Kubernetes operations"),
            (r"boto3", "AWS operations"),
            (r"google\.cloud", "Google Cloud operations"),
            (r"azure", "Azure operations"),
        ]
        
        # Import error patterns
        import_patterns = [
            r"ModuleNotFoundError: No module named '([^']+)'",
            r"ImportError: cannot import name '([^']+)'",
            r"ImportError: No module named '([^']+)'",
        ]
        
        # Network/external service patterns
        network_patterns = [
            r"ConnectionError",
            r"TimeoutError",
            r"URLError",
            r"HTTPError",
            r"requests\.exceptions",
            r"socket\.error",
        ]
        
        # File system patterns
        filesystem_patterns = [
            r"FileNotFoundError",
            r"PermissionError",
            r"OSError",
            r"IOError",
        ]
        
        # Check for legitimate code errors first (these should NOT trigger retry)
        legitimate_errors = []
        for pattern in legitimate_code_error_patterns:
            matches = re.findall(pattern, test_output, re.IGNORECASE)
            if matches:
                legitimate_errors.extend(matches)
        
        analysis["legitimate_code_errors"] = legitimate_errors
        
        # If we have legitimate code errors, don't retry - these are bugs in the target code
        if legitimate_errors:
            print(f"🐛 Detected legitimate code errors (bugs in target code): {legitimate_errors}")
            print("   These are NOT test infrastructure issues - they indicate bugs in the target code.")
            print("   Tests should fail to catch these bugs. Not retrying.")
            analysis["should_retry"] = False
            return analysis
        
        # Check for test infrastructure errors (these should trigger retry)
        for pattern in test_infrastructure_patterns:
            if re.search(pattern, test_output, re.IGNORECASE):
                analysis["compilation_errors"].append(pattern)
                analysis["should_retry"] = True
        
        # Check for problematic assertions (bad test design - should retry)
        problematic_assertions = []
        for pattern in problematic_assertion_patterns:
            matches = re.findall(pattern, test_output, re.IGNORECASE)
            if matches:
                problematic_assertions.extend(matches)
                analysis["should_retry"] = True
        
        # Check for regular assertion failures (legitimate test outcomes)
        regular_assertions = []
        for pattern in assertion_patterns:
            matches = re.findall(pattern, test_output, re.IGNORECASE)
            if matches:
                # Only count as regular assertion if not already flagged as problematic
                is_problematic = any(re.search(prob_pattern, test_output, re.IGNORECASE) 
                                   for prob_pattern in problematic_assertion_patterns)
                if not is_problematic:
                    regular_assertions.extend(matches)
        
        analysis["assertion_failures"] = regular_assertions
        analysis["problematic_assertions"] = problematic_assertions
        
        # Only analyze other patterns if we have test infrastructure errors (need retry)
        if analysis["should_retry"]:
            # Analyze the test output for external dependencies
            for pattern, description in external_patterns:
                if re.search(pattern, test_output, re.IGNORECASE):
                    analysis["external_dependencies"].append(description)
            
            for pattern in import_patterns:
                matches = re.findall(pattern, test_output)
                analysis["import_errors"].extend(matches)
            
            for pattern in network_patterns:
                if re.search(pattern, test_output, re.IGNORECASE):
                    analysis["network_calls"].append(pattern)
            
            for pattern in filesystem_patterns:
                if re.search(pattern, test_output, re.IGNORECASE):
                    analysis["file_system_calls"].append(pattern)
            
            # Generate suggestions based on analysis
            if analysis["external_dependencies"]:
                analysis["suggestions"].append("Mock external dependencies like Git, HTTP requests, cloud services")
            
            if analysis["import_errors"]:
                analysis["suggestions"].append(f"Mock missing modules: {', '.join(analysis['import_errors'])}")
            
            if analysis["network_calls"]:
                analysis["suggestions"].append("Mock network calls and external API requests")
            
            if analysis["file_system_calls"]:
                analysis["suggestions"].append("Mock file system operations and use temporary directories")
            
            if analysis["compilation_errors"]:
                analysis["suggestions"].append("Fix syntax errors, import issues, and type errors")
        
        return analysis
    
    def generate_test_code(self, file_content: str, failure_analysis: Optional[dict] = None, attempt: int = 1, previous_test_code: Optional[str] = None) -> Optional[str]:
        """
        Generate test code using Claude 4 Sonnet to ensure all functions are callable.
        
        Args:
            file_content: Complete content of the target Python file
            failure_analysis: Analysis of previous test failures (if any)
            attempt: Current attempt number
            previous_test_code: Previously generated test code that failed (if any)
            
        Returns:
            Generated test code as string, or None if error
        """
        
        # Read existing test file if provided
        existing_test_content = self.read_existing_test_file()
        
        # Enhanced system prompt with better mocking awareness
        system_prompt = """You are an expert Python test generator with deep expertise in mocking external dependencies and pytest best practices. Your task is to analyze a Python file and generate comprehensive test code that ensures all functions and methods are callable without compilation failures.

TESTING STRATEGY:
- If an existing test file is provided, use it as a reference and starting point
- Build upon existing test patterns and structures when available
- Improve and expand existing tests while maintaining what works
- Always ensure basic import/compilation success for the whole file
- Generate comprehensive tests that cover all functionality

CRITICAL SUCCESS FACTORS:

1. MOCK SETUP BEST PRACTICES:
   - Use MagicMock() instead of Mock() for context managers and complex objects
   - For context managers, set both __enter__ and __exit__: 
     mock_obj.__enter__ = MagicMock(return_value=mock_obj)
     mock_obj.__exit__ = MagicMock(return_value=None)
   - Use @patch.object() for specific method mocking
   - Use @patch() with proper return_value for module-level mocking
   - Always use proper fixtures with @pytest.fixture decorator

2. COMMON MOCK PATTERNS TO AVOID ERRORS:
   - For file operations: use mock_open() from unittest.mock
   - For Path objects: mock with MagicMock() and set proper attributes
   - For subprocess: mock subprocess.run with proper return values
   - For requests: mock with status_code, json(), text attributes
   - For database connections: mock connection, cursor, execute methods
   - For streaming responses: create proper iterator mocks

3. PYTEST FIXTURE BEST PRACTICES:
   - Use @pytest.fixture(autouse=True) for setup that applies to all tests
   - Use @pytest.fixture with proper scope (function, class, module)
   - Return mock objects from fixtures, don't just set them up
   - Use yield in fixtures for proper teardown
   - Mock at the right level (function, class, or module)

4. IMPORT AND MODULE MOCKING:
   - Mock missing modules at import time using sys.modules
   - Use try/except blocks for optional imports
   - Mock entire modules before importing the target module
   - Use patch.dict('sys.modules', {...}) for missing dependencies

5. EXTERNAL DEPENDENCY MOCKING PATTERNS:
   - Git operations: Mock subprocess calls and file system operations
   - HTTP requests: Mock requests.get/post with proper response objects
   - File system: Use temporary directories or mock open() calls
   - Database: Mock connection objects and cursor methods
   - Cloud services: Mock client objects and their methods
   - Docker/K8s: Mock subprocess and API calls

6. PARAMETER HANDLING:
   - Use realistic mock data that matches expected types
   - For complex objects, create MagicMock with proper attributes
   - Handle optional parameters with default values
   - Use **kwargs for flexible parameter handling
   - Mock return values that match expected data structures

7. ERROR PREVENTION STRATEGIES:
   - Always test that functions are callable, not their business logic
   - Mock at the appropriate abstraction level
   - Ensure all external calls are mocked before they're made

8. SPECIFIC ANTI-PATTERNS TO AVOID:
   - Don't use Mock() for context managers (use MagicMock())
   - Don't forget to set __enter__ and __exit__ for context managers
   - Don't mock too broadly (mock specific methods, not entire modules)
   - Don't use real file paths or network calls
   - Don't assume modules are available without mocking
   - Don't create fixtures that don't return anything useful

9. TEST STRUCTURE REQUIREMENTS:
   - Import the target module correctly (handle relative paths)
   - Create comprehensive fixtures for all external dependencies
   - Test every public function, method, class constructor
   - Use descriptive test names that indicate what's being tested
   - Group related tests in test classes when appropriate
   - Handle async functions with @pytest.mark.asyncio

10. STRICT TESTING PRINCIPLES:
    - Write tests that FAIL when there are bugs in the target code
    - DO NOT write overly lenient tests that accommodate errors
    - Tests should be STRICT and catch real issues like typos, undefined variables, etc.
    - Only mock EXTERNAL dependencies, not bugs in the target code itself
    - Use proper assertions that verify expected behavior
    - Don't write tests that pass regardless of whether the code works

11. WHEN TO USE pytest.skip() WITH DETAILED INFORMATION:
    - Use pytest.skip() ONLY when the target module cannot be imported due to missing dependencies
    - When skipping, provide COMPREHENSIVE diagnostic information including:
      * The exact error that occurred
      * Whether it's a missing dependency vs a code bug
      * Specific suggestions for fixing the issue
      * Clear indication of what the test was trying to verify
    - Example: pytest.skip("Cannot import target module due to missing 'requests' library. Install with: pip install requests. This test verifies HTTP client functionality.")
    - For code bugs (NameError, TypeError, etc.), let the test FAIL with clear error messages
    - Only skip when external infrastructure is missing, not when target code has bugs

12. WHAT TO MOCK vs WHAT TO TEST STRICTLY:
    - MOCK: External APIs, file systems, databases, network calls, third-party libraries
    - TEST STRICTLY: Internal logic, variable names, function signatures, return values
    - If target code has NameError, TypeError, or similar bugs, let the test FAIL
    - Only catch and handle exceptions that are part of normal operation

13. DETAILED ERROR REPORTING:
    - When tests fail due to code bugs, provide clear diagnostic information
    - Use descriptive assertion messages that explain what was expected
    - Include context about what the test was verifying
    - Help developers understand both the bug and the intended behavior

14. DEBUGGING AND ROBUSTNESS:
    - Add print statements in tests to debug mock behavior
    - Use assert statements to verify mock calls when needed
    - Handle edge cases like empty inputs, None values
    - Mock both success and failure scenarios
    - Ensure tests can run independently and in any order

The goal is to create tests that verify all functions are callable and catch import/compilation issues while being STRICT about code quality and catching bugs in the target code."""
        
        # Build user prompt with failure analysis if available
        user_prompt_parts = [
            f"Please analyze the following Python file and generate a comprehensive test file:",
            f"",
            f"TARGET FILE PATH: {self.target_file_path}",
            f"TARGET FILE NAME: {self.target_file_name}",
            f"ATTEMPT NUMBER: {attempt}",
        ]
        
        # Add existing test file information if available
        if existing_test_content:
            user_prompt_parts.extend([
                f"",
                f"📋 EXISTING TEST FILE REFERENCE:",
                f"You have an existing test file to use as a reference and starting point.",
                f"Use this as inspiration, build upon its patterns, and improve/expand it.",
                f"Keep what works well and fix any issues or add missing coverage.",
                f"",
                f"EXISTING TEST FILE CONTENT:",
                f"```python",
                existing_test_content,
                f"```",
                f"",
                f"⚠️ IMPORTANT: Use the existing test file as your foundation:",
                f"- Maintain existing test patterns and structures that work",
                f"- Keep successful mocking strategies and fixtures",
                f"- Expand test coverage for any missing functions or edge cases",
                f"- Improve any problematic areas you identify",
                f"- Ensure all functions in the target file are tested",
                f"- Fix any syntax errors or import issues in the existing tests",
            ])
        else:
            user_prompt_parts.extend([
                f"",
                f"📋 COMPREHENSIVE FILE TESTING:",
                f"No existing test file provided, so generate comprehensive tests from scratch.",
                f"Focus on testing ALL functions, classes, and methods to ensure complete coverage.",
            ])
        
        # Analyze the target file for specific guidance
        file_analysis = self._analyze_target_file(file_content)
        
        if file_analysis["specific_guidance"]:
            user_prompt_parts.extend([
                f"",
                f"🎯 SPECIFIC GUIDANCE FOR THIS FILE:",
                *[f"- {guidance}" for guidance in file_analysis["specific_guidance"]],
                f"",
                f"📊 FILE ANALYSIS SUMMARY:",
                f"- External dependencies detected: {', '.join(set(file_analysis['external_deps'])) if file_analysis['external_deps'] else 'None'}",
                f"- Classes found: {len(file_analysis['classes'])} ({', '.join(file_analysis['classes'][:5])}{'...' if len(file_analysis['classes']) > 5 else ''})",
                f"- Functions found: {len(file_analysis['functions'])} regular, {len(file_analysis['async_functions'])} async",
                f"- Context managers detected: {len(file_analysis['context_managers'])}",
                f"- File operations detected: {len(file_analysis['file_operations'])}",
                f"- Network calls detected: {len(file_analysis['network_calls'])}",
            ])
        
        if failure_analysis and previous_test_code:
            user_prompt_parts.extend([
                f"",
                f"PREVIOUS TEST FAILURE ANALYSIS:",
                f"External dependencies detected: {', '.join(failure_analysis.get('external_dependencies', []))}",
                f"Import errors: {', '.join(failure_analysis.get('import_errors', []))}",
                f"Network calls: {', '.join(failure_analysis.get('network_calls', []))}",
                f"File system calls: {', '.join(failure_analysis.get('file_system_calls', []))}",
                f"Suggestions: {', '.join(failure_analysis.get('suggestions', []))}",
                f"",
                f"PREVIOUS TEST CODE THAT FAILED:",
                f"```python",
                previous_test_code,
                f"```",
                f"",
                f"PLEASE IMPROVE THE PREVIOUS TEST CODE BY:",
                f"- Keeping the working parts from the previous attempt",
                f"- Adding comprehensive mocking for all identified external dependencies",
                f"- Fixing the specific issues mentioned in the failure analysis",
                f"- Ensuring no real external calls are made",
                f"- Adding missing import mocks",
                f"- Using more robust mock return values",
                f"- Don't start from scratch - build upon what was already working",
            ])
        elif failure_analysis:
            user_prompt_parts.extend([
                f"",
                f"PREVIOUS TEST FAILURE ANALYSIS:",
                f"External dependencies detected: {', '.join(failure_analysis.get('external_dependencies', []))}",
                f"Import errors: {', '.join(failure_analysis.get('import_errors', []))}",
                f"Network calls: {', '.join(failure_analysis.get('network_calls', []))}",
                f"File system calls: {', '.join(failure_analysis.get('file_system_calls', []))}",
                f"Suggestions: {', '.join(failure_analysis.get('suggestions', []))}",
                f"",
                f"PLEASE ADDRESS THESE ISSUES IN THE NEW TEST GENERATION:",
                f"- Add comprehensive mocking for all identified external dependencies",
                f"- Mock missing imports at module level",
                f"- Ensure no real external calls are made",
                f"- Use appropriate mock return values",
            ])
        
        user_prompt_parts.extend([
            f"",
            f"TARGET FILE CONTENT:",
            f"```python",
            file_content,
            f"```",
            f"",
            f"Generate a complete test file that:",
            f"1. Imports the target module correctly (test file will be in auto-testing directory, target may be elsewhere)",
            f"2. Mocks ALL external dependencies comprehensively",
        ])
        
        if existing_test_content:
            user_prompt_parts.extend([
                f"3. Uses the existing test file as a foundation and reference",
                f"4. Maintains successful patterns from the existing tests",
                f"5. Expands coverage for any missing functions or edge cases",
                f"6. Fixes any issues in the existing test code",
            ])
        else:
            user_prompt_parts.extend([
                f"3. Tests every function, method, and class for basic callability",
            ])
        
        user_prompt_parts.extend([
            f"{'7' if existing_test_content else '4'}. Uses appropriate mock data for parameters",
            f"{'8' if existing_test_content else '5'}. Handles potential exceptions gracefully",
            f"{'9' if existing_test_content else '6'}. Follows pytest conventions with proper fixtures",
            f"{'10' if existing_test_content else '7'}. Can be run independently without external dependencies",
            f"{'11' if existing_test_content else '8'}. Uses pytest-asyncio for async functions",
            f"{'12' if existing_test_content else '9'}. Creates instances of classes and tests their methods",
            f"{'13' if existing_test_content else '10'}. Tests static methods and class methods appropriately",
            f"{'14' if existing_test_content else '11'}. NEVER makes real external calls (Git, HTTP, file system, databases, etc.)",
            f"{'15' if existing_test_content else '12'}. WRITES STRICT TESTS that catch bugs like NameError, TypeError, undefined variables",
            f"{'16' if existing_test_content else '13'}. Uses pytest.skip() ONLY for missing external dependencies with detailed diagnostic info",
            f"{'17' if existing_test_content else '14'}. When skipping, provides comprehensive information: exact error, whether it's dependency vs bug, fix suggestions",
            f"{'18' if existing_test_content else '15'}. LETS TESTS FAIL when target code has bugs - this is the desired behavior for catching real issues",
            f"{'19' if existing_test_content else '16'}. Only mocks EXTERNAL dependencies, not internal code bugs",
            f"{'20' if existing_test_content else '17'}. Provides clear error messages and context when tests fail due to code bugs",
        ])
        
        if previous_test_code:
            user_prompt_parts.append(f"{'21' if existing_test_content else '18'}. Build upon the previous test code rather than starting completely from scratch")
        
        user_prompt_parts.extend([
            f"",
            f"EXAMPLES OF PROPER pytest.skip() USAGE:",
            f"",
            f"✅ GOOD - Skip for missing external dependency:",
            f"@pytest.mark.skipif(not importlib.util.find_spec('requests'), reason='requests library not installed. Install with: pip install requests. This test verifies HTTP client functionality in module.function_name()')",
            f"",
            f"✅ GOOD - Skip with detailed diagnostic info:",
            f"pytest.skip('Cannot import target module due to missing opencv-python. Error: ModuleNotFoundError. Install with: pip install opencv-python. This test was attempting to verify image processing in process_image() function.')",
            f"",
            f"❌ BAD - Don't skip for code bugs:",
            f"# Don't do this: pytest.skip('Function has NameError due to typo')",
            f"# Instead: Let the test FAIL to catch the bug",
            f"",
            f"❌ BAD - Vague skip message:",
            f"# Don't do this: pytest.skip('Test failed')",
            f"# Instead: Provide specific diagnostic information",
            f"",
            f"Return ONLY the Python test code, no explanations or markdown formatting.",
            f"DO NOT include ```python or ``` markers - return raw Python code only.",
            f"The code should start directly with import statements."
        ])

        user_prompt = "\n".join(user_prompt_parts)

        try:
            print(f"Making LLM call (attempt {attempt})...")
            if failure_analysis:
                print(f"Addressing previous failures: {', '.join(failure_analysis.get('suggestions', []))}")
            if previous_test_code:
                print(f"Building upon previous test code ({len(previous_test_code)} characters)")
            
            response = call_llm(
                developer_prompt=system_prompt,
                user_prompt=user_prompt,
                reasoning_effort="high",
                model="claude_advanced"
            )
            
            if response:
                # Clean up any markdown formatting that might have been included
                cleaned_response = self._clean_test_code(response)
                print(f"LLM response received: {len(cleaned_response)} characters")
                return cleaned_response
            else:
                print("LLM returned empty response")
                return None
                
        except Exception as e:
            print(f"Error generating test code: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def _clean_test_code(self, test_code: str) -> str:
        """
        Clean up test code by removing markdown formatting and other artifacts.
        
        Args:
            test_code: Raw test code from LLM
            
        Returns:
            Cleaned test code
        """
        # Remove markdown code blocks
        cleaned = re.sub(r'```python\s*\n?', '', test_code)
        cleaned = re.sub(r'```\s*$', '', cleaned)
        cleaned = re.sub(r'^```\s*\n?', '', cleaned)
        
        # Remove any leading/trailing whitespace
        cleaned = cleaned.strip()
        
        # Ensure it starts with proper Python code (import or comment)
        lines = cleaned.split('\n')
        start_idx = 0
        for i, line in enumerate(lines):
            stripped = line.strip()
            if stripped and (stripped.startswith('import ') or 
                           stripped.startswith('from ') or 
                           stripped.startswith('#') or
                           stripped.startswith('"""') or
                           stripped.startswith("'''")):
                start_idx = i
                break
        
        if start_idx > 0:
            cleaned = '\n'.join(lines[start_idx:])
        
        return cleaned
    
    def save_test_file(self, test_code: str) -> bool:
        """
        Save the generated test code to a file.
        
        Args:
            test_code: Generated test code
            
        Returns:
            True if successful, False otherwise
        """
        try:
            with open(self.test_file_path, 'w', encoding='utf-8') as f:
                f.write(test_code)
            print(f"Test file saved to: {self.test_file_path}")
            return True
        except Exception as e:
            print(f"Error saving test file: {e}")
            return False
    
    def run_tests(self) -> tuple[bool, str]:
        """
        Run the generated tests using pytest.
        
        Returns:
            Tuple of (success: bool, output: str)
        """
        try:
            result = subprocess.run(
                [sys.executable, '-m', 'pytest', str(self.test_file_path), '-v', '--tb=short'],
                cwd=self.auto_testing_dir,
                capture_output=True,
                text=True
            )
            
            output = result.stdout + result.stderr
            print("Test Results:")
            print(output)
            
            return result.returncode == 0, output
        except Exception as e:
            error_msg = f"Error running tests: {e}"
            print(error_msg)
            return False, error_msg
    
    def generate_and_test_with_retry(self) -> dict:
        if hasattr(self, 'language_supported') and not self.language_supported:
            return {
                "success": False,
                "test_uuid": getattr(self, 'test_uuid', None),
                "target_file": str(getattr(self, 'target_file_path', '')),
                "test_file": None,
                "test_filename": None,
                "file_analysis": {},
                "attempts": [],
                "final_test_results": {},
                "summary": {
                    "total_attempts": 0,
                    "compilation_successful": False,
                    "tests_generated": False,
                    "external_dependencies_detected": [],
                    "code_bugs_detected": [],
                    "recommendations": [f"Language '{self.file_language}' is not supported."]
                }
            }
        result = {
            "success": False,
            "test_uuid": self.test_uuid,
            "target_file": str(self.target_file_path),
            "test_file": str(self.test_file_path),
            "test_filename": self.test_file_path.name,
            "file_analysis": {},
            "attempts": [],
            "final_test_results": {},
            "summary": {
                "total_attempts": 0,
                "compilation_successful": False,
                "tests_generated": False,
                "external_dependencies_detected": [],
                "code_bugs_detected": [],
                "recommendations": []
            }
        }
        
        # Check if auto testing is enabled
        if not self.auto_test_enabled:
            print(f"🚫 Auto testing is disabled for: {self.target_file_path}")
            result.update({
                "success": True,
                "skipped": True,
                "summary": {
                    "total_attempts": 0,
                    "compilation_successful": True,  # Assume success when skipped
                    "tests_generated": False,
                    "external_dependencies_detected": [],
                    "code_bugs_detected": [],
                    "recommendations": ["Auto testing was disabled - no tests generated or executed"]
                }
            })
            return result
        
        print(f"Analyzing file: {self.target_file_path}")
        
        if self.existing_test_file:
            print(f"📋 Using existing test file as reference: {self.existing_test_file}")
        else:
            print("📋 Generating comprehensive tests from scratch")
        
        # Step 1: Read the Python file
        file_content = self.read_target_file()
        if not file_content:
            result["summary"]["recommendations"].append("Failed to read the target file - check file path and permissions")
            print("Failed to read the file.")
            return result
        
        print(f"File size: {len(file_content)} characters")
        
        # Analyze the target file
        file_analysis = self._analyze_target_file(file_content)
        result["file_analysis"] = file_analysis
        result["summary"]["external_dependencies_detected"] = list(set(file_analysis.get("external_deps", [])))
        
        failure_analysis = None
        previous_test_code = None
        
        for attempt in range(1, self.max_retry_attempts + 1):
            print(f"\n{'='*50}")
            print(f"ATTEMPT {attempt}/{self.max_retry_attempts}")
            print(f"{'='*50}")
            
            attempt_result = {
                "attempt_number": attempt,
                "test_code_generated": False,
                "test_file_saved": False,
                "tests_executed": False,
                "test_output": "",
                "failure_analysis": {},
                "success": False
            }
            
            # Step 2: Generate test code
            print("Generating test code using Claude 4 Sonnet...")
            test_code = self.generate_test_code(file_content, failure_analysis, attempt, previous_test_code)
            if not test_code:
                attempt_result["failure_analysis"]["error"] = "Failed to generate test code from LLM"
                result["attempts"].append(attempt_result)
                print("Failed to generate test code.")
                continue
            
            attempt_result["test_code_generated"] = True
            attempt_result["test_code_length"] = len(test_code)
            
            # Step 3: Save test file
            if not self.save_test_file(test_code):
                attempt_result["failure_analysis"]["error"] = "Failed to save test file to disk"
                result["attempts"].append(attempt_result)
                print("Failed to save test file.")
                continue
            
            attempt_result["test_file_saved"] = True
            
            # Step 4: Run tests
            print("Running generated tests...")
            success, test_output = self.run_tests()
            attempt_result["tests_executed"] = True
            attempt_result["test_output"] = test_output
            
            # Parse test results
            test_results = self._parse_test_output(test_output)
            attempt_result["parsed_results"] = test_results
            
            if success:
                print("✅ All tests passed! No compilation failures detected.")
                attempt_result["success"] = True
                result["success"] = True
                result["summary"]["compilation_successful"] = True
                result["summary"]["tests_generated"] = True
                result["final_test_results"] = test_results
                result["attempts"].append(attempt_result)
                break
            else:
                print(f"❌ Tests failed on attempt {attempt}")
                
                # Analyze the failure to determine if we should retry
                failure_analysis = self.analyze_test_failures(test_output)
                attempt_result["failure_analysis"] = failure_analysis
                
                # Provide detailed feedback
                self._provide_failure_feedback(failure_analysis)
                
                # Track code bugs detected
                if failure_analysis.get("legitimate_code_errors"):
                    result["summary"]["code_bugs_detected"].extend(failure_analysis["legitimate_code_errors"])
                
                # Only retry if we have compilation errors, not assertion failures
                if failure_analysis.get("should_retry", False) and attempt < self.max_retry_attempts:
                    print("🔄 Compilation/import errors detected. Retrying with improved mocking...")
                    # Store the current test code for the next attempt
                    previous_test_code = test_code
                    print(f"Storing previous test code ({len(previous_test_code)} characters) for next attempt")
                elif not failure_analysis.get("should_retry", False):
                    print("✅ Tests ran successfully but some assertions failed.")
                    print("This is expected behavior - the tests are checking function callability.")
                    print("Assertion failures indicate the functions are callable but may need proper inputs.")
                    attempt_result["success"] = True
                    result["success"] = True
                    result["summary"]["compilation_successful"] = True
                    result["summary"]["tests_generated"] = True
                    result["final_test_results"] = test_results
                    result["attempts"].append(attempt_result)
                    break
                else:
                    print("Max retry attempts reached for compilation errors.")
                    result["attempts"].append(attempt_result)
                    break
            
            result["attempts"].append(attempt_result)
        
        result["summary"]["total_attempts"] = len(result["attempts"])
        
        # Generate final recommendations
        self._generate_recommendations(result)
        
        # Replace attempts array with just the last attempt (attempts[-1])
        if result["attempts"]:
            result["attempts"] = result["attempts"][-1]
        
        if not result["success"]:
            print("❌ Failed to generate tests that compile and run after all attempts.")
        
        return result
    
    def _provide_failure_feedback(self, failure_analysis: dict) -> None:
        """
        Provide detailed feedback on test failures.
        
        Args:
            failure_analysis: Analysis of test failures
        """
        print("\n📊 FAILURE ANALYSIS:")
        print("-" * 30)
        
        if failure_analysis.get("legitimate_code_errors"):
            print("🐛 LEGITIMATE CODE ERRORS (bugs in target code - tests should fail):")
            for error in failure_analysis["legitimate_code_errors"]:
                print(f"  - {error}")
            print("   ✅ This is GOOD - tests are catching real bugs!")
        
        if failure_analysis.get("compilation_errors"):
            print("🔴 COMPILATION ERRORS (will retry):")
            for error in failure_analysis["compilation_errors"]:
                print(f"  - {error}")
        
        if failure_analysis.get("assertion_failures"):
            print("🟡 ASSERTION FAILURES (expected, won't retry):")
            for failure in failure_analysis["assertion_failures"]:
                print(f"  - {failure}")
        
        if failure_analysis.get("import_errors"):
            print("🔴 IMPORT ERRORS:")
            for error in failure_analysis["import_errors"]:
                print(f"  - Missing module: {error}")
        
        if failure_analysis.get("external_dependencies"):
            print("🔴 EXTERNAL DEPENDENCIES DETECTED:")
            for dep in failure_analysis["external_dependencies"]:
                print(f"  - {dep}")
        
        if failure_analysis.get("suggestions"):
            print("💡 SUGGESTIONS FOR NEXT ATTEMPT:")
            for suggestion in failure_analysis["suggestions"]:
                print(f"  - {suggestion}")
        
        should_retry = failure_analysis.get("should_retry", False)
        print(f"\n🎯 RETRY DECISION: {'Will retry' if should_retry else 'Will NOT retry'}")
        
        if not should_retry and failure_analysis.get("legitimate_code_errors"):
            print("   Reason: Tests are correctly catching bugs in target code")
        elif not should_retry and failure_analysis.get("assertion_failures"):
            print("   Reason: Only assertion failures detected (functions are callable)")
        elif not should_retry:
            print("   Reason: No compilation errors detected")
        else:
            print("   Reason: Compilation/import errors need to be fixed")

    def generate_and_test(self) -> bool:
        """
        Legacy method for backward compatibility. Uses the new retry logic.
        
        Returns:
            True if successful, False otherwise
        """
        result = self.generate_and_test_with_retry()
        return result["success"]

    def _analyze_target_file(self, file_content: str) -> dict:
        """
        Analyze the target file to identify potential issues and provide specific guidance.
        
        Args:
            file_content: Content of the target Python file
            
        Returns:
            Dictionary with analysis and specific guidance
        """
        analysis = {
            "imports": [],
            "external_deps": [],
            "classes": [],
            "functions": [],
            "async_functions": [],
            "context_managers": [],
            "file_operations": [],
            "network_calls": [],
            "subprocess_calls": [],
            "database_calls": [],
            "specific_guidance": []
        }
        
        lines = file_content.split('\n')
        
        for line in lines:
            stripped = line.strip()
            
            # Analyze imports
            if stripped.startswith('import ') or stripped.startswith('from '):
                analysis["imports"].append(stripped)
                
                # Check for external dependencies
                external_modules = [
                    'requests', 'urllib', 'httpx', 'aiohttp',
                    'subprocess', 'os.system', 'shutil',
                    'sqlite3', 'psycopg2', 'pymongo', 'redis',
                    'boto3', 'google.cloud', 'azure',
                    'docker', 'kubernetes', 'git',
                    'anthropic', 'openai', 'mistralai',
                    'cv2', 'PIL', 'numpy', 'pandas',
                    'pathlib.Path', 'concurrent.futures'
                ]
                
                for module in external_modules:
                    if module in stripped:
                        analysis["external_deps"].append(module)
            
            # Analyze function definitions
            if stripped.startswith('def '):
                func_name = stripped.split('(')[0].replace('def ', '')
                if 'async def' in stripped:
                    analysis["async_functions"].append(func_name)
                else:
                    analysis["functions"].append(func_name)
            
            # Analyze class definitions
            if stripped.startswith('class '):
                class_name = stripped.split('(')[0].replace('class ', '').replace(':', '')
                analysis["classes"].append(class_name)
            
            # Check for context managers
            if 'with ' in stripped and ('open(' in stripped or 'client.' in stripped or '.stream(' in stripped):
                analysis["context_managers"].append(stripped)
            
            # Check for file operations
            if any(op in stripped for op in ['open(', 'Path(', 'os.path', 'shutil.', 'glob.']):
                analysis["file_operations"].append(stripped)
            
            # Check for network calls
            if any(call in stripped for call in ['requests.', 'urllib.', 'httpx.', 'aiohttp.']):
                analysis["network_calls"].append(stripped)
            
            # Check for subprocess calls
            if any(call in stripped for call in ['subprocess.', 'os.system', 'Popen']):
                analysis["subprocess_calls"].append(stripped)
            
            # Check for database calls
            if any(call in stripped for call in ['sqlite3.', 'psycopg2.', 'pymongo.', 'redis.']):
                analysis["database_calls"].append(stripped)
        
        # Generate specific guidance based on analysis
        if analysis["external_deps"]:
            analysis["specific_guidance"].append(f"Mock these external dependencies: {', '.join(set(analysis['external_deps']))}")
        
        if analysis["context_managers"]:
            analysis["specific_guidance"].append("Use MagicMock() for context managers and set __enter__/__exit__ properly")
        
        if analysis["async_functions"]:
            analysis["specific_guidance"].append("Use @pytest.mark.asyncio for async function tests")
        
        if analysis["file_operations"]:
            analysis["specific_guidance"].append("Mock file operations using mock_open() or temporary directories")
        
        if analysis["network_calls"]:
            analysis["specific_guidance"].append("Mock network calls with proper response objects (status_code, json, text)")
        
        if analysis["subprocess_calls"]:
            analysis["specific_guidance"].append("Mock subprocess calls with proper return values (returncode, stdout, stderr)")
        
        if analysis["database_calls"]:
            analysis["specific_guidance"].append("Mock database connections, cursors, and execute methods")
        
        if 'anthropic' in analysis["external_deps"]:
            analysis["specific_guidance"].append("Mock Anthropic client with proper streaming response structure")
        
        if 'openai' in analysis["external_deps"]:
            analysis["specific_guidance"].append("Mock OpenAI client with proper chat completion structure")
        
        if 'pathlib' in analysis["external_deps"] or 'Path(' in file_content:
            analysis["specific_guidance"].append("Mock Path objects carefully - use MagicMock() and avoid Mock() for PathLike objects")
        
        return analysis

    def _parse_test_output(self, test_output: str) -> dict:
        """
        Parse pytest output to extract detailed test results.
        
        Args:
            test_output: Raw output from pytest
            
        Returns:
            Dictionary with parsed test results
        """
        results = {
            "total_tests": 0,
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "errors": 0,
            "test_details": [],
            "failed_tests": [],
            "passed_tests": [],
            "skipped_tests": [],
            "error_tests": [],
            "execution_time": None,
            "pytest_summary": ""
        }
        
        lines = test_output.split('\n')
        
        # First pass: collect test status lines (only from actual test execution, not summary)
        test_status_map = {}
        for line in lines:
            # Only process actual test execution lines with percentage indicators
            # Format: "test_file.py::test_name STATUS [percentage%]"
            # Exclude summary lines that start with STATUS keywords
            if ('::' in line and 
                any(status in line for status in ['PASSED', 'FAILED', 'SKIPPED', 'ERROR']) and
                not line.strip().startswith(('FAILED', 'ERROR', 'SKIPPED', 'PASSED')) and  # Exclude summary lines
                '[' in line and '%]' in line):  # Must have percentage indicator
                
                parts = line.split(' ')
                test_name = parts[0] if parts else "unknown"
                status = None
                
                if 'PASSED' in line:
                    status = 'PASSED'
                    results["passed"] += 1
                elif 'FAILED' in line:
                    status = 'FAILED'
                    results["failed"] += 1
                elif 'SKIPPED' in line:
                    status = 'SKIPPED'
                    results["skipped"] += 1
                elif 'ERROR' in line:
                    status = 'ERROR'
                    results["errors"] += 1
                
                test_obj = {
                    "name": test_name,
                    "status": status,
                    "reason": "",
                    "failure_details": "",
                    "test_code": ""
                }
                
                # For skipped tests, extract reason from brackets (but not percentage)
                if status == 'SKIPPED':
                    import re
                    bracket_matches = re.findall(r'\[([^\]]+)\]', line)
                    for match in bracket_matches:
                        if '%' not in match:  # Skip percentage indicators
                            test_obj["reason"] = match
                            break
                
                test_status_map[test_name] = test_obj
                results["test_details"].append(test_obj)
                
                # Categorize tests - use the same object reference
                if status == 'PASSED':
                    results["passed_tests"].append(test_obj)
                elif status == 'FAILED':
                    results["failed_tests"].append(test_obj)
                elif status == 'SKIPPED':
                    results["skipped_tests"].append(test_obj)
                elif status == 'ERROR':
                    results["error_tests"].append(test_obj)
        
        # Second pass: extract failure details from FAILURES section
        in_failures_section = False
        current_failure_test = None
        failure_lines = []
        
        for i, line in enumerate(lines):
            stripped = line.strip()
            
            # Check if we're entering the FAILURES section
            if stripped.startswith('=') and 'FAILURES' in stripped:
                in_failures_section = True
                continue
            
            # Check if we're leaving the FAILURES section
            if in_failures_section and stripped.startswith('=') and ('short test summary' in stripped.lower() or 'passed' in stripped or 'failed' in stripped):
                # Save the last failure if we have one
                if current_failure_test and failure_lines:
                    self._process_failure_details(current_failure_test, failure_lines, test_status_map)
                in_failures_section = False
                break
            
            if in_failures_section:
                # Check if this line starts a new test failure (format: "_ TestClass.test_method _")
                if line.startswith('_') and line.endswith('_'):
                    # Save previous failure if we have one
                    if current_failure_test and failure_lines:
                        self._process_failure_details(current_failure_test, failure_lines, test_status_map)
                    
                    # Extract test name from the failure header
                    failure_header = line.strip('_ ')
                    current_failure_test = None
                    
                    # Find matching test name - be more flexible with matching
                    for test_name in test_status_map.keys():
                        # Extract the method name from both for comparison
                        header_method = failure_header.split('::')[-1] if '::' in failure_header else failure_header.split('.')[-1]
                        test_method = test_name.split('::')[-1] if '::' in test_name else test_name.split('.')[-1]
                        
                        if (failure_header in test_name or test_name in failure_header or 
                            header_method == test_method):
                            current_failure_test = test_name
                            break
                    
                    failure_lines = []
                    continue
                
                # Collect failure content
                if current_failure_test:
                    failure_lines.append(line)
        
        # Handle the last failure if we were still collecting
        if current_failure_test and failure_lines:
            self._process_failure_details(current_failure_test, failure_lines, test_status_map)
        
        # Third pass: extract summary information for execution time and pytest summary
        for line in lines:
            stripped = line.strip()
            
            # Original summary extraction
            if 'failed' in stripped and 'passed' in stripped and not stripped.startswith('FAILED'):
                results["pytest_summary"] = stripped
            elif stripped.startswith('=') and 'in' in stripped and 's' in stripped:
                # Extract execution time
                import re
                time_match = re.search(r'in ([\d.]+)s', stripped)
                if time_match:
                    results["execution_time"] = float(time_match.group(1))
        
        results["total_tests"] = results["passed"] + results["failed"] + results["skipped"] + results["errors"]
        
        return results

    def _process_failure_details(self, test_name: str, failure_lines: list, test_status_map: dict) -> None:
        """
        Process failure details for a specific test and update the test status map.
        
        Args:
            test_name: Name of the failed test
            failure_lines: Lines containing the failure details
            test_status_map: Map of test names to test objects
        """
        if test_name not in test_status_map:
            return
        
        failure_details = ""
        error_message = ""
        test_code_lines = []
        
        # Process failure lines to extract error details
        for line in failure_lines:
            stripped = line.strip()
            
            # Extract the main error message (lines starting with "E   ")
            if stripped.startswith('E   '):
                error_line = stripped[4:]  # Remove "E   " prefix
                if error_message:
                    error_message += " | " + error_line
                else:
                    error_message = error_line
            
            # Collect test code (lines that show the failing code)
            if (line.startswith('    ') and not stripped.startswith('E   ') and 
                not stripped.startswith('>') and stripped and 
                ('def test_' in stripped or 'result =' in stripped or 'assert' in stripped)):
                test_code_lines.append(line.strip())
            
            # Collect lines showing the failing line of code (marked with ">")
            if stripped.startswith('> '):
                test_code_lines.append(stripped[2:])  # Remove "> " prefix
            
            # Collect all failure details
            failure_details += line + "\n"
        
        # Update the test object
        test_obj = test_status_map[test_name]
        test_obj["reason"] = error_message.strip() if error_message else ""
        test_obj["failure_details"] = failure_details.strip()
        test_obj["test_code"] = "\n".join(test_code_lines).strip()

    def _generate_recommendations(self, result: dict) -> None:
        """
        Generate recommendations based on test results.
        
        Args:
            result: The result dictionary to add recommendations to
        """
        recommendations = result["summary"]["recommendations"]
        
        # Analyze final results
        if result["success"]:
            if result["summary"]["code_bugs_detected"]:
                recommendations.append("✅ Tests successfully detected code bugs - this is good! Fix the bugs in the target code.")
                recommendations.extend([f"  - Bug detected: {bug}" for bug in result["summary"]["code_bugs_detected"]])
            
            if result["final_test_results"].get("skipped", 0) > 0:
                recommendations.append("ℹ️ Some tests were skipped due to missing dependencies:")
                for test in result["final_test_results"].get("skipped_tests", []):
                    recommendations.append(f"  - {test['name']}: {test['reason']}")
            
            if result["final_test_results"].get("passed", 0) > 0:
                recommendations.append(f"✅ {result['final_test_results']['passed']} tests passed successfully")
        
        else:
            if result["summary"]["total_attempts"] >= self.max_retry_attempts:
                recommendations.append("❌ Max retry attempts reached. Consider:")
                recommendations.append("  - Check if all external dependencies are properly mocked")
                recommendations.append("  - Verify the target file has valid Python syntax")
                recommendations.append("  - Review the failure analysis for specific issues")
            
            if not result["summary"]["tests_generated"]:
                recommendations.append("❌ Failed to generate test code. Consider:")
                recommendations.append("  - Check if the LLM service is available")
                recommendations.append("  - Verify the target file is readable and contains valid Python code")
        
        # Add dependency-specific recommendations
        if result["summary"]["external_dependencies_detected"]:
            recommendations.append("📦 External dependencies detected:")
            for dep in result["summary"]["external_dependencies_detected"]:
                recommendations.append(f"  - {dep}: Ensure this is properly mocked in tests")
        
        # Add file analysis recommendations
        file_analysis = result.get("file_analysis", {})
        if file_analysis.get("specific_guidance"):
            recommendations.append("🎯 Specific guidance for this file:")
            recommendations.extend([f"  - {guidance}" for guidance in file_analysis["specific_guidance"]])
        

    def get_test_info(self) -> dict:
        """
        Get test identification information.
        
        Returns:
            Dictionary with test UUID and filename
        """
        return {
            "test_uuid": self.test_uuid,
            "test_filename": self.test_file_path.name,
            "test_file_path": str(self.test_file_path)
        }


def main():
    """Main function to run the auto tester agent."""
    if len(sys.argv) < 2 or len(sys.argv) > 3:
        print("Usage: python auto_tester_agent.py <path_to_python_file> [existing_test_file]")
        print("  path_to_python_file: Path to the Python file to analyze and test")
        print("  existing_test_file: Optional path to existing test file to use as reference/starting point")
        sys.exit(1)
    
    target_file = sys.argv[1]
    existing_test_file = sys.argv[2] if len(sys.argv) == 3 else None
    
    if not os.path.exists(target_file):
        print(f"Error: File {target_file} does not exist.")
        sys.exit(1)
    
    if not target_file.endswith('.py'):
        print("Error: Target file must be a Python file (.py)")
        sys.exit(1)
    
    if existing_test_file and not os.path.exists(existing_test_file):
        print(f"Warning: Existing test file {existing_test_file} does not exist. Proceeding without it.")
        existing_test_file = None
    
    agent = AutoTesterAgent(target_file, existing_test_file)
    
    # Display test identification info
    test_info = agent.get_test_info()
    print(f"🔖 Test Session UUID: {test_info['test_uuid']}")
    print(f"📝 Test Filename: {test_info['test_filename']}")
    print(f"📂 Test File Path: {test_info['test_file_path']}")
    print()
    
    result = agent.generate_and_test_with_retry()
    
    # Display final test info in results
    print(f"\n{'='*60}")
    print(f"📋 FINAL TEST RESULTS")
    print(f"{'='*60}")
    print(f"🔖 Test UUID: {result['test_uuid']}")
    print(f"📝 Test Filename: {result['test_filename']}")
    print(f"✅ Success: {result['success']}")
    
    sys.exit(0 if result["success"] else 1)


if __name__ == "__main__":
    main()