import subprocess
import logging
import os
from typing import Union

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def run_cargo_bench(project_dir: str) -> dict:
    """
    Run 'cargo bench' on the given Rust project directory.

    Args:
        project_dir (str): Path to the Rust project directory (should contain Cargo.toml).

    Returns:
        dict: Contains 'stdout', 'stderr', and 'returncode' from cargo bench.
    """
    abs_path = os.path.abspath(project_dir)
    if not os.path.exists(abs_path):
        logger.error(f"Project directory not found: {abs_path}")
        return {
            "stdout": "",
            "stderr": f"Project directory not found: {abs_path}",
            "returncode": -1
        }
    if not os.path.exists(os.path.join(abs_path, "Cargo.toml")):
        logger.error(f"Cargo.toml not found in {abs_path}")
        return {
            "stdout": "",
            "stderr": f"Cargo.toml not found in {abs_path}",
            "returncode": -1
        }

    try:
        logger.info(f"Running cargo bench on {abs_path}")
        result = subprocess.run([
            "cargo", "bench"
        ], cwd=abs_path, capture_output=True, text=True)
        logger.info(f"cargo bench result: {result.returncode}, error: {result.stderr.strip()}, output: {result.stdout.strip()}")
        return {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode
        }
    except FileNotFoundError:
        logger.error("cargo not found. Please ensure it's installed and in your PATH.")
        return {
            "stdout": "",
            "stderr": "cargo not found",
            "returncode": -1
        }
    except Exception as e:
        logger.error(f"Error running cargo bench: {e}")
        return {
            "stdout": "",
            "stderr": str(e),
            "returncode": -1
        }

# print(run_cargo_bench("tests/ctorust/rust/"))

if __name__ == "__main__":
    # Test with our bench_test project
    print("Testing run_cargo_bench with bench_test project:")
    result = run_cargo_bench("bench_test")
    print(result)
    
    # Test with an invalid directory
    print("\nTesting run_cargo_bench with an invalid directory:")
    print(run_cargo_bench("/nonexistent/path"))