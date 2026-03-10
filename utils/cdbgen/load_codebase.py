import os
import json
from typing import Dict, Any, Optional, List, Union

def load_codebase(codebase_dir: str = "codebase_output") -> Dict[str, Any]:
    """
    Load the most recent saved codebase data.
    
    Args:
        codebase_dir: Directory where codebase data is stored.
        
    Returns:
        Dict with 'dag' and 'structure' keys containing the loaded data.
    """
    # Ensure the directory exists
    if not os.path.exists(codebase_dir):
        print(f"Warning: Codebase directory '{codebase_dir}' does not exist")
        return {"dag": None, "structure": None}
    
    # Load the DAG and structure
    dag_path = os.path.join(codebase_dir, "dag.json")
    structure_path = os.path.join(codebase_dir, "folder_structure.json")
    
    dag = _load_json_file(dag_path)
    structure = _load_json_file(structure_path)
    
    return {
        "dag": dag,
        "structure": structure
    }

def _load_json_file(filepath: str) -> Optional[Dict]:
    """Helper function to load a JSON file."""
    if not os.path.exists(filepath):
        print(f"Warning: File '{filepath}' does not exist")
        return None
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            loaded_data = json.load(f)
        
        # Extract data from metadata wrapper if present
        if isinstance(loaded_data, dict) and "data" in loaded_data:
            if "metadata" in loaded_data:
                timestamp = loaded_data["metadata"].get("timestamp", "unknown")
                print(f"Loaded {os.path.basename(filepath)} (created: {timestamp})")
            return loaded_data["data"]
        else:
            # Handle older format files without metadata
            print(f"Loaded {os.path.basename(filepath)} (legacy format)")
            return loaded_data
    except Exception as e:
        print(f"Error loading {filepath}: {e}")
        return None

def list_files_in_codebase(codebase: Dict[str, Any]) -> List[str]:
    """
    Extract a list of all files in the codebase.
    
    Args:
        codebase: The loaded codebase (result of load_codebase)
        
    Returns:
        List of file paths
    """
    if not codebase or not codebase.get("dag"):
        return []
    
    return list(codebase["dag"].keys())

def get_file_content(codebase: Dict[str, Any], filepath: str) -> Optional[str]:
    """
    Get the content of a specific file from the codebase.
    
    Args:
        codebase: The loaded codebase (result of load_codebase)
        filepath: Path of the file to retrieve
        
    Returns:
        File content as string, or None if file not found
    """
    if not codebase or not codebase.get("dag") or filepath not in codebase["dag"]:
        return None
    
    return codebase["dag"][filepath].get("rawc")

def get_file_info(codebase: Dict[str, Any], filepath: str) -> Optional[Dict[str, Any]]:
    """
    Get information about a specific file from the codebase.
    
    Args:
        codebase: The loaded codebase (result of load_codebase)
        filepath: Path of the file to get info about
        
    Returns:
        Dictionary with file information, or None if file not found
    """
    if not codebase or not codebase.get("dag") or filepath not in codebase["dag"]:
        return None
    
    file_data = codebase["dag"][filepath]
    return {
        "content": file_data.get("rawc"),
        "info": file_data.get("info"),
        "analysis": file_data.get("analysis")
    }

def find_files_by_type(codebase: Dict[str, Any], file_type: str) -> List[str]:
    """
    Find all files of a specific type in the codebase.
    
    Args:
        codebase: The loaded codebase (result of load_codebase)
        file_type: File extension or type to search for (e.g., 'py', 'js')
        
    Returns:
        List of file paths matching the specified type
    """
    if not codebase or not codebase.get("dag"):
        return []
    
    return [
        path for path in codebase["dag"].keys() 
        if path.lower().endswith(f".{file_type.lower()}")
    ] 