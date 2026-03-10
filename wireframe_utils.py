import logging
import os
import sys
import subprocess
import time
import webbrowser
from pathlib import Path

# Set up logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='wireframe_debug.log',
    filemode='w'  # Overwrite the log file each time
)

def start_wireframe():
    """Start the wireframe visualization server."""
    logging.debug("start_wireframe() called")
    
    # Log environment information
    logging.debug(f"Current working directory: {os.getcwd()}")
    logging.debug(f"Python executable: {sys.executable}")
    logging.debug(f"Running as frozen executable: {getattr(sys, 'frozen', False)}")
    
    try:
        # Determine the wireframe directory path
        if getattr(sys, 'frozen', False):
            # Running as compiled executable
            base_dir = os.path.dirname(sys.executable)
            logging.debug(f"Running as frozen executable, base_dir: {base_dir}")
            
            # Look for wireframe directory at the root level (parent of dist)
            project_root = os.path.dirname(base_dir)
            wireframe_dir = os.path.join(project_root, 'wireframe')
            logging.debug(f"Looking for wireframe at project root: {wireframe_dir}")
        else:
            # Running in a normal Python environment
            base_dir = os.path.dirname(os.path.abspath(__file__))
            project_root = os.path.dirname(base_dir)
            wireframe_dir = os.path.join(project_root, 'wireframe')
            logging.debug(f"Running in normal Python environment, wireframe_dir: {wireframe_dir}")
        
        logging.debug(f"Wireframe directory path: {wireframe_dir}")
        logging.debug(f"Wireframe directory exists: {os.path.exists(wireframe_dir)}")
        
        if not os.path.exists(wireframe_dir):
            logging.error(f"Wireframe directory not found at {wireframe_dir}")
            return
        
        # Check if package.json exists
        package_json_path = os.path.join(wireframe_dir, 'package.json')
        logging.debug(f"package.json path: {package_json_path}")
        logging.debug(f"package.json exists: {os.path.exists(package_json_path)}")
        
        # Check if npm is available
        try:
            npm_version = subprocess.check_output(['npm', '--version'], text=True).strip()
            logging.debug(f"npm version: {npm_version}")
        except Exception as e:
            logging.error(f"Error checking npm version: {str(e)}")
            return
        
        # Start the wireframe server
        logging.debug("Attempting to start wireframe server with 'npm run dev'")
        try:
            # Use Popen to start the process in the background
            process = subprocess.Popen(
                ['npm', 'run', 'dev'],
                cwd=wireframe_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )
            
            logging.debug(f"Server process started with PID: {process.pid}")
            
            # Give the server a moment to start
            time.sleep(3)
            
            # Check if the process is still running
            if process.poll() is None:
                logging.debug("Server process is still running after 3 seconds")
            else:
                logging.error(f"Server process exited with code: {process.returncode}")
                stdout, stderr = process.communicate()
                logging.error(f"STDOUT: {stdout}")
                logging.error(f"STDERR: {stderr}")
                return
            
            # Open the browser
            url = "http://localhost:3000"
            logging.debug(f"Opening browser at URL: {url}")
            webbrowser.open(url)
            
            logging.debug("Wireframe server started successfully")
            return True
            
        except Exception as e:
            logging.error(f"Error starting wireframe server: {str(e)}")
            logging.exception(e)
            return False
            
    except Exception as e:
        logging.error(f"Unexpected error in start_wireframe: {str(e)}")
        logging.exception(e)
        return False


if __name__ == "__main__":
    start_wireframe()
