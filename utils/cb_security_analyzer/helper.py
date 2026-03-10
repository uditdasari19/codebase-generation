#!/usr/bin/env python3
"""
Helper functions for running the dynamic security analyzer
"""

import os
import subprocess
import datetime
from threading import Thread
from typing import Optional, Dict, Union
import time

def _run_analysis_background(cmd: list, report_path: str):
    """Background task to run the analysis"""
    try:
        # Run docker-compose with proper detachment
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,  # This replaces preexec_fn and creates new session
            close_fds=True  # Close file descriptors
        )
    except Exception as e:
        # Log error to a file next to the report
        error_path = report_path + '.error'
        with open(error_path, 'w') as f:
            f.write(f"Analysis failed: {str(e)}")

def run_dynamic_analysis(target_url: str, output_dir: str = None) -> Dict[str, str]:
    """
    Run dynamic security analysis on a target URL and return the report path
    
    Args:
        target_url: URL to analyze
        output_dir: Optional custom output directory (default: reports/)
    
    Returns:
        Dict containing:
            'report_path': Path where the report will be written
            'status': 'pending' or 'error'
            'message': Additional information
    """
    try:
        # Ensure we're in the correct directory
        analyzer_dir = os.path.dirname(os.path.abspath(__file__))
        os.chdir(analyzer_dir)

        # Create reports directory if it doesn't exist
        if not output_dir:
            output_dir = os.path.join(analyzer_dir, 'reports')
        os.makedirs(output_dir, exist_ok=True)

        # Generate timestamp for report file
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        report_path = os.path.join(output_dir, f"security_report_{timestamp}.txt")

        # Prepare the command
        cmd = [
            "docker-compose",
            "run",      # The command
            "-d",       # Detached mode flag must come after 'run'
            "analyzer",
            target_url,
            "--output",
            f"/app/reports/security_report_{timestamp}.txt"  # Path inside container
        ]

        # Run the background process
        try:
            subprocess.run(cmd, check=True, capture_output=True)
        except subprocess.CalledProcessError as e:
            print(f"Command output: {e.stdout.decode()}")
            print(f"Command error: {e.stderr.decode()}")
            raise

        return {
            'report_path': report_path,
            'status': 'pending',
            'message': 'Analysis started in background'
        }

    except Exception as e:
        return {
            'report_path': None,
            'status': 'error',
            'message': f"Error starting analysis: {str(e)}"
        }

def ensure_analyzer_running() -> Dict[str, str]:
    """
    Ensure the ZAP analyzer service is running
    """
    try:
        # Check if services are running
        result = subprocess.run(
            ["docker-compose", "ps", "--quiet"],
            capture_output=True,
            text=True
        )

        if not result.stdout.strip():
            # Start services if not running
            subprocess.run(
                ["docker-compose", "up", "-d"],
                check=True,
                capture_output=True
            )
            return {'status': 'success', 'message': 'Started analyzer services'}
        
        return {'status': 'success', 'message': 'Analyzer services already running'}

    except Exception as e:
        return {'status': 'error', 'message': f"Error ensuring analyzer is running: {str(e)}"}

def check_report_status(report_path: str, timeout: int = 300) -> Dict[str, str]:
    """
    Check if the report is ready or if there were any errors
    
    Args:
        report_path: Path to the report file
        timeout: Maximum time to wait in seconds (default: 5 minutes)
    
    Returns:
        Dict containing:
            'status': 'ready', 'pending', or 'error'
            'message': Additional information
    """
    error_path = report_path + '.error'
    start_time = time.time()
    
    # Check if error file exists
    if os.path.exists(error_path):
        with open(error_path, 'r') as f:
            error_msg = f.read()
        return {
            'status': 'error',
            'message': error_msg
        }
    
    # Check if report exists
    if os.path.exists(report_path):
        return {
            'status': 'ready',
            'message': 'Report is ready'
        }
    
    # Check if we've exceeded timeout
    if time.time() - start_time > timeout:
        return {
            'status': 'error',
            'message': 'Report generation timed out'
        }
    
    return {
        'status': 'pending',
        'message': 'Report is still being generated'
    }

# Example usage:
if __name__ == "__main__":
    # Ensure services are running
    status = ensure_analyzer_running()
    print(status['message'])

    # Run analysis
    result = run_dynamic_analysis("https://example.com")
    if result['status'] == 'pending':
        print(f"Analysis started! Report will be saved to: {result['report_path']}")
        print("Analysis is running in the background.")
        print(f"You can check the status using:")
        print(f"  - Report file: {result['report_path']}")
        print(f"  - Error file: {result['report_path']}.error")
    else:
        print(f"Analysis failed: {result['message']}") 