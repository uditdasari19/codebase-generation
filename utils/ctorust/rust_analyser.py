import subprocess
import json
import threading
import time
import sys
import os
import signal
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class RustAnalyzer:
    def __init__(self, project_root=None, file_path=None):
        """
        Initialize RustAnalyzer. If project_root is not provided, it will be inferred from file_path.
        Args:
            project_root (str, optional): Path to the project root. If None, will be inferred.
            file_path (str, optional): Path to a Rust file to infer the project root from.
        """
        if project_root is None and file_path is not None:
            project_root = self._infer_project_root_from_file(file_path)
        self.project_root = project_root
        self.process = None
        self.initialized = False
        self.running = True
        self.response_handlers = {}
        self.diagnostics = None  # Store diagnostics for the last analyzed file
        self._diagnostics_event = threading.Event()  # Event to signal diagnostics received
        self._start_process()

    def _infer_project_root_from_file(self, file_path):
        """
        Walk up from file_path to find a directory containing Cargo.toml. If not found, use the file's directory.
        Args:
            file_path (str): Path to a Rust file.
        Returns:
            str: Path to the inferred project root.
        """
        dir_path = os.path.abspath(os.path.dirname(file_path))
        while True:
            cargo_toml = os.path.join(dir_path, "Cargo.toml")
            if os.path.exists(cargo_toml):
                return dir_path
            parent = os.path.dirname(dir_path)
            if parent == dir_path:
                break
            dir_path = parent
        return os.path.abspath(os.path.dirname(file_path))

    def _start_process(self):
        try:
            logger.info(f"Starting rust-analyzer in {self.project_root}")
            self.process = subprocess.Popen(
                ["rust-analyzer"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
                cwd=self.project_root
            )
            # Start reading output in a separate thread
            self.output_thread = threading.Thread(
                target=self._read_output,
                args=(self.process.stdout,),
                daemon=True
            )
            self.output_thread.start()
            
            # Start error reading thread
            self.error_thread = threading.Thread(
                target=self._read_errors,
                args=(self.process.stderr,),
                daemon=True
            )
            self.error_thread.start()
            
            # Initialize the rust-analyzer
            self._initialize()
            
        except FileNotFoundError:
            logger.error("rust-analyzer not found. Please ensure it's installed and in your PATH.")
            sys.exit(1)
        except Exception as e:
            logger.error(f"Error starting rust-analyzer: {e}")
            sys.exit(1)

    def _read_errors(self, pipe):
        while self.running:
            try:
                line = pipe.readline()
                if not line:
                    break
                logger.error(f"rust-analyzer stderr: {line.decode().strip()}")
            except Exception as e:
                if self.running:
                    logger.error(f"Error reading stderr: {e}")
                break

    def _read_output(self, pipe):
        while self.running:
            try:
                header = pipe.readline()
                if not header:
                    if self.process.poll() is not None:
                        logger.info("rust-analyzer process has terminated")
                        break
                    continue
                
                if header.startswith(b"Content-Length:"):
                    length = int(header.split(b":")[1])
                    pipe.readline()  # Read the empty line
                    body = pipe.read(length)
                    response = json.loads(body)
                    logger.debug(f"Received: {response}")
                    
                    # Handle response based on ID
                    if "id" in response:
                        if response["id"] == 1:  # Initialize response
                            self._handle_initialize_response(response)
                        elif response["id"] in self.response_handlers:
                            handler = self.response_handlers.pop(response["id"])
                            handler(response)
                    # Handle diagnostics notification
                    elif response.get("method") == "textDocument/publishDiagnostics":
                        self.diagnostics = response["params"]
                        self._diagnostics_event.set()
            except Exception as e:
                if self.running:
                    logger.error(f"Error reading output: {e}")
                break

    def _handle_initialize_response(self, response):
        if "result" in response:
            logger.info("rust-analyzer initialized successfully")
            self.initialized = True
            
            # Send initialized notification
            self.send_message({
                "jsonrpc": "2.0",
                "method": "initialized",
                "params": {}
            })
            
            # Now send the configuration
            time.sleep(0.1)  # Give a small delay
            self.send_message({
                "jsonrpc": "2.0",
                "method": "workspace/didChangeConfiguration",
                "params": {
                    "settings": {
                        "rust-analyzer": {
                            "cargo": {
                                "loadOutDirsFromCheck": True,
                                "buildScripts": {"enable": True}
                            },
                            "procMacro": {
                                "enable": True
                            },
                            "diagnostics": {
                                "enable": True,
                                "enableExperimental": True
                            }
                        }
                    }
                }
            })
        else:
            logger.error(f"Initialize failed: {response.get('error', 'Unknown error')}")

    def send_message(self, obj):
        if not self.process or self.process.poll() is not None:
            logger.error("rust-analyzer process is not running")
            return False

        try:
            msg = json.dumps(obj).encode("utf-8")
            header = f"Content-Length: {len(msg)}\r\n\r\n".encode("utf-8")
            self.process.stdin.write(header + msg)
            self.process.stdin.flush()
            return True
        except BrokenPipeError:
            logger.error("Connection to rust-analyzer was lost")
            return False
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            return False

    def _initialize(self):
        logger.info("Initializing rust-analyzer...")
        success = self.send_message({
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "capabilities": {
                    "textDocument": {
                        "documentSymbol": {"hierarchicalDocumentSymbolSupport": True}
                    }
                },
                "rootUri": f"file://{self.project_root}",
                "processId": os.getpid(),
                "workspaceFolders": [{
                    "uri": f"file://{self.project_root}",
                    "name": "rust-project"
                }]
            }
        })
        
        # Wait for initialization
        retry = 0
        while not self.initialized and retry < 10 and self.running:
            time.sleep(0.1)
            retry += 1
            
        if not self.initialized:
            logger.error("Failed to initialize rust-analyzer")
            self.cleanup()
            sys.exit(1)

    def analyze_file(self, file_path):
        """
        Analyze a Rust file and return issues if found, else 'no issues found'.

        Args:
            file_path (str): Path to the Rust file.
        """
        abs_file_path = os.path.abspath(file_path)
        abs_project_root = os.path.abspath(self.project_root)
        if not abs_project_root or not os.path.commonpath([abs_project_root, abs_file_path]):
            self.project_root = self._infer_project_root_from_file(abs_file_path)
            abs_project_root = os.path.abspath(self.project_root)
        
        if not self.initialized:
            logger.error("rust-analyzer is not initialized")
            return

        if not os.path.exists(abs_file_path):
            logger.error(f"File not found: {abs_file_path}")
            return

        try:
            with open(abs_file_path, 'r') as f:
                content = f.read()
        except Exception as e:
            logger.error(f"Error reading file {abs_file_path}: {e}")
            return

        logger.info(f"Analyzing file: {abs_file_path}")

        # Reset diagnostics state
        self.diagnostics = None
        self._diagnostics_event.clear()

        # Open document
        self.send_message({
            "jsonrpc": "2.0",
            "method": "textDocument/didOpen",
            "params": {
                "textDocument": {
                    "uri": f"file://{abs_file_path}",
                    "languageId": "rust",
                    "version": 1,
                    "text": content
                }
            }
        })

        time.sleep(0.5)  # Give some time for processing

        # Request document symbols
        self.send_message({
            "jsonrpc": "2.0",
            "id": 2,
            "method": "textDocument/documentSymbol",
            "params": {
                "textDocument": {
                    "uri": f"file://{abs_file_path}"
                }
            }
        })

        # Request diagnostics
        self.send_message({
            "jsonrpc": "2.0",
            "id": 3,
            "method": "textDocument/diagnostic",
            "params": {
                "textDocument": {
                    "uri": f"file://{abs_file_path}"
                }
            }
        })

        # Wait for diagnostics (timeout after 5 seconds)
        got_diag = self._diagnostics_event.wait(timeout=5)
        if not got_diag or self.diagnostics is None:
            logger.warning("No diagnostics received from rust-analyzer after 5 seconds. Retrying for another 5 seconds...")
            got_diag = self._diagnostics_event.wait(timeout=5)
            if not got_diag or self.diagnostics is None:
                logger.error("Still no diagnostics received from rust-analyzer.")
                return "no issues found"
        issues = self.diagnostics.get("diagnostics", [])
        logger.info(f"Raw diagnostics: {self.diagnostics}")  # For debugging
        if not issues:
            return "no issues found"
        return issues

    def analyze_project(self):
        """
        Analyze all .rs files in the project and return a dict mapping file paths to diagnostics.
        """
        results = {}
        for root, _, files in os.walk(self.project_root):
            for file in files:
                if file.endswith('.rs'):
                    file_path = os.path.join(root, file)
                    issues = self.analyze_file(file_path)
                    results[file_path] = issues
        return results

    def cleanup(self):
        logger.info("Cleaning up rust-analyzer...")
        self.running = False
        if self.process:
            try:
                # Send shutdown request
                self.send_message({
                    "jsonrpc": "2.0",
                    "id": 99,
                    "method": "shutdown",
                    "params": None
                })
                
                # Send exit notification
                self.send_message({
                    "jsonrpc": "2.0",
                    "method": "exit",
                    "params": None
                })
                
                self.process.terminate()
                self.process.wait(timeout=5)
            except:
                if self.process.poll() is None:
                    self.process.kill()  # Force kill if it doesn't terminate
        logger.info("Cleanup complete")

def analyze_rust_project(project_root):
    """
    Helper function to initialize the analyzer, analyze all files in a Rust project, and cleanup after returning results.
    """
    analyzer = RustAnalyzer(project_root)
    try:
        results = analyzer.analyze_project()
        return results
    finally:
        analyzer.cleanup()

def main():
    rust_project_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                                    "tests", "ctorust", "rust")
    analyzer = None
    try:
        analyzer = RustAnalyzer(rust_project_path)
        # First analyze lib.rs
        # lib_file = os.path.join(rust_project_path, "src", "lib.rs")
        # analyzer.analyze_file(lib_file)
        # time.sleep(1)
        
        # Then analyze main.rs
        main_file = os.path.join(rust_project_path, "src", "main.rs")
        issues = analyzer.analyze_file(main_file)
        print(issues)
        time.sleep(1)
        
        # Finally analyze the test file
        # test_file = os.path.join(rust_project_path, "test_topological_sort.rs")
        # analyzer.analyze_file(test_file)
        # time.sleep(1)
    except KeyboardInterrupt:
        logger.info("\nReceived interrupt signal, shutting down...")
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
    finally:
        if analyzer:
            analyzer.cleanup()

# if __name__ == "__main__":
#     main()