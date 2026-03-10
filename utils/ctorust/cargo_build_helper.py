import subprocess
import logging
import os
from typing import Union, Dict, List

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def run_cargo_build(project_dir: str) -> Dict[str, Union[str, int, List[str]]]:
    """
    Run 'cargo build' on the given Rust project directory.

    Args:
        project_dir (str): Path to the Rust project directory (should contain Cargo.toml).

    Returns:
        Dict containing:
            - 'status': 'success' or 'error'
            - 'return_code': The return code from cargo build
            - 'stdout': Standard output from cargo build
            - 'stderr': Standard error from cargo build
            - 'command': The exact command that was run
            - 'warnings': List of warnings
            - 'errors': List of errors
    """
    abs_path = os.path.abspath(project_dir)
    if not os.path.exists(abs_path):
        logger.error(f"Project directory not found: {abs_path}")
        return {
            'status': 'error',
            'return_code': -1,
            'stdout': '',
            'stderr': f"Project directory not found: {abs_path}",
            'command': '',
            'warnings': [],
            'errors': [f"Project directory not found: {abs_path}"]
        }
    if not os.path.exists(os.path.join(abs_path, "Cargo.toml")):
        logger.error(f"Cargo.toml not found in {abs_path}")
        return {
            'status': 'error',
            'return_code': -1,
            'stdout': '',
            'stderr': f"Cargo.toml not found in {abs_path}",
            'command': '',
            'warnings': [],
            'errors': [f"Cargo.toml not found in {abs_path}"]
        }
    try:
        command = ["cargo", "build"]
        logger.info(f"Running command: {' '.join(command)}")
        result = subprocess.run(
            command,
            cwd=abs_path,
            capture_output=True,
            text=True
        )
        logger.info(f"Command executed: {' '.join(command)}")
        logger.info(f"Return code: {result.returncode}")
        logger.info(f"stdout: {result.stdout}")
        logger.info(f"stderr: {result.stderr}")
        response = {
            'status': 'success' if result.returncode == 0 else 'error',
            'return_code': result.returncode,
            'stdout': result.stdout,
            'stderr': result.stderr,
            'command': ' '.join(command),
            'warnings': [],
            'errors': []
        }
        # Parse warnings and errors
        for line in result.stdout.splitlines() + result.stderr.splitlines():
            if 'warning:' in line.lower():
                response['warnings'].append(line)
            elif 'error:' in line.lower():
                response['errors'].append(line)
        return response
    except FileNotFoundError:
        error_msg = "cargo not found. Please ensure it's installed and in your PATH."
        logger.error(error_msg)
        return {
            'status': 'error',
            'return_code': -1,
            'stdout': '',
            'stderr': error_msg,
            'command': ' '.join(command),
            'warnings': [],
            'errors': [error_msg]
        }
    except Exception as e:
        error_msg = f"Error running cargo build: {e}"
        logger.error(error_msg)
        return {
            'status': 'error',
            'return_code': -1,
            'stdout': '',
            'stderr': error_msg,
            'command': ' '.join(command),
            'warnings': [],
            'errors': [str(e)]
        }

if __name__ == "__main__":
    result = run_cargo_build("tests/ctorust/build_test")
    print("\nDetailed Results:")
    print(f"Status: {result['status']}")
    print(f"Return Code: {result['return_code']}")
    print(f"Command: {result['command']}")
    print("\nWarnings:")
    for warning in result['warnings']:
        print(f"- {warning}")
    print("\nErrors:")
    for error in result['errors']:
        print(f"- {error}")
    print("\nStdout:\n" + result['stdout'])
    print("\nStderr:\n" + result['stderr']) 