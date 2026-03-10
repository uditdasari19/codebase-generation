from typing import Dict, Any
import json
import concurrent.futures
from collections import deque
import os
import sys
from datetime import datetime
import base64
import hashlib
from cryptography.fernet import Fernet
import cryptography.exceptions

##################
# Necessary import
##################
from models import call_llm
from utils.cdbgen.prompt import get_developer_prompt
from utils.cdbgen.filenode import FileNode
from utils.cdbgen.structuring import build_dag,build_folder_structure
from utils.cdbgen.download_code import create_codebase_locally
from utils.cdbgen.write_code import implement_single_file
from utils.cdbgen.special_files import implement_special_file, implement_readme, implement_env
from utils.cdbgen.structuring import update_folder_structure_with_implementations
from utils.index.auto_index import on_file_created, on_codebase_created

# Add the project root to sys.path if it's not already there
project_root = os.path.abspath(os.path.dirname(__file__))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Import auto-indexing (only if it exists)
try:
    AUTO_INDEX_AVAILABLE = True
except ImportError:
    AUTO_INDEX_AVAILABLE = False

def _cbplan(user_prompt: str) -> Dict[str, Any]:
    ##################
    # Use call_llm to get the codebase plan in JSON format
    ##################
    developer_prompt = get_developer_prompt()
    model_output = call_llm(
        developer_prompt=developer_prompt,
        user_prompt=user_prompt,
        reasoning_effort="high"
    )
    
    ##################
    # Parse the JSON structure
    ##################
    try:
        files_data = json.loads(model_output)
    except json.JSONDecodeError:
        raise ValueError("The model output did not return valid JSON.")
    
    ##################
    # Build FileNode objects and collect empty folders
    ##################
    file_nodes = []
    empty_folders = []
    
    for f in files_data:
        # Handle empty folder definitions
        if f.get("is_empty_folder", False):
            empty_folders.append({
                "folder_path": f.get("folder_path", ""),
                "folder_description": f.get("folder_description", "")
            })
        else:
            # Handle regular file definitions
            file_nodes.append(
                FileNode(
                    filename=f.get("filename", ""),
                    filepath=f.get("filepath", ""),
                    file_description=f.get("file_description", ""),
                    programming_language=f.get("programming_language", ""),
                    dependencies=f.get("dependencies", [])
                )
            )
    
    ##################
    # Build DAG and folder structure
    ##################
    dag = build_dag(file_nodes)
    folder_structure = build_folder_structure(file_nodes, dag, empty_folders)

    print(f"\n[CB DEBUG]\n========== DAG ==========\n\n{dag}\n\n========== END DAG ==========\n\n========== FOLDER STRUCTURE ==========\n\n{folder_structure}\n\n========== END FOLDER STRUCTURE ==========")

    return {
        "dag": dag,
        "structure": folder_structure
    }

def save_representation(data, filename):
    """Save the data structure to a JSON file."""
    # Convert custom objects to serializable format
    def convert_to_serializable(obj):
        if isinstance(obj, dict):
            result = {}
            for k, v in obj.items():
                if k == "info" and hasattr(v, "__dict__"):
                    # Convert FileNode objects to dictionaries
                    result[k] = v.__dict__
                else:
                    result[k] = convert_to_serializable(v)
            return result
        elif isinstance(obj, list):
            return [convert_to_serializable(item) for item in obj]
        elif hasattr(obj, "__dict__"):
            return obj.__dict__
        else:
            return obj
    
    # Create the output directory if it doesn't exist
    os.makedirs("codebase_output", exist_ok=True)
    
    serializable_data = convert_to_serializable(data)
    
    # Add metadata
    metadata = {
        "data": serializable_data,
        "metadata": {
            "timestamp": datetime.now().isoformat(),
            "filename": filename,
            "version": "1.0"
        }
    }
    
    # Save to file
    with open(os.path.join("codebase_output", filename), 'w', encoding='utf-8') as f:
        json.dump(metadata, f, indent=2)
    
    print(f"Saved {filename} to codebase_output directory")

def load_representation(filename):
    """Load a saved data structure from a JSON file."""
    filepath = os.path.join("codebase_output", filename)
    
    if not os.path.exists(filepath):
        print(f"Warning: {filename} does not exist in codebase_output directory")
        return None
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            loaded_data = json.load(f)
        
        # Extract the actual data from the metadata wrapper
        if isinstance(loaded_data, dict) and "data" in loaded_data:
            data = loaded_data["data"]
            # Print metadata information
            if "metadata" in loaded_data:
                timestamp = loaded_data["metadata"].get("timestamp", "unknown")
                print(f"Loaded {filename} from codebase_output directory (created: {timestamp})")
            else:
                print(f"Loaded {filename} from codebase_output directory")
            return data
        else:
            # Handle older format files without metadata
            print(f"Loaded {filename} from codebase_output directory (legacy format)")
            return loaded_data
            
    except Exception as e:
        print(f"Error loading {filename}: {e}")
        return None

