import logging
import os
import tempfile
import shutil
from typing import Dict, Any, Tuple, List, Optional
import difflib
import re
import sys
from pathlib import Path

# Add the project root to Python path
project_root = str(Path(__file__).resolve().parent.parent.parent)
if project_root not in sys.path:
    sys.path.append(project_root)

from models import count_tokens, call_37_sonnet, call_llm
from utils.cbdbg.lint_code import lint_file, normalize_language, get_linter_config

# Maximum number of intelligent linting attempts before falling back to auto-fix
MAX_LINT_ATTEMPTS = 1

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def detect_language_from_extension(file_path: str) -> Optional[str]:
    """
    Detect language from file extension.
    Returns normalized language string or None if not recognized.
    """
    _, ext = os.path.splitext(file_path)
    if ext:
        return normalize_language(ext.lstrip('.'))
    return None

def generate_diff(original_code: str, linted_code: str) -> List[Tuple[int, int, str]]:
    """
    Generate a list of diffs between original and linted code.
    
    Returns:
        List of tuples (start_line, end_line, new_code) representing each change.
    """
    original_lines = original_code.splitlines()
    linted_lines = linted_code.splitlines()
    
    # Generate unified diff
    diff = list(difflib.unified_diff(
        original_lines, 
        linted_lines, 
        n=0,  # No context lines
        lineterm=''
    ))
    
    # Skip the first two lines (header)
    if len(diff) > 2:
        diff = diff[2:]
    
    # Extract changed regions
    changes = []
    current_change = None
    
    for line in diff:
        # Parse chunk header (like @@ -1,7 +1,7 @@)
        if line.startswith('@@'):
            # If we have a pending change, add it to the list
            if current_change:
                changes.append(current_change)
                current_change = None
            
            # Parse line numbers
            match = re.match(r'^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@', line)
            if match:
                start_line = int(match.group(1))
                current_change = (start_line, start_line, [])
        
        # Handle actual content
        elif line.startswith('-'):
            # Line removals increase the end_line
            if current_change:
                current_change = (current_change[0], current_change[1] + 1, current_change[2])
        elif line.startswith('+'):
            # Line additions add content to the change
            if current_change:
                current_change[2].append(line[1:])  # Remove the '+' prefix

    # Add the final change if there is one
    if current_change:
        changes.append(current_change)
    
    # Convert the lists of lines to strings
    result = []
    for start, end, lines in changes:
        result.append((start, end, '\n'.join(lines)))
    
    return result

def fix_syntax_error(file_path: str, code: str, error_info: Dict[str, Any], language: str) -> Optional[str]:
    """
    Fix syntax errors in code.
    
    Args:
        file_path: Path to the file with syntax errors
        code: Original code content
        error_info: Dictionary with error information (line, column, message)
        language: Programming language of the file
        
    Returns:
        Fixed code if successful, None if not
    """
    code_lines = code.splitlines()
    error_line = error_info.get("line", 0)
    logging.info(f"Code Lines: {code_lines} , Error line: {error_line}")
    
    # Find error context (the line with error and surrounding lines)
    context_lines = []
    line_numbers = []
    
    # Get 10 lines before the error if available
    start_idx = max(0, error_line - 11)
    end_idx = min(len(code_lines), error_line + 10)
    
    for i in range(start_idx, end_idx):
        line_num = i + 1  # 1-based line numbering
        line_content = code_lines[i] if i < len(code_lines) else ""
        
        # Highlight the error line
        if line_num == error_line:
            context_lines.append(f"{line_num:4d} | {line_content} <-- SYNTAX ERROR")
        else:
            context_lines.append(f"{line_num:4d} | {line_content}")
        
        line_numbers.append(line_num)
    
    # Create the prompt for o3-mini
    syntax_error_message = error_info.get("message", "Unknown syntax error")
    error_column = error_info.get("column", 0)
    
    # Join the context lines into a single string
    context_text = ""
    for line in context_lines:
        context_text += line + "\n"
    
    prompt = f"""
# SYNTAX ERROR ANALYSIS AND FIX

## File Information
- Path: {file_path}
- Language: {language}

## Syntax Error Detected
- Line: {error_line}
- Column: {error_column}
- Error: {syntax_error_message}

## Code Context
The relevant section of code with context is shown below.
Line numbers correspond to the actual file (sections may be omitted).
The line marked with '<-- SYNTAX ERROR' is where the syntax error occurred.

```
{context_text}
```

## Full File
Here is the full file content for complete context:

```
{code}
```
"""
    
    # System prompt for o3-mini
    developer_prompt = """
You are a syntax error correction assistant. You've been given code with a syntax error.

Your task:
1. Identify the exact syntax issue based on the error message and line/column information
2. Provide a fixed version of the ENTIRE file that corrects the syntax error
3. Ensure your fix maintains the original functionality and intent of the code
4. Keep stylistic changes to a minimum - focus only on fixing the syntax error
5. Your fixes should not cause significant overhauls, i.e., causing a file that imports this file to break
IMPORTANT: Your entire response must contain ONLY the complete fixed code. 
Do not include explanations, comments, or anything else outside the code itself.

DO NOT deviate from these instructions or you could break the code, and do NOT overedesign the code, just
do what's needed for what's asked.
"""
    
    # Call o3-mini to fix the syntax
    try:
        logging.info(f"Calling o3-mini to fix syntax")
        fixed_code = call_llm(developer_prompt, prompt, reasoning_effort="high")
        if fixed_code:
            logging.info(f"Fixed code: {fixed_code}")
            return fixed_code.strip()
        return None
    except Exception as e:  
        logging.error(f"Error using o3-mini to fix syntax: {str(e)}")
        return None

