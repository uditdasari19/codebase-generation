# Auto Tester Agent

An intelligent Python testing agent that analyzes Python files and automatically generates tests to ensure all functions and methods are callable without compilation failures.

## Overview

The Auto Tester Agent uses Claude 3.7 Sonnet to analyze Python files and generate comprehensive test suites. The primary goal is to catch compilation issues, import problems, and basic syntax errors rather than testing business logic.

## Features

- 🔍 **AST Analysis**: Parses Python files to extract functions, classes, imports, and global variables
- 🤖 **AI-Powered Test Generation**: Uses Claude 3.7 Sonnet to generate intelligent test code
- 📦 **Automatic Import Handling**: Properly handles imports and path variables
- 🧪 **Pytest Integration**: Generates pytest-compatible test files
- ⚡ **Async Support**: Handles async functions with pytest-asyncio
- 🛡️ **Error Handling**: Graceful handling of expected failures
- 📊 **Comprehensive Reporting**: Detailed test results and error reporting

## Installation

The Auto Tester Agent is already set up in this directory. Make sure you have the required dependencies:

```bash
pip install pytest pytest-asyncio python-dotenv
```

All other dependencies should already be available from the main project's `requirements.txt`.

## Usage

### Method 1: Interactive Mode

Run the helper script without arguments to see available Python files:

```bash
cd auto-testing
python run_auto_tester.py
```

This will show you a numbered list of all Python files in the codebase. Simply enter the number of the file you want to test.

### Method 2: Direct File Path

Specify the Python file directly:

```bash
cd auto-testing
python run_auto_tester.py ../models.py
```

Or from the main directory:

```bash
python auto-testing/run_auto_tester.py models.py
```

### Method 3: Using the Agent Class Directly

```python
from auto_tester_agent import AutoTesterAgent

# Create agent instance
agent = AutoTesterAgent("../models.py")

# Run the complete workflow
success = agent.generate_and_test()

# Or run individual steps
analysis = agent.analyze_python_file()
test_code = agent.generate_test_code(analysis)
agent.save_test_file(test_code)
agent.run_tests()
```

## How It Works

1. **File Analysis**: The agent uses Python's AST module to parse the target file and extract:
   - All imports (regular and from imports)
   - Top-level functions with their signatures
   - Classes and their methods
   - Global variables

2. **Test Generation**: The extracted information is sent to Claude 3.7 Sonnet with a detailed prompt that includes:
   - File structure and content
   - Function signatures and documentation
   - Import requirements
   - Instructions for generating callable tests

3. **Test Execution**: The generated test file is saved in the `auto-testing` directory and executed using pytest.

## Generated Test Files

Test files are automatically saved as `test_{filename}.py` in the `auto-testing` directory. These files:

- Import the target module correctly (handling path variables)
- Test every function and method for basic callability
- Use appropriate mock data for parameters
- Handle potential exceptions gracefully
- Follow pytest conventions
- Can be run independently

## Example Output

```
🤖 Auto Tester Agent
==================================================
📁 Target file: /path/to/models.py
Analyzing file: /path/to/models.py
Found 15 functions and 3 classes
Generating test code using Claude 3.7 Sonnet...
Test file saved to: /path/to/auto-testing/test_models.py
Running generated tests...
Test Results:
========================= test session starts =========================
collected 18 items

test_models.py::test_count_tokens PASSED                        [ 5%]
test_models.py::test_chunk_text PASSED                          [11%]
test_models.py::test_call_openai PASSED                         [16%]
...
========================= 18 passed in 2.34s =========================
✅ All tests passed! No compilation failures detected.
```

## Configuration

The agent uses environment variables loaded via `python-dotenv`. Make sure your `.env` file contains the necessary API keys:

```env
ANTHROPIC_API_KEY=your_anthropic_key_here
```

## Limitations

- **Focus on Compilation**: Tests focus on ensuring functions are callable, not on testing business logic
- **Mock Data**: Uses generic mock data which may not represent real-world usage
- **Complex Dependencies**: May struggle with very complex external dependencies
- **File Size**: Very large files may hit token limits (though chunking is implemented)

## Troubleshooting

### Common Issues

1. **Import Errors**: If tests fail due to import issues, check that all dependencies are installed and paths are correct.

2. **API Key Issues**: Ensure your `ANTHROPIC_API_KEY` is set in your environment or `.env` file.

3. **Path Problems**: The agent automatically handles path resolution, but complex import structures may need manual adjustment.

4. **Test Failures**: Some test failures are expected for functions that require specific runtime conditions. The agent focuses on compilation issues.

### Debug Mode

For debugging, you can examine the generated test files in the `auto-testing` directory to understand what tests were created.

## Contributing

To improve the Auto Tester Agent:

1. Modify the prompts in `auto_tester_agent.py` to improve test generation
2. Enhance the AST analysis to capture more code structures
3. Add support for additional testing frameworks
4. Improve error handling and reporting

## Files in This Directory

- `auto_tester_agent.py`: Main agent class with all functionality
- `run_auto_tester.py`: Helper script for easy usage
- `README.md`: This documentation file
- `test_*.py`: Generated test files (created automatically)

## License

This Auto Tester Agent is part of the main codebase and follows the same license terms. 