def get_last_codebase():
    """
    Utility function to load the last generated codebase.
    First tries to load from encrypted metadata, then falls back to unencrypted files.
    
    Returns:
        dict: A dictionary containing 'dag' and 'structure' keys with their respective data.
              Returns None for any component that couldn't be loaded.
    """
    # Default output directory
    output_dir = "./codebase_output"
    
    # Try to load from encrypted files first
    dag = load_encrypted_metadata("dag.enc", output_dir)
    structure = load_encrypted_metadata("structure.enc", output_dir)
    
    # If that fails, try the unencrypted format
    if not dag:
        dag = load_representation("dag.json")
    if not structure:
        structure = load_representation("folder_structure.json")
    
    return {
        "dag": dag,
        "structure": structure
    }

def generate_key(seed_string=None):
    """
    Generate a Fernet encryption key derived from a seed string or randomly.
    Uses a consistent key derivation if a seed is provided, otherwise creates a random key.
    
    Args:
        seed_string: Optional string to derive key from
        
    Returns:
        bytes: A valid Fernet key
    """
    if seed_string:
        # Derive a consistent key from the seed string
        # Use SHA-256 to get a reliable 32 bytes from any input string
        key_bytes = hashlib.sha256(seed_string.encode()).digest()
        # Convert to URL-safe base64-encoded format required by Fernet
        return base64.urlsafe_b64encode(key_bytes)
    else:
        # Generate a random key
        return Fernet.generate_key()

def encrypt_data(data, key):
    """
    Encrypt data with Fernet symmetric encryption.
    
    Args:
        data: Data to encrypt (string or bytes)
        key: Encryption key
        
    Returns:
        bytes: Encrypted data
    """
    if isinstance(data, str):
        data = data.encode('utf-8')
    
    cipher = Fernet(key)
    return cipher.encrypt(data)

def decrypt_data(encrypted_data, key):
    """
    Decrypt Fernet-encrypted data.
    
    Args:
        encrypted_data: Data to decrypt
        key: Encryption key
        
    Returns:
        bytes: Decrypted data
    """
    cipher = Fernet(key)
    try:
        return cipher.decrypt(encrypted_data)
    except cryptography.exceptions.InvalidSignature:
        raise ValueError("Invalid decryption key or corrupted data")

def save_encrypted_metadata(data, filename, repo_path):
    """
    Save data to an encrypted file in a hidden directory within the repo.
    
    Args:
        data: Data to save (will be JSON serialized)
        filename: Name of the file to save
        repo_path: Path to the repository
    """
    # Create hidden metadata directory
    metadata_dir = os.path.join(repo_path, '.cb_metadata')
    os.makedirs(metadata_dir, exist_ok=True)
    
    # Generate key from repo path to ensure consistency
    key = generate_key(repo_path)
    
    # Serialize data to JSON
    serialized_data = json.dumps(serialize_for_json(data)).encode('utf-8')
    
    # Encrypt the data
    encrypted_data = encrypt_data(serialized_data, key)
    
    # Save the encrypted data
    with open(os.path.join(metadata_dir, filename), 'wb') as f:
        f.write(encrypted_data)
    
    # Create .gitignore in the metadata dir if it doesn't exist
    gitignore_path = os.path.join(metadata_dir, '.gitignore')
    if not os.path.exists(gitignore_path):
        with open(gitignore_path, 'w') as f:
            f.write("# Ignore all files in this directory\n*\n!.gitignore\n")

def load_encrypted_metadata(filename, repo_path):
    """
    Load and decrypt data from an encrypted file.
    
    Args:
        filename: Name of the file to load
        repo_path: Path to the repository
        
    Returns:
        dict: Decrypted data
    """
    metadata_file = os.path.join(repo_path, '.cb_metadata', filename)
    
    if not os.path.exists(metadata_file):
        return None
    
    # Generate key from repo path
    key = generate_key(repo_path)
    
    # Read encrypted data
    with open(metadata_file, 'rb') as f:
        encrypted_data = f.read()
    
    # Decrypt the data
    try:
        decrypted_data = decrypt_data(encrypted_data, key)
        return json.loads(decrypted_data.decode('utf-8'))
    except (ValueError, json.JSONDecodeError) as e:
        print(f"Error loading encrypted metadata: {e}")
        return None

