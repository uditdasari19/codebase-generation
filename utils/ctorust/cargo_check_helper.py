import subprocess
import logging
import os
from typing import Union, Dict
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def run_cargo_check(project_dir: str) -> Union[str, Dict[str, Union[str, list]]]:
    """
    Run 'cargo check' on the given Rust project directory with verbose output.

    Args:
        project_dir (str): Path to the Rust project directory (should contain Cargo.toml).

    Returns:
        Union[str, Dict[str, Union[str, list]]]: A dictionary containing:
            - 'status': 'success' or 'error'
            - 'return_code': The return code from cargo check
            - 'stdout': Standard output from cargo check
            - 'stderr': Standard error from cargo check
            - 'issues': List of issues if any, or 'no issues found'
            - 'command': The exact command that was run
    """
    abs_path = os.path.abspath(project_dir)
    if not os.path.exists(abs_path):
        logger.error(f"Project directory not found: {abs_path}")
        return {
            'status': 'error',
            'return_code': -1,
            'stdout': '',
            'stderr': f"Project directory not found: {abs_path}",
            'issues': [f"Project directory not found: {abs_path}"],
            'command': ''
        }
    
    if not os.path.exists(os.path.join(abs_path, "Cargo.toml")):
        logger.error(f"Cargo.toml not found in {abs_path}")
        return {
            'status': 'error',
            'return_code': -1,
            'stdout': '',
            'stderr': f"Cargo.toml not found in {abs_path}",
            'issues': [f"Cargo.toml not found in {abs_path}"],
            'command': ''
        }

    try:
        logger.info(f"Running cargo check on {abs_path}")
        command = ["cargo", "check", "--verbose"]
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
            'command': ' '.join(command)
        }

        if result.returncode == 0:
            if result.stderr.strip():
                logger.warning(f"cargo check warnings: {result.stderr.strip()}")
                response['issues'] = result.stderr.strip().splitlines()
            else:
                response['issues'] = "no issues found"
        else:
            logger.error(f"cargo check failed: {result.stderr.strip()}")
            response['issues'] = result.stderr.strip().splitlines() or ["cargo check failed"]

        return response

    except FileNotFoundError:
        error_msg = "cargo not found. Please ensure it's installed and in your PATH."
        logger.error(error_msg)
        return {
            'status': 'error',
            'return_code': -1,
            'stdout': '',
            'stderr': error_msg,
            'issues': [error_msg],
            'command': ' '.join(command)
        }
    except Exception as e:
        error_msg = f"Error running cargo check: {e}"
        logger.error(error_msg)
        return {
            'status': 'error',
            'return_code': -1,
            'stdout': '',
            'stderr': error_msg,
            'issues': [str(e)],
            'command': ' '.join(command)
        }

if __name__ == "__main__":
    result = run_cargo_check("tests/ctorust/rust_test")
    print("\nDetailed Results:")
    print(f"Status: {result['status']}")
    print(f"Return Code: {result['return_code']}")
    print(f"Command: {result['command']}")
    print("\nStandard Output:")
    print(result['stdout'])
    print("\nStandard Error:")
    print(result['stderr'])
    print("\nIssues:")
    print(result['issues'])