import copy
from typing import Dict, Any, List
from utils.cdbgen.filenode import FileNode

def build_dag(file_nodes: List[FileNode]) -> Dict[str, Any]:
    dag = {}
    for node in file_nodes:
        dag[node.filepath] = {
            "info": node,
            "dependencies": node.dependencies,
            "rawc": "",  # Initialize empty
            "analysis": {}  # Initialize empty
        }
    return dag

def build_folder_structure(file_nodes: List[FileNode], dag: Dict[str, Any], empty_folders: List[Dict[str, str]] = None) -> Dict[str, Any]:
    """
    Build a hierarchical folder structure from file nodes and empty folder definitions.
    
    Args:
        file_nodes: List of FileNode objects representing files in the codebase
        dag: The directed acyclic graph of file dependencies
        empty_folders: Optional list of empty folder definitions
        
    Returns:
        A nested dictionary representing the folder structure
    """
    hierarchy: Dict[str, Any] = {}
    
    # First process all files
    for node in file_nodes:
        parts = node.filepath.split("/")
        current_level = hierarchy
        for idx, part in enumerate(parts):
            # If it's the last part, it's a file
            if idx == len(parts) - 1:
                file_info = {
                    "filename": node.filename,
                    "filepath": node.filepath,
                    "description": node.file_description,
                    "programming_language": node.programming_language,
                }
                
                # Add summary from analysis if available
                if node.filepath in dag and "analysis" in dag[node.filepath]:
                    file_info["summary"] = dag[node.filepath]["analysis"].get("overall_summary", "")
                
                current_level[part] = file_info
            else:
                if part not in current_level:
                    current_level[part] = {}
                current_level = current_level[part]
    
    # Then process empty folders if provided
    if empty_folders:
        for folder in empty_folders:
            folder_path = folder["folder_path"].rstrip("/")  # Remove trailing slash if present
            parts = folder_path.split("/")
            current_level = hierarchy
            
            # Create nested folder structure
            for part in parts:
                if part not in current_level:
                    current_level[part] = {}
                current_level = current_level[part]
            
            # Add a special marker to indicate this is an explicitly defined empty folder
            current_level["__empty_folder_info__"] = {
                "description": folder.get("folder_description", "Empty folder")
            }
    
    return hierarchy

def update_folder_structure_with_implementations(folder_structure: Dict[str, Any], dag: Dict[str, Any]) -> Dict[str, Any]:
    """Updates folder structure with implemented file contents and analysis"""
    def update_file_info(file_info: Dict[str, Any]):
        if "filepath" in file_info and file_info["filepath"] in dag:
            dag_data = dag[file_info["filepath"]]
            # Get rawc from the correct location
            file_info["rawc"] = dag_data.get("rawc", "")
            if file_info["rawc"]:
                file_info["rawc_lines"] = file_info["rawc"].splitlines()
            
            # Get analysis data
            if "analysis" in dag_data:
                file_info["summary"] = dag_data["analysis"].get("overall_summary", "")

    def traverse_update(structure: Dict[str, Any]):
        for key, value in structure.items():
            if isinstance(value, dict):
                if "filepath" in value:  # This is a file
                    update_file_info(value)
                else:  # This is a directory
                    traverse_update(value)

    # Create a new copy to avoid modifying the original
    updated_structure = copy.deepcopy(folder_structure)
    
    # Add debug logging
    print("\n[CB DEBUG] Starting folder structure update")
    print(f"[CB DEBUG] DAG keys: {list(dag.keys())}")
    print(f"[CB DEBUG] Folder structure keys: {list(folder_structure.keys())}")
    
    traverse_update(updated_structure)
    return updated_structure