def extract_code_context(code: str, linty_lines: List[Tuple[int, int, str]], max_tokens: int = 5000) -> Tuple[str, List[int]]:
    """
    Extract context around the linty lines for the LLM.
    
    Args:
        code: The full file content
        linty_lines: List of (start_line, end_line, new_code) representing lint changes
        max_tokens: Maximum number of tokens for context before/after
    
    Returns:
        Tuple of (formatted_context, line_numbers) with line numbers indicating 
        original positions in the file
    """
    code_lines = code.splitlines()
    
    # Create a set of all line numbers that need linting
    lint_line_numbers = set()
    for start, end, _ in linty_lines:
        for i in range(start, end + 1):
            lint_line_numbers.add(i)
    
    # Calculate min and max line numbers
    min_line = min(lint_line_numbers) if lint_line_numbers else 0
    max_line = max(lint_line_numbers) if lint_line_numbers else 0
    
    # Extract context before the first lint line
    context_before = []
    remaining_tokens = max_tokens
    
    for i in range(min_line - 1, 0, -1):
        if i <= 0 or i > len(code_lines):
            break
            
        line = code_lines[i-1]  # -1 because code_lines is 0-indexed
        tokens_in_line = count_tokens(line)
        
        if tokens_in_line <= remaining_tokens:
            context_before.insert(0, (i, line))
            remaining_tokens -= tokens_in_line
        else:
            break
    
    # Extract context after the last lint line
    context_after = []
    remaining_tokens = max_tokens
    
    for i in range(max_line + 1, len(code_lines) + 1):
        if i <= 0 or i > len(code_lines):
            break
            
        line = code_lines[i-1]  # -1 because code_lines is 0-indexed
        tokens_in_line = count_tokens(line)
        
        if tokens_in_line <= remaining_tokens:
            context_after.append((i, line))
            remaining_tokens -= tokens_in_line
        else:
            break
    
    # Extract linty lines
    linty_context = []
    for i in range(min_line, max_line + 1):
        if i <= 0 or i > len(code_lines):
            continue
            
        line = code_lines[i-1]  # -1 because code_lines is 0-indexed
        linty_context.append((i, line))
    
    # Combine all contexts
    all_context = context_before + linty_context + context_after
    all_context.sort(key=lambda x: x[0])  # Sort by line number
    
    # Format the context with line numbers
    formatted_lines = []
    line_numbers = []
    
    for i, (line_num, line) in enumerate(all_context):
        line_prefix = f"{line_num:4d} | "
        
        # Highlight linty lines
        if line_num in lint_line_numbers:
            formatted_lines.append(f"{line_prefix}{line} <-- LINT ISSUE")
        else:
            formatted_lines.append(f"{line_prefix}{line}")
        
        line_numbers.append(line_num)
    
    return '\n'.join(formatted_lines), line_numbers

