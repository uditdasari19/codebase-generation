import subprocess
import logging
import os
from typing import Union, Dict, List

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def run_cargo_test(project_dir: str) -> Dict[str, Union[str, int, List[str], Dict[str, List[str]]]]:
    """
    Run 'cargo test' on the given Rust project directory.

    Args:
        project_dir (str): Path to the Rust project directory (should contain Cargo.toml).

    Returns:
        Dict containing:
            - 'status': 'success' or 'error'
            - 'return_code': The return code from cargo test
            - 'stdout': Standard output from cargo test
            - 'stderr': Standard error from cargo test
            - 'command': The exact command that was run
            - 'test_results': Dictionary containing:
                - 'passed': List of passed test names
                - 'failed': List of failed test names with details
                - 'ignored': List of ignored test names
                - 'measured': List of measured test names
            - 'summary': Dictionary containing:
                - 'total': Total number of tests
                - 'passed': Number of passed tests
                - 'failed': Number of failed tests
                - 'ignored': Number of ignored tests
                - 'measured': Number of measured tests
            - 'failures': List of failure messages with assertion details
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
            'test_results': {'passed': [], 'failed': [], 'ignored': [], 'measured': []},
            'summary': {'total': 0, 'passed': 0, 'failed': 0, 'ignored': 0, 'measured': 0},
            'failures': [f"Project directory not found: {abs_path}"],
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
            'test_results': {'passed': [], 'failed': [], 'ignored': [], 'measured': []},
            'summary': {'total': 0, 'passed': 0, 'failed': 0, 'ignored': 0, 'measured': 0},
            'failures': [f"Cargo.toml not found in {abs_path}"],
            'warnings': [],
            'errors': [f"Cargo.toml not found in {abs_path}"]
        }

    try:
        command = ["cargo", "test", "--", "--nocapture"]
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
            'test_results': {
                'passed': [],
                'failed': [],
                'ignored': [],
                'measured': []
            },
            'summary': {
                'total': 0,
                'passed': 0,
                'failed': 0,
                'ignored': 0,
                'measured': 0
            },
            'failures': [],
            'warnings': [],
            'errors': []
        }

        # Parse test results
        current_test = None
        in_failure = False
        failure_output = []
        assertion_details = {}

        # First parse stdout for test results
        for line in result.stdout.splitlines():
            # Parse test results
            if line.startswith('test '):
                parts = line.split()
                if len(parts) >= 3:
                    test_name = parts[1]
                    status = parts[2]
                    if status == '...':
                        current_test = test_name
                        if len(parts) >= 4:
                            status = parts[3]
                            if status == 'ok':
                                response['test_results']['passed'].append(test_name)
                                response['summary']['passed'] += 1
                            elif status == 'FAILED':
                                response['test_results']['failed'].append(test_name)
                                response['summary']['failed'] += 1
                            elif status == 'ignored':
                                response['test_results']['ignored'].append(test_name)
                                response['summary']['ignored'] += 1
                            elif status == 'measured':
                                response['test_results']['measured'].append(test_name)
                                response['summary']['measured'] += 1

        # Then parse stderr for failure details
        in_failure = False
        failure_output = []
        assertion_details = {}
        for line in result.stderr.splitlines():
            if line.startswith('thread '):
                in_failure = True
                failure_output = [line]
                assertion_details = {}
            elif in_failure and line.startswith('assertion `'):
                assertion_details['assertion'] = line.split('`')[1].split('`')[0]
                failure_output.append(line)
            elif in_failure and line.startswith('  left: '):
                assertion_details['left'] = line.split('left: ')[1].strip()
                failure_output.append(line)
            elif in_failure and line.startswith(' right: '):
                assertion_details['right'] = line.split('right: ')[1].strip()
                failure_output.append(line)
            elif in_failure and (line.startswith('note: run with') or line.startswith('error: test failed')):
                # End of failure block
                in_failure = False
                failure_msg = '\n'.join(failure_output)
                if assertion_details:
                    failure_msg += f"\nAssertion: {assertion_details.get('assertion', '')}"
                    failure_msg += f"\nLeft value: {assertion_details.get('left', '')}"
                    failure_msg += f"\nRight value: {assertion_details.get('right', '')}"
                response['failures'].append(failure_msg)
                failure_output = []
                assertion_details = {}
            elif in_failure:
                failure_output.append(line)

            # Parse warnings and errors
            if 'warning:' in line.lower():
                response['warnings'].append(line)
            elif 'error:' in line.lower():
                response['errors'].append(line)

        # If there was a failure block that didn't end with 'note: run with', flush it
        if failure_output:
            failure_msg = '\n'.join(failure_output)
            if assertion_details:
                failure_msg += f"\nAssertion: {assertion_details.get('assertion', '')}"
                failure_msg += f"\nLeft value: {assertion_details.get('left', '')}"
                failure_msg += f"\nRight value: {assertion_details.get('right', '')}"
            response['failures'].append(failure_msg)

        # Calculate total tests
        response['summary']['total'] = (
            response['summary']['passed'] +
            response['summary']['failed'] +
            response['summary']['ignored'] +
            response['summary']['measured']
        )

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
            'test_results': {'passed': [], 'failed': [], 'ignored': [], 'measured': []},
            'summary': {'total': 0, 'passed': 0, 'failed': 0, 'ignored': 0, 'measured': 0},
            'failures': [error_msg],
            'warnings': [],
            'errors': [error_msg]
        }
    except Exception as e:
        error_msg = f"Error running cargo test: {e}"
        logger.error(error_msg)
        return {
            'status': 'error',
            'return_code': -1,
            'stdout': '',
            'stderr': error_msg,
            'command': ' '.join(command),
            'test_results': {'passed': [], 'failed': [], 'ignored': [], 'measured': []},
            'summary': {'total': 0, 'passed': 0, 'failed': 0, 'ignored': 0, 'measured': 0},
            'failures': [str(e)],
            'warnings': [],
            'errors': [str(e)]
        }


if __name__ == "__main__":
    result = run_cargo_test("tests/ctorust/tarpaulin_test")
    print("\nDetailed Results:")
    print(f"Status: {result['status']}")
    print(f"Return Code: {result['return_code']}")
    print(f"Command: {result['command']}")
    print("\nTest Summary:")
    print(f"Total Tests: {result['summary']['total']}")
    print(f"Passed: {result['summary']['passed']}")
    print(f"Failed: {result['summary']['failed']}")
    print(f"Ignored: {result['summary']['ignored']}")
    print(f"Measured: {result['summary']['measured']}")
    
    print("\nPassed Tests:")
    for test in result['test_results']['passed']:
        print(f"- {test}")
    
    print("\nFailed Tests:")
    for test in result['test_results']['failed']:
        print(f"- {test}")
    
    print("\nTest Failures:")
    for failure in result['failures']:
        print(f"\n{failure}")
    
    print("\nWarnings:")
    for warning in result['warnings']:
        print(f"- {warning}")
    
    print("\nErrors:")
    for error in result['errors']:
        print(f"- {error}")