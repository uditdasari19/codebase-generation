import os
import subprocess
import tempfile
import shutil

# Fix PATH so prettier/eslint can be found even on Windows + PowerShell
os.environ["PATH"] += os.pathsep + os.path.expanduser(r"C:\Users\kumar\AppData\Roaming\npm")

from typing import Dict, Any, Tuple, Optional, List

##################
# Auto Linting Tool for Different Languages
##################

# Map of programming languages to linter commands and arguments
LINTERS = {
    "python": {
        "cmd": "black",
        "args": ["--quiet"],
        "fallback_cmd": "autopep8",
        "fallback_args": ["--aggressive", "--aggressive"],
        "syntax_check_cmd": "python",
        "syntax_check_args": ["-m", "pyflakes"]
    },
    "javascript": {
        "cmd": "prettier",
        "args": ["--write"],
        "fallback_cmd": "eslint",
        "fallback_args": ["--fix"],
        "syntax_check_cmd": "eslint",
        "syntax_check_args": ["--quiet"]
    },
    "typescript": {
        "cmd": "prettier",
        "args": ["--write"],
        "fallback_cmd": "eslint",
        "fallback_args": ["--fix"],
        "syntax_check_cmd": "tsc",
        "syntax_check_args": ["--noEmit"]
    },
    "java": {
        "cmd": "java",
        "args": ["-jar"],
        "fallback_cmd": None,
        "fallback_args": [],
        "syntax_check_cmd": "javac",
        "syntax_check_args": ["-Xlint"]
    },
    "c": {
        "cmd": "clang-format",
        "args": ["-i"],
        "fallback_cmd": "astyle",
        "fallback_args": [],
        "syntax_check_cmd": "gcc",
        "syntax_check_args": ["-fsyntax-only"]
    },
    "cpp": {
        "cmd": "clang-format",
        "args": ["-i"],
        "fallback_cmd": "astyle",
        "fallback_args": [],
        "syntax_check_cmd": "g++",
        "syntax_check_args": ["-fsyntax-only"]
    },
    "go": {
        "cmd": "gofmt",
        "args": ["-w"],
        "fallback_cmd": None,
        "fallback_args": [],
        "syntax_check_cmd": "go",
        "syntax_check_args": ["vet"]
    },
    "ruby": {
        "cmd": "rubocop",
        "args": ["--auto-correct"],
        "fallback_cmd": "standardrb",
        "fallback_args": ["--fix"],
        "syntax_check_cmd": "ruby",
        "syntax_check_args": ["-c"]
    },
    "rust": {
        "cmd": "rustfmt",
        "args": [],
        "fallback_cmd": None,
        "fallback_args": [],
        "syntax_check_cmd": "rustc",
        "syntax_check_args": ["--check"]
    },
    "html": {
        "cmd": "prettier",
        "args": ["--write"],
        "fallback_cmd": "html-beautify",
        "fallback_args": ["-r"],
        "syntax_check_cmd": "html-validate",
        "syntax_check_args": []
    },
    "css": {
        "cmd": "prettier",
        "args": ["--write"],
        "fallback_cmd": "stylelint",
        "fallback_args": ["--fix"],
        "syntax_check_cmd": "stylelint",
        "syntax_check_args": []
    },
    "php": {
    "cmd": "phpcbf",
    "args": [],
    "fallback_cmd": None,
    "fallback_args": [],
    "syntax_check_cmd": "php",
    "syntax_check_args": ["-l"]
    },
    "shell": {
        "cmd": "shfmt",
        "args": ["-w"],
        "fallback_cmd": "shellcheck",
        "fallback_args": [],
        "syntax_check_cmd": "shellcheck",
        "syntax_check_args": []
    },
    "yaml": {
        "cmd": "prettier",
        "args": ["--write"],
        "fallback_cmd": "yamllint",
        "fallback_args": [],
        "syntax_check_cmd": "yamllint",
        "syntax_check_args": []
    },
    "json": {
        "cmd": "prettier",
        "args": ["--write"],
        "fallback_cmd": "jq",
        "fallback_args": [".", "-M"],
        "syntax_check_cmd": "jq",
        "syntax_check_args": [".", "-M"]
    },
    "markdown": {
        "cmd": "prettier",
        "args": ["--write"],
        "fallback_cmd": "markdownlint",
        "fallback_args": ["--fix"],
        "syntax_check_cmd": "markdownlint",
        "syntax_check_args": []
    }
}

# Normalize language names
LANGUAGE_ALIASES = {
    "js": "javascript",
    "ts": "typescript",
    "jsx": "javascript",
    "tsx": "typescript",
    "py": "python",
    "rb": "ruby",
    "sh": "shell",
    "bash": "shell",
    "zsh": "shell",
    "yml": "yaml",
    "md": "markdown",
    "c++": "cpp",
    "cc": "cpp"
}