def create_lint_prompt(file_path: str, language: str, linty_lines: List[Tuple[int, int, str]], 
                      code_extract: str, code_info: Dict[str, Any], 
                      codebase_info: Dict[str, Any]) -> str:
    """
    Create a prompt for the model to evaluate the lint suggestions.
    
    Args:
        file_path: Path to the file being linted
        language: Programming language of the file
        linty_lines: List of line changes from the linter
        code_extract: Formatted code extract with context
        code_info: Information about the file from the DAG
        codebase_info: Information about the codebase structure
    
    Returns:
        Formatted prompt for the model
    """
    prompt = f"""
# LINTING EVALUATION

## File Information
- Path: {file_path}
- Language: {language}

## Linting Issues Detected

The linter detected the following issues that need fixing:

"""
    
    for i, (start, end, fix) in enumerate(linty_lines):
        if start == end:
            prompt += f"### Issue {i+1}: Line {start}\n"
        else:
            prompt += f"### Issue {i+1}: Lines {start}-{end}\n"
        
        prompt += "Proposed fix:\n```\n" + fix + "\n```\n\n"
    
    prompt += "## Code Context\n"
    prompt += "The relevant section of code with context is shown below.\n"
    prompt += "Line numbers correspond to the actual file (sections may be omitted).\n"
    prompt += "Lines marked with '<-- LINT ISSUE' are the ones with linting issues.\n\n"
    prompt += "```\n" + code_extract + "\n```\n\n"
    
    prompt += "## File Information\n"
    if code_info:
        prompt += f"File description: {code_info.get('description', 'Not available')}\n"
        prompt += f"Dependencies: {', '.join(code_info.get('dependencies', []))}\n\n"
    
    prompt += "## Codebase Structure\n"
    if codebase_info:
        prompt += "This file exists within the following structure:\n"
        # Format a simplified version of the codebase structure
        structure_str = str(codebase_info).replace("{", "").replace("}", "").replace("'", "")[:1000]
        prompt += structure_str + "...\n"
    
    return prompt

