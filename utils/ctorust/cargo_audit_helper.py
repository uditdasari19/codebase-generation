import subprocess
import logging
import os
from typing import Union
import sys

# Add the project root to the Python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.append(project_root)

from utils.terminal_use.terminal_use_agent import execute_nl_command

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def is_cargo_audit_installed() -> bool:
    """
    Check if cargo-audit is installed by running 'cargo audit --version'.
    Returns True if installed, False otherwise.
    """
    try:
        result = subprocess.run(
            ["cargo", "audit", "--version"],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.CalledProcessError):
        return False


def run_cargo_audit(project_dir: str) -> Union[str, list]:
    """
    Run 'cargo audit' on the given Rust project directory.

    Args:
        project_dir (str): Path to the Rust project directory (should contain Cargo.toml).

    Returns:
        str or list: 'no issues found' if audit passes, else list of issues/warnings/errors.
    """
    abs_path = os.path.abspath(project_dir)
    if not os.path.exists(abs_path):
        logger.error(f"Project directory not found: {abs_path}")
        return f"Project directory not found: {abs_path}"
    if not os.path.exists(os.path.join(abs_path, "Cargo.toml")):
        logger.error(f"Cargo.toml not found in {abs_path}")
        return f"Cargo.toml not found in {abs_path}"

    # Check if cargo-audit is installed
    if not is_cargo_audit_installed():
        logger.warning("cargo-audit not found. Attempting to install...")
        # Try to install cargo-audit using terminal_use_agent
        install_result = execute_nl_command("cargo install cargo-audit", verbose=True)
        
        if not install_result.get("execution_successful", False):
            logger.error("Failed to install cargo-audit. Please install it manually with: cargo install cargo-audit")
            return ["cargo audit not found and installation failed"]
        
        # Verify installation after attempting to install
        if not is_cargo_audit_installed():
            logger.error("cargo-audit installation appears to have failed. Please install it manually with: cargo install cargo-audit")
            return ["cargo audit not found and installation failed"]
        
        logger.info("Successfully installed cargo-audit. Proceeding with audit...")

    try:
        logger.info(f"Running cargo audit on {abs_path}")
        result = subprocess.run([
            "cargo", "audit"
        ], cwd=abs_path, capture_output=True, text=True)
        return f"cargo audit result: {result.returncode}, error: {result.stderr.strip()}, output: {result.stdout.strip()}"
    except Exception as e:
        logger.error(f"Error running cargo audit: {e}")
        return [str(e)]
    
if __name__ == "__main__":
    print("Testing cargo audit on a project with known vulnerabilities...")
    result = run_cargo_audit("vulnerable_test_project")
    print(f"Audit result: {result}")