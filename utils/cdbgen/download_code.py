from typing import Dict, Any
import os
import sys

# Add the project root to sys.path if it's not already there
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Import auto-indexing (only if it exists)
try:
    from utils.index.auto_index import on_file_created
    AUTO_INDEX_AVAILABLE = True
except ImportError:
    AUTO_INDEX_AVAILABLE = False

##################
# Concurrency-based code implementation
##################
def create_codebase_locally(folder_structure: Dict[str, Any], root_dir: str = "./generated_codebase"):
    print(f"[DBG DEBUG] Creating codebase structure locally at {root_dir}")
    print(type(folder_structure))
    """Creates the codebase structure locally"""
    def create_structure(structure: Dict[str, Any], current_path: str):
        print(f"[DBG DEBUG] Creating codebase structure Inside locally at {root_dir}")
        print(type(structure))       
        for name, info in structure.items():
            print("Processing item:")
            print(name)
            path = os.path.join(current_path, name)
            
            # Special handling for empty folder marker
            if name == "__empty_folder_info__":
                # This is a marker, not an actual folder to create
                continue
            if name == "__folder_only_info__":
                # This is a marker, not an actual folder to create
                continue
                
            if "filepath" in info:  # This is a file
                # Ensure parent directory exists
                os.makedirs(os.path.dirname(path), exist_ok=True)
                # Write file contents
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(info["rawc"])
                
                # Trigger auto-indexing and auto-linting for this file
                if AUTO_INDEX_AVAILABLE:
                    try:
                        # Call the auto-indexing hook
                        on_file_created(path, root_dir)
                    except Exception as e:
                        print(f"Error auto-indexing file {path}: {str(e)}")
            else:  # This is a directory
                os.makedirs(path, exist_ok=True)
                create_structure(info, path)

    # Clear existing directory if it exists
    if os.path.exists(root_dir):
        import shutil
        shutil.rmtree(root_dir)
    
    # Create root directory
    os.makedirs(root_dir)
    
    # Create all files and folders
    create_structure(folder_structure, root_dir)
    
    return root_dir

# def open_in_vscode(path: str):
#     """Opens the given path in VSCode"""
#     try:
#         subprocess.run(['code', path])
#     except FileNotFoundError:
#         print("VSCode command line tool 'code' not found. Please install it via VSCode: Command Palette -> 'Shell Command: Install 'code' command in PATH'")
#     except Exception as e:
#         print(f"Error opening VSCode: {e}")