def apply_lint_fix(file_path: str, changes: List[Tuple[int, int, str]]) -> bool:
    """
    Apply linting changes to a file.
    
    Args:
        file_path: Path to the file to modify
        changes: List of (start_line, end_line, new_code) tuples
    
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        # Read the current file content
        with open(file_path, 'r') as f:
            lines = f.readlines()
        
        # Apply changes from bottom to top to avoid line number shifting
        sorted_changes = sorted(changes, key=lambda x: x[0], reverse=True)
        
        for start, end, new_code in sorted_changes:
            # Convert to 0-based indexing
            zero_start = start - 1
            zero_end = end - 1
            
            # Convert new code to list of lines with newlines
            new_lines = [line + '\n' for line in new_code.split('\n')]
            if new_lines and not new_lines[-1].endswith('\n'):
                new_lines[-1] += '\n'
            
            # Replace the range in the file
            lines[zero_start:zero_end+1] = new_lines
        
        # Write back to the file
        with open(file_path, 'w') as f:
            f.writelines(lines)
        
        return True
    except Exception as e:
        print(f"Error applying lint fix: {str(e)}")
        return False

def parse_g_response(response: str) -> Tuple[str, Optional[List[Tuple[int, int, str]]]]:
    """
    Parse the response from o3-mini for linting decisions.
    
    Returns:
        Tuple of (decision, changes) where:
            - decision is "Y" to accept linter changes or "N" to use o3-mini's changes
            - changes is a list of (start_line, end_line, new_code) tuples or None
    """
    # Check if the response starts with "Y"
    if response.strip().startswith("Y"):
        return "Y", None
    
    # Extract N followed by line numbers and code
    lines = response.strip().split('\n')
    if not lines[0].startswith("N"):
        # Invalid format, default to Y
        return "Y", None
    
    # Parse line range from the first line
    match = re.match(r'N\s+(\d+)-(\d+)', lines[0])
    if not match:
        return "Y", None
    
    start_line = int(match.group(1))
    end_line = int(match.group(2))
    
    # Extract code (skip first line which contains the line range)
    code_lines = lines[2:]  # Skip the line range and the blank line
    
    # Filter out any lines that look like control markers
    # This prevents the N/Y markers from appearing in the final output
    filtered_code_lines = []
    for line in code_lines:
        # Skip lines that are just "Y" or start with "N" followed by numbers and hyphens
        if line.strip() == "Y" or re.match(r'^N\s+\d+-\d+', line.strip()):
            continue
        filtered_code_lines.append(line)
    
    new_code = '\n'.join(filtered_code_lines)
    
    return "N", [(start_line, end_line, new_code)]

def intelligent_lint_file(file_path: str, language: str, dag: Optional[Dict[str, Any]] = None, 
                         codebase_structure: Optional[Dict[str, Any]] = None, base_dir: Optional[str] = None) -> Tuple[bool, str]:
    """
    Perform intelligent linting on a file using o3-mini 3.7 Sonnet to evaluate linting suggestions.
    
    Args:
        file_path: Path to the file to lint
        language: Programming language of the file
        dag: Optional DAG structure with file info
        codebase_structure: Optional codebase structure info
    
    Returns:
        Tuple of (success, message)
    """
    file_path = os.path.join(base_dir, file_path) if base_dir else file_path
    print(f"Linting file: {file_path}")
    if not os.path.exists(file_path):
        logging.error(f"File not found: {file_path}")
        return False, f"File not found: {file_path}"
    
    # If language is not provided, try to detect it
    if not language:
        language = detect_language_from_extension(file_path)
        logging.info(f"Detected language: {language}")
        if not language:
            return False, f"Could not detect language for {file_path}"
    
    # Get linter configuration
    linter_config = get_linter_config(language)
    if not linter_config:
        logging.error(f"No linter configured for language: {language}")
        return False, f"No linter configured for language: {language}"
    
    # Read the original file content
    with open(file_path, 'r') as f:
        original_content = f.read()
    
    # Create a temporary file for linting
    with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file_path)[1]) as temp_file:
        temp_path = temp_file.name
    print(f"Temp path: {temp_path}")
    try:
        # Copy the original content to the temp file
        logging.info(f"Copying original content to temp file: {temp_path}")
        shutil.copyfile(file_path, temp_path)
        
        # Run the linter on the temp file (standard linting)
        lint_success, lint_message = lint_file(temp_path, language)
        logging.info(f"Linter success: {lint_success} , Linter message: {lint_message}")
        
        if not lint_success:
            logging.error(f"Linter failed: {lint_message}")
            # Try to fix any linting error with AI
            print(f"Linting error detected: {lint_message}")
            error_info = {"message": lint_message}
            fixed_content = fix_syntax_error(file_path, original_content, error_info, language)
            if fixed_content:
                # Write the fixed content to the file
                with open(file_path, 'w') as f:
                    f.write(fixed_content)
                # Try linting again with the fixed content
                with open(temp_path, 'w') as f:
                    f.write(fixed_content)
                lint_success, lint_message = lint_file(temp_path, language)
                if lint_success:
                    with open(temp_path, 'r') as f:
                        linted_content = f.read()
                    if fixed_content == linted_content:
                        os.unlink(temp_path)
                        return True, f"Fixed lint error and linted file {file_path}"
                else:
                    os.unlink(temp_path)
                    return False, f"Fixed lint error but linting still failed: {lint_message}"
            else:
                os.unlink(temp_path)
                return False, f"Could not fix lint error: {lint_message}"
        
        # Compare the linted file with the original
        with open(temp_path, 'r') as f:
            linted_content = f.read()
        
        # If no changes were made, we're done
        if original_content == linted_content:
            os.unlink(temp_path)
            return True, "No lint issues found"
        
        # Generate diff between original and linted code
        lint_changes = generate_diff(original_content, linted_content)
        logging.info(f"Lint changes: {lint_changes}")
        
        if not lint_changes:
            # No meaningful changes found in diff, just apply linter's changes
            shutil.copyfile(temp_path, file_path)
            os.unlink(temp_path)
            return True, f"Linted file {file_path} with {linter_config['cmd']}"
        
        # Apply linter's changes directly
        print(f"Found {len(lint_changes)} linting issues - applying linter's changes directly")
        shutil.copyfile(temp_path, file_path)
        os.unlink(temp_path)
        return True, f"Linted file {file_path} with {linter_config['cmd']}"
    
    except Exception as e:
        # Clean up and return error
        if os.path.exists(temp_path):
            os.unlink(temp_path)
        return False, f"Error during intelligent linting: {str(e)}"

def intelligent_lint_file_from_dag(file_path: str, dag: Dict[str, Any], 
                                 codebase_structure: Optional[Dict[str, Any]] = None, base_dir: Optional[str] = None) -> Tuple[bool, str]:
    """
    Lint a file intelligently based on information from the DAG.
    
    Args:
        file_path: Path to the file to lint
        dag: The directed acyclic graph representing the codebase
        codebase_structure: Optional codebase structure information
    
    Returns:
        Tuple of (success, message)
    """
    

    try:
        # Find the file in the DAG to get its language
     
        if file_path in dag:
            print("File found in DAG")
            file_info = dag[file_path].get("info")
            
            if file_info and hasattr(file_info, "programming_language"):
                print("Programming language found in DAG")
                language = file_info.programming_language
                print(language)
                return intelligent_lint_file(file_path, language, dag, codebase_structure, base_dir)
            else:
                return False, f"Programming language not found for {file_path} in DAG"
        else:
            # If file is not in DAG, try to infer language from extension
            language = detect_language_from_extension(file_path)
            if language:
                return intelligent_lint_file(file_path, language, dag, codebase_structure)
            else:
                return False, f"File {file_path} not found in DAG and language could not be inferred"
    except Exception as e:
        return False, f"Error intelligently linting file {file_path}: {str(e)}"

def on_file_created_or_edited(file_path: str, dag: Dict[str, Any], 
                           codebase_structure: Optional[Dict[str, Any]] = None,base_dir: Optional[str] = None) -> Tuple[bool, str]:
    """
    Hook to be called when a file is created or edited.
    Performs intelligent linting automatically.
    
    Args:
        file_path: Path to the file that was created or edited
        dag: The directed acyclic graph representing the codebase
        codebase_structure: Optional codebase structure information
    
    Returns:
        Tuple of (success, message)
    """
    return intelligent_lint_file_from_dag(file_path, dag, codebase_structure, base_dir)

def lint_unsaved_code(code: str, language: str) -> Tuple[bool, str]:
    """
    Lint unsaved code using intelligent linting by saving the code to a temporary file and then linting it.
    
    Args:
        code: The unsaved code to lint
        language: The language of the code
    
    Returns:
        linted_code: The linted code
    """
    temp_path = None  # Ensure temp_path is defined for cleanup
    try:
        file_path = "temp_file.rs"
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file_path)[1]) as temp_file:
            temp_path = temp_file.name
            with open(temp_path, 'w') as f:
                f.write(code)
        lint_success, lint_message = intelligent_lint_file(temp_path, language, None, None, None)
        if lint_success:
            with open(temp_path, 'r') as f:
                linted_code = f.read()
            return linted_code
        else:
            return None
    except Exception as e:
        print("Error linting unsaved code: ", e)
        return None
    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)
    
    


if __name__ == "__main__":
    # Test the intelligent_lint_file function
    test_file_path = "tests/ctorust/test_topological_sort.rs"
    test_language = "rust"
    test_dag = {}
    test_codebase_structure = {}
    # test_result = intelligent_lint_file(test_file_path, test_language, test_dag, test_codebase_structure)
    test_result = lint_unsaved_code("""
    fn main(){
        println!("Hello, world!");
    }
    """, "rust")
    print("Test result: ", test_result)

# print("Hello")
# from cbimport import importcb
# base_dir = "/mnt/c/codebase-generation/tests/test_codebase"
# result = importcb(source = base_dir, decisive_mode=True)
# dag = result.get("dag")
# structure = result.get("structure")
# print("DAG::::::")
# print(dag)
# path = "utilities/random.py"
# test_result = intelligent_lint_file_from_dag(path, dag, structure, base_dir)
# print(test_result)