def cbgen(user_prompt, output_dir: str = "./codebase_output"):
    """
    Generates a codebase based on the user's prompt and saves it to the specified directory.
    
    Args:
        user_prompt: User's description of the codebase to generate
        output_dir: Directory where the codebase will be saved (default: ./codebase_output)
        
    Returns:
        dict: Contains 'dag', 'structure', and 'stats' keys with relevant data
    """
    # Start the terminal watcher if it's available
    try:
        from utils.watcher import start_watcher, stop_watcher
        print("[CB DEBUG] Starting terminal watcher for generation process")
        start_watcher()
    except ImportError:
        print("[CB DEBUG] Terminal watcher module not available")
        stop_watcher = lambda: None  # Dummy function if not available
    ##################
    # Plan and structure the codebase
    ##################
    cbplan = _cbplan(user_prompt)
    dag = cbplan["dag"]
    folder_structure = cbplan["structure"]

    ##################
    # Identify special files and separate them from regular files
    ##################
    special_filepaths = []
    install_filetypes = {
        "requirements.txt","Pipfile","pyproject.toml","package.json","Gemfile","composer.json","pom.xml",
        "build.gradle","build.gradle.kts",".csproj","Cargo.toml","go.mod",".cabal","package.yaml",
        "Package.swift","mix.exs","rebar.config","DESCRIPTION","pubspec.yaml","conanfile.txt","conanfile.py",
        "vcpkg.json","build.sbt","project.clj","deps.edn","cpanfile","rockspec",".opam","Project.toml",
        "shard.yml",".nimble","info.rkt","dub.json","dub.sdl","Podfile","Cartfile","elm.json",".hxml",
        "Ballerina.toml","alire.toml","v.mod","META6.json",".ipkg","WORKSPACE","BUILD","paket.dependencies",
        "paket.references","spago.dhall","default.nix","shell.nix","zigmod.toml",".asd","bower.json",
        "dune-project","dune","BUCK","Pants","meson.build"
    }
    for node_path, data in dag.items():
        fn = data["info"].filename.lower()
        if fn in ["readme.md", ".env"] or fn in install_filetypes:
            special_filepaths.append(node_path)
    normal_filepaths = [p for p in dag if p not in special_filepaths]

    ##################
    # Build dependency graph and in-degree for normal files
    ##################
    adjacency_list = {}
    in_degree = {}
    for p in normal_filepaths:
        adjacency_list[p] = []
        in_degree[p] = 0
    for p in normal_filepaths:
        for dep in dag[p]["dependencies"]:
            if dep in normal_filepaths:
                adjacency_list[dep].append(p)
                in_degree[p] += 1

    ##################
    # Queue of files ready to implement
    ##################
    ready_queue = deque([p for p in normal_filepaths if in_degree[p] == 0])

    ##################
    # Topological-like concurrency for normal files
    ##################
    while ready_queue:
        current_layer = list(ready_queue)
        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures = {
                executor.submit(implement_single_file, dag[p]["info"], dag): p
                for p in current_layer
            }
            for f in concurrent.futures.as_completed(futures):
                done_path = futures[f]
                for nxt in adjacency_list[done_path]:
                    in_degree[nxt] -= 1
                    if in_degree[nxt] == 0:
                        ready_queue.append(nxt)
        for p in current_layer:
            ready_queue.popleft()

    ##################
    # Fallback for any unimplemented normal files
    # (e.g., if there was a cycle and in-degree never reached 0)
    ##################
    unimplemented_files = [p for p in normal_filepaths if not dag[p].get("rawc")]
    if unimplemented_files:
        with concurrent.futures.ThreadPoolExecutor() as executor:
            futures_fallback = {
                executor.submit(implement_single_file, dag[p]["info"], dag): p
                for p in unimplemented_files
            }
            for _ in concurrent.futures.as_completed(futures_fallback):
                pass

    ##################
    # Generate special files in order (.env first, then README)
    ##################
    # Handle .env and install files first
    env_file = None
    for path in special_filepaths:
        if dag[path]["info"].filename.lower() == ".env":
            env_file = path
            implement_env(dag[path]["info"], dag, user_prompt)
            break
    
    # Handle install files
    install_files = [p for p in special_filepaths if p != env_file and dag[p]["info"].filename.lower() != "readme.md"]
    with concurrent.futures.ThreadPoolExecutor() as executor:
        futures_special = {
            executor.submit(implement_special_file, dag[path]["info"], dag, user_prompt, folder_structure): path
            for path in install_files
        }
        for _ in concurrent.futures.as_completed(futures_special):
            pass
    
    # Check for README.md - if none exists, create one at the root
    readme_file = next((path for path in special_filepaths if dag[path]["info"].filename.lower() == "readme.md"), None)
    if readme_file:
        implement_readme(dag[readme_file]["info"], dag, user_prompt, folder_structure)
    else:
        # Create a README.md file at the root if none exists
        print("[CB DEBUG] Creating a README.md at the root since none was in the codebase plan")
        readme_filepath = "README.md"
        
        # Create a FileNode for the README
        readme_node = FileNode(
            filename="README.md",
            filepath=readme_filepath,
            file_description="Project documentation and overview",
            programming_language="Markdown",
            dependencies=[]
        )
        
        # Add to DAG
        dag[readme_filepath] = {
            "info": readme_node,
            "rawc": "",
            "rawc_lines": [],
            "dependencies": []
        }
        
        # Generate the README content
        implement_readme(readme_node, dag, user_prompt, folder_structure)
        
        # Ensure the README is in the folder structure
        segments = readme_filepath.split("/")
        if len(segments) == 1:
            # It's at the root
            folder_structure[segments[0]] = {
                "filename": segments[0],
                "filepath": readme_filepath,
                "description": "Project documentation and overview",
                "programming_language": "Markdown"
            }

    print(f"\n[CB DEBUG]\n========== FINAL DAG ==========\n\n{dag}\n\n========== END FINAL DAG ==========")
    
    # Update folder structure with implementations
    updated_folder_structure = update_folder_structure_with_implementations(folder_structure, dag)
    
    # Collect statistics about the codebase
    stats = {
        "total_files": len(dag),
        "file_types": {},
        "lines_of_code": 0
    }
    
    for path, data in dag.items():
        if "rawc" in data:
            language = data["info"].programming_language
            if language not in stats["file_types"]:
                stats["file_types"][language] = 0
            stats["file_types"][language] += 1
            
            # Count lines of code
            if isinstance(data["rawc"], str):
                stats["lines_of_code"] += len(data["rawc"].splitlines())
    
    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)
    
    # For backward compatibility, save regular unencrypted copies in codebase_output
    save_representation(dag, "dag.json")
    save_representation(updated_folder_structure, "folder_structure.json")
    
    # Create the actual code files in the output directory
    print(f"[CB DEBUG] Starting folder structure update")
    print(f"[CB DEBUG] DAG keys: {list(dag.keys())}")
    print(f"[CB DEBUG] Folder structure keys: {list(updated_folder_structure.keys())}")
    create_codebase_locally(updated_folder_structure, root_dir=output_dir)
    
    # Trigger auto-indexing of the newly created codebase
    if AUTO_INDEX_AVAILABLE:
        try:
            print(f"[CB DEBUG] Starting auto-indexing of codebase at {output_dir}")
            on_codebase_created(output_dir)
        except Exception as e:
            print(f"[CB DEBUG] Error in auto-indexing: {str(e)}")
    
    # Save encrypted versions of the DAG and structure in the repository
    save_encrypted_metadata(dag, "dag.enc", output_dir)
    save_encrypted_metadata(updated_folder_structure, "structure.enc", output_dir)
    
    # Store repository metadata that links the codebase to the structure
    repo_metadata = {
        "timestamp": datetime.now().isoformat(),
        "stats": stats,
        "user_prompt": user_prompt,
        "version": "1.0"
    }
    save_encrypted_metadata(repo_metadata, "repo_meta.enc", output_dir)
    
    # Create a snapshot of the codebase with time machine
    try:
        from utils.timemachine import create_snapshot
        
        # Create a safe description that won't cause f-string issues
        description = f"Initial codebase generation: {stats.get('total_files', 0)} files, {stats.get('lines_of_code', 0)} lines of code"
        
        snapshot_id = create_snapshot(
            source_dir=output_dir, 
            description=description,
            operation_type="generation",
            force=True  # Force first snapshot even without a reference point
        )
        if snapshot_id:
            print(f"[CB DEBUG] Created codebase snapshot: {snapshot_id}")
    except ImportError:
        print("[CB DEBUG] Time machine module not available, skipping snapshot creation")
    except Exception as e:
        print(f"[CB DEBUG] Error creating codebase snapshot: {e}")
    
    # Stop the terminal watcher if it was started
    try:
        stop_watcher()
        print("[CB DEBUG] Terminal watcher stopped")
    except Exception as e:
        print(f"[CB DEBUG] Error stopping terminal watcher: {e}")
    
    return {
        "dag": dag,
        "structure": updated_folder_structure,
        "stats": stats
    }

def serialize_for_json(obj):
    """Convert complex objects to JSON serializable format"""
    if hasattr(obj, '__dict__'):
        # For custom objects, convert to dictionary
        return {k: serialize_for_json(v) for k, v in obj.__dict__.items() 
                if not k.startswith('_')}
    elif isinstance(obj, dict):
        # Handle dictionaries
        return {k: serialize_for_json(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        # Handle lists and tuples
        return [serialize_for_json(item) for item in obj]
    elif hasattr(obj, 'tolist') and callable(getattr(obj, 'tolist')):
        # For numpy arrays
        return obj.tolist()
    else:
        # For primitive types
        return obj