def is_command_available(cmd: str) -> bool:
    """Check if a command is available in the system PATH."""
    try:
        subprocess.check_call(
            ["which", cmd] if os.name != "nt" else ["where", cmd],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        return True
    except subprocess.CalledProcessError:
        return False

def normalize_language(language: str) -> str:
    """Normalize language name to a standard form."""
    language = language.lower().strip()
    return LANGUAGE_ALIASES.get(language, language)

def get_linter_config(language: str) -> Optional[Dict[str, Any]]:
    """Get linter configuration for a specific language."""
    language = normalize_language(language)
    return LINTERS.get(language)

def lint_file(filepath: str, language: str) -> Tuple[bool, str]:
    """
    Lint a file using the appropriate linter for its language.
    
    Args:
        filepath: Path to the file to lint
        language: Programming language of the file
        
    Returns:
        Tuple[bool, str]: (Success, Message)
    """
    if not os.path.exists(filepath):
        return False, f"File not found: {filepath}"
    
    language = normalize_language(language)
    linter_config = get_linter_config(language)
    
    if not linter_config:
        return False, f"No linter configured for language: {language}"
    
    # First check if the primary linter is available
    if is_command_available(linter_config["cmd"]):
        cmd = linter_config["cmd"]
        args = linter_config["args"]

        if language == "java" and "-jar" in args:
            jar_path = os.environ.get("GOOGLE_JAVA_FORMAT_JAR")
            if not jar_path or not os.path.exists(jar_path):
                return False, "Environment variable GOOGLE_JAVA_FORMAT_JAR not set or invalid"
            args = args + [jar_path, "--replace"]

    # Otherwise try the fallback
    elif linter_config["fallback_cmd"] and is_command_available(linter_config["fallback_cmd"]):
        cmd = linter_config["fallback_cmd"]
        args = linter_config["fallback_args"]
    # If no linter is available, run syntax check only
    elif is_command_available(linter_config["syntax_check_cmd"]):
        return run_syntax_check(filepath, linter_config)
    else:
        return False, f"Neither linter nor syntax checker available for {language}"
    if language == "php":
        syntax_success, syntax_message = run_syntax_check(filepath, linter_config)
        if not syntax_success:
            return False, syntax_message    

        resolved_phpcbf = shutil.which("phpcbf")
        if resolved_phpcbf:
            try:
                result = subprocess.run([resolved_phpcbf, filepath], capture_output=True, text=True, check=False)
                if result.returncode == 0:
                    return True, f"PHP file {filepath} linted with phpcbf"
                else:
                    return True, f"PHP syntax ok. phpcbf tried but not all issues fixed:\n{result.stdout}"
            except Exception as e:
                return True, f"PHP syntax ok. phpcbf failed with error: {str(e)}"
        else:
         return True, f"PHP syntax ok. phpcbf not found in PATH"

   
    
    # Create a temporary file to avoid modifying the original
    with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(filepath)[1]) as temp_file:
        temp_path = temp_file.name
    
    try:
        # Copy the original file content to the temporary file
        shutil.copyfile(filepath, temp_path)
        
        # Run the linter on the temporary file
        try:
           # command = [cmd] + args + [temp_path]
            resolved_cmd = shutil.which(cmd)
            if not resolved_cmd:
                return False, f"Error running linter {cmd}: Not found in system PATH"

            command = [resolved_cmd] + args + [temp_path]
            result = subprocess.run(
                command,
                capture_output=True,
                text=True,
                check=False
            )
            
            # Check if linter succeeded
            if result.returncode == 0:
                # Compare the linted file with the original
                with open(filepath, 'r') as original_file:
                    original_content = original_file.read()
                
                with open(temp_path, 'r') as linted_file:
                    linted_content = linted_file.read()
                
                if original_content != linted_content:
                    # Update the original file with the linted content
                    with open(filepath, 'w') as original_file:
                        original_file.write(linted_content)
                    return True, f"Linted file {filepath} with {cmd}"
                else:
                    return True, f"No changes needed for {filepath}"
            else:
                # If linter fails, try syntax check
                syntax_result = run_syntax_check(filepath, linter_config)
                if syntax_result[0]:
                    return True, f"Linting failed but syntax check passed: {filepath}"
                else:
                    return False, f"Linting failed: {result.stderr}"
        except Exception as e:
            return False, f"Error running linter {cmd}: {str(e)}"
    
    finally:
        # Clean up the temporary file
        if os.path.exists(temp_path):
            os.unlink(temp_path)

def run_syntax_check(filepath: str, linter_config: Dict[str, Any]) -> Tuple[bool, str]:
    """Run a syntax check on a file."""
    cmd = linter_config["syntax_check_cmd"]
    args = linter_config["syntax_check_args"]
    
    if not is_command_available(cmd):
        return False, f"Syntax checker {cmd} not available"
    
    try:
        command = [cmd] + args + [filepath]
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False
        )
        
        if result.returncode == 0:
            return True, f"Syntax check passed for {filepath}"
        else:
            return False, f"Syntax errors found: {result.stderr or result.stdout}"
    except Exception as e:
        return False, f"Error running syntax checker {cmd}: {str(e)}"

def auto_lint_file_from_dag(file_path: str, dag: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Automatically lint a file based on its entry in the DAG.
    
    Args:
        file_path: Path to the file to lint
        dag: The directed acyclic graph representing the codebase
        
    Returns:
        Tuple[bool, str]: (Success, Message)
    """
    try:
        # Find the file in the DAG to get its language
        if file_path in dag:
            file_info = dag[file_path].get("info")
            if file_info and hasattr(file_info, "programming_language"):
                language = file_info.programming_language
                return lint_file(file_path, language)
            else:
                return False, f"Programming language not found for {file_path} in DAG"
        else:
            # If file is not in DAG, try to infer language from extension
            ext = os.path.splitext(file_path)[1].lstrip('.')
            if ext in LANGUAGE_ALIASES or ext in LINTERS:
                language = ext
                return lint_file(file_path, language)
            else:
                return False, f"File {file_path} not found in DAG and language could not be inferred"
    except Exception as e:
        return False, f"Error auto-linting file {file_path}: {str(e)}"

def batch_lint_files(file_paths: List[str], dag: Dict[str, Any]) -> Dict[str, Tuple[bool, str]]:
    """
    Lint multiple files in batch mode.
    
    Args:
        file_paths: List of file paths to lint
        dag: The directed acyclic graph representing the codebase
        
    Returns:
        Dict[str, Tuple[bool, str]]: Map of file paths to (Success, Message) tuples
    """
    results = {}
    for file_path in file_paths:
        results[file_path] = auto_lint_file_from_dag(file_path, dag)
    return results