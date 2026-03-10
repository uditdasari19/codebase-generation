import subprocess
import logging
import os
from typing import Union, Dict
import sys

# Add the project root to the Python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.append(project_root)

from utils.terminal_use.terminal_use_agent import execute_nl_command

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def is_cargo_tarpaulin_installed() -> bool:
    """
    Check if cargo-tarpaulin is installed by running 'cargo tarpaulin --version'.
    Returns True if installed, False otherwise.
    """
    try:
        result = subprocess.run(
            ["cargo", "tarpaulin", "--version"],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.CalledProcessError):
        return False


def run_cargo_tarpaulin(project_dir: str) -> Union[str, Dict[str, Union[str, list, float]]]:
    """
    Run 'cargo tarpaulin' on the given Rust project directory to generate code coverage report.

    Args:
        project_dir (str): Path to the Rust project directory (should contain Cargo.toml).

    Returns:
        Union[str, Dict[str, Union[str, list, float]]]: A dictionary containing:
            - 'status': 'success' or 'error'
            - 'return_code': The return code from cargo tarpaulin
            - 'stdout': Standard output from cargo tarpaulin
            - 'stderr': Standard error from cargo tarpaulin
            - 'command': The exact command that was run
            - 'coverage_percentage': The overall coverage percentage
            - 'issues': List of issues if any, or 'no issues found'
            - 'warnings': List of warnings found
            - 'errors': List of errors found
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
            'coverage_percentage': 0.0,
            'issues': [f"Project directory not found: {abs_path}"],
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
            'coverage_percentage': 0.0,
            'issues': [f"Cargo.toml not found in {abs_path}"],
            'warnings': [],
            'errors': [f"Cargo.toml not found in {abs_path}"]
        }

    logger.info(f"Running cargo tarpaulin on {abs_path}")
    # Check if cargo-tarpaulin is installed
    if not is_cargo_tarpaulin_installed():
        logger.warning("cargo-tarpaulin not found. Attempting to install...")
        # Try to install cargo-tarpaulin using terminal_use_agent
        install_result = execute_nl_command("cargo install cargo-tarpaulin", verbose=True)
        
        if not install_result.get("execution_successful", False):
            logger.error("Failed to install cargo-tarpaulin. Please install it manually with: cargo install cargo-tarpaulin")
            return {
                'status': 'error',
                'return_code': -1,
                'stdout': '',
                'stderr': "cargo tarpaulin not found and installation failed",
                'command': '',
                'coverage_percentage': 0.0,
                'issues': ["cargo tarpaulin not found and installation failed"],
                'warnings': [],
                'errors': ["cargo tarpaulin not found and installation failed"]
            }
        
        # Verify installation after attempting to install
        if not is_cargo_tarpaulin_installed():
            logger.error("cargo-tarpaulin installation appears to have failed. Please install it manually with: cargo install cargo-tarpaulin")
            return {
                'status': 'error',
                'return_code': -1,
                'stdout': '',
                'stderr': "cargo tarpaulin not found and installation failed",
                'command': '',
                'coverage_percentage': 0.0,
                'issues': ["cargo tarpaulin not found and installation failed"],
                'warnings': [],
                'errors': ["cargo tarpaulin not found and installation failed"]
            }
        
        logger.info("Successfully installed cargo-tarpaulin. Proceeding with coverage analysis...")

    try:
        command = ["cargo", "tarpaulin", "--out", "Html", "--out", "Xml", "--verbose"]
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
            'coverage_percentage': 0.0,
            'warnings': [],
            'errors': []
        }

        # Parse output to extract coverage percentage and separate warnings/errors
        output_lines = result.stdout.strip().splitlines()
        for line in output_lines:
            if 'warning:' in line.lower():
                response['warnings'].append(line)
            elif 'error:' in line.lower():
                response['errors'].append(line)
            elif '%' in line and 'coverage' in line.lower():
                try:
                    # Extract percentage from line like "Coverage: 85.71%"
                    percentage_str = line.split('%')[0].split()[-1]
                    response['coverage_percentage'] = float(percentage_str)
                except (ValueError, IndexError):
                    pass

        if result.returncode == 0:
            if result.stderr.strip():
                logger.warning(f"cargo tarpaulin warnings: {result.stderr.strip()}")
                response['issues'] = response['warnings']
            else:
                response['issues'] = "no issues found"
        else:
            logger.error(f"cargo tarpaulin failed: {result.stderr.strip()}")
            response['issues'] = response['errors'] or ["cargo tarpaulin failed"]

        return response

    except Exception as e:
        error_msg = f"Error running cargo tarpaulin: {e}"
        logger.error(error_msg)
        return {
            'status': 'error',
            'return_code': -1,
            'stdout': '',
            'stderr': error_msg,
            'command': ' '.join(command),
            'coverage_percentage': 0.0,
            'issues': [str(e)],
            'warnings': [],
            'errors': [str(e)]
        }

if __name__ == "__main__":
    result = run_cargo_tarpaulin("tests/ctorust/tarpaulin_test")
    print("\nDetailed Results:")
    print(f"Status: {result['status']}")
    print(f"Return Code: {result['return_code']}")
    print(f"Command: {result['command']}")
    print(f"Coverage Percentage: {result['coverage_percentage']}%")
    print("\nStandard Output:")
    print(result['stdout'])
    print("\nStandard Error:")
    print(result['stderr'])
    print("\nWarnings:")
    for warning in result['warnings']:
        print(f"- {warning}")
    print("\nErrors:")
    for error in result['errors']:
        print(f"- {error}")
    print("\nAll Issues:")
    print(result['issues'])