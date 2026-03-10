import os
import json
from models import call_llm
from utils.cbdbg.structuring import generate_codebase_structure_brief
from utils.cdbgen.write_code import implement_single_file

# Import the auto_import_updater module if available
try:
    import utils.refactor.auto_import_updater as auto_import_updater
    AUTO_IMPORT_UPDATER_AVAILABLE = True
    print("Auto import updater module loaded successfully")
except ImportError:
    AUTO_IMPORT_UPDATER_AVAILABLE = False
    print("Auto import updater module not available")

##################
# File System Operations for Debug
##################

class FileNode:
    """
    A simple class to represent a file for the implement_single_file function
    """
    def __init__(self, filepath, file_description, programming_language, dependencies=None):
        self.filepath = filepath
        self.file_description = file_description
        self.programming_language = programming_language
        self.dependencies = dependencies or []

def detect_fs_operations(dag, codebase_structure, user_edit_prompt, follow_up_questions=None, user_responses=None):
    """
    Analyzes the debug request to detect if filesystem operations 
    (add/remove/rename/move files/folders) are needed.
    
    Returns:
        dict: JSON object with filesystem operations
    """
    if not follow_up_questions:
        follow_up_questions = []
    if not user_responses:
        user_responses = []

    # Build context for the model
    combined_context = "DEBUG/EDIT REQUEST:\n" + user_edit_prompt + "\n\n"
    if follow_up_questions:
        combined_context += "CLARIFYING Q&A:\n"
        for i, q in enumerate(follow_up_questions):
            combined_context += f"Q{i}: {q}\nA{i}: {user_responses[i] if i < len(user_responses) and user_responses[i] else ''}\n"
    combined_context += "CODEBASE:\n" + generate_codebase_structure_brief(codebase_structure)

    developer_prompt = """
    You are a codebase restructuring specialist tasked with analyzing debug/edit requests to identify necessary filesystem operations.
    
    Based on the debug/edit request and codebase structure, determine if any of the following operations are needed:
    1. Adding new files or folders
    2. Deleting existing files or folders
    3. Renaming files or folders
    4. Moving files or folders to different locations
    
    Output a structured JSON object with the following format:
    
    {
        "requires_fs_operations": true/false,
        "operations": [
            {
                "operation_type": "add_file",
                "filepath": "path/to/new/file.py",
                "description": "Detailed description of the file's purpose",
                "programming_language": "python",
                "dependencies": ["path/to/dependency1.py", "path/to/dependency2.py"]
            },
            {
                "operation_type": "add_folder",
                "folderpath": "path/to/new/folder",
                "description": "Purpose of this new folder",
                "is_empty": true/false
            },
            {
                "operation_type": "add_file_to_empty_folder",
                "filepath": "path/to/existing/empty/folder/newfile.py",
                "description": "Detailed description of the file's purpose",
                "programming_language": "python",
                "dependencies": ["path/to/dependency1.py", "path/to/dependency2.py"]
            },
            {
                "operation_type": "delete_file",
                "filepath": "path/to/file/to/delete.py",
                "reason": "Explanation of why this file should be deleted"
            },
            {
                "operation_type": "delete_folder", 
                "folderpath": "path/to/folder/to/delete",
                "reason": "Explanation of why this folder should be deleted"
            },
            {
                "operation_type": "rename_file",
                "old_filepath": "path/to/old/name.py",
                "new_filepath": "path/to/new/name.py",
                "reason": "Explanation of why this file should be renamed"
            },
            {
                "operation_type": "rename_folder",
                "old_folderpath": "path/to/old/folder",
                "new_folderpath": "path/to/new/folder",
                "reason": "Explanation of why this folder should be renamed"
            },
            {
                "operation_type": "move_file",
                "source_filepath": "path/to/source/file.py",
                "target_filepath": "path/to/target/location/file.py",
                "reason": "Explanation of why this file should be moved"
            },
            {
                "operation_type": "move_folder",
                "source_folderpath": "path/to/source/folder",
                "target_folderpath": "path/to/target/location/folder",
                "reason": "Explanation of why this folder should be moved"
            }
        ]
    }
    
    If no filesystem operations are needed, set "requires_fs_operations" to false and provide an empty operations array.
    
    The operations should be listed in a logical execution order, considering dependencies (e.g., create folders before adding files to them).
    
    Each operation must include all required fields for its type. Provide detailed descriptions and reasons that explain the rationale.
    For new files, include programming language and dependencies on other files.

    NOTES ON EMPTY FOLDERS:
    - When adding a folder with "add_folder", you can specify "is_empty": true to explicitly create an empty folder
    - A folder containing only other folders is NOT considered empty
    - You can use "add_file_to_empty_folder" to add a file to an existing empty folder
    - When creating nested empty folders, make sure to create the parent folders first before creating the child folders

    You should only add/use empty folders if you are setting up a placeholder folder or folders, for example for a dataset, but do not have the content for the things to put in the folder. 
    The only time this should apply is if you are setting up a placeholder for a dataset or external data source.

    NEVER nest your code in ``` tags (like the format ```<language> <code>```), just only output the code text.
    """

    # Get model's analysis of filesystem operations
    response = call_llm(
        developer_prompt=developer_prompt,
        user_prompt=combined_context,
        reasoning_effort="high"
    )
    
    print(f"[DBG DEBUG] ============= FILESYSTEM OPERATIONS RESPONSE =============\n{response}\n============= END FILESYSTEM OPERATIONS RESPONSE =============")
    
    try:
        parsed_response = json.loads(response.strip())
        validate_fs_operations(parsed_response)
        return parsed_response
    except (json.JSONDecodeError, ValueError) as e:
        print(f"Warning: Invalid filesystem operations format - {str(e)}")
        return {
            "requires_fs_operations": False,
            "operations": []
        }

def validate_fs_operations(operations_json):
    """
    Validates the structure of the filesystem operations JSON.
    Raises ValueError if invalid.
    """
    if not isinstance(operations_json, dict):
        raise ValueError("Response must be a JSON object")
        
    if "requires_fs_operations" not in operations_json:
        raise ValueError("Response must contain 'requires_fs_operations' field")
        
    if not isinstance(operations_json["requires_fs_operations"], bool):
        raise ValueError("'requires_fs_operations' must be a boolean")
        
    if "operations" not in operations_json or not isinstance(operations_json["operations"], list):
        raise ValueError("Response must contain 'operations' array")
    
    # Only validate operations if filesystem operations are required
    if operations_json["requires_fs_operations"]:
        for op in operations_json["operations"]:
            if "operation_type" not in op:
                raise ValueError("Each operation must have an 'operation_type'")
                
            # Validate required fields based on operation type
            if op["operation_type"] == "add_file":
                required_fields = ["filepath", "description", "programming_language"]
            elif op["operation_type"] == "add_folder":
                required_fields = ["folderpath", "description"]
                # is_empty is optional
            elif op["operation_type"] == "add_file_to_empty_folder":
                required_fields = ["filepath", "description", "programming_language"]
            elif op["operation_type"] == "delete_file":
                required_fields = ["filepath", "reason"]
            elif op["operation_type"] == "delete_folder":
                required_fields = ["folderpath", "reason"]
            elif op["operation_type"] == "rename_file":
                required_fields = ["old_filepath", "new_filepath", "reason"]
            elif op["operation_type"] == "rename_folder":
                required_fields = ["old_folderpath", "new_folderpath", "reason"]
            elif op["operation_type"] == "move_file":
                required_fields = ["source_filepath", "target_filepath", "reason"]
            elif op["operation_type"] == "move_folder":
                required_fields = ["source_folderpath", "target_folderpath", "reason"]
            else:
                raise ValueError(f"Unknown operation type: {op['operation_type']}")
                
            for field in required_fields:
                if field not in op:
                    raise ValueError(f"Operation of type '{op['operation_type']}' missing required field: '{field}'")

def execute_fs_operations(dag, codebase_structure, fs_operations):
    """
    Executes the filesystem operations specified in the operations JSON.
    Updates the dag and codebase_structure accordingly.
    
    Args:
        dag: The directed acyclic graph representing the codebase
        codebase_structure: The structure of the codebase
        fs_operations: JSON object with filesystem operations to execute
        
    Returns:
        tuple: (updated_dag, updated_codebase_structure, fs_summary)
    """
    if not fs_operations["requires_fs_operations"]:
        return dag, codebase_structure, None
        
    # Keep a copy of original DAG for import updating later
    original_dag = dag.copy()
    
    updated_dag = dag.copy()
    updated_structure = codebase_structure.copy()
    
    # Track operation summaries
    operation_summaries = []
    
    # Track if any move operations occurred
    has_move_operations = False
    
    for operation in fs_operations["operations"]:
        op_type = operation["operation_type"]
        
        # Create a summary of this operation
        summary = {"type": op_type}
        
        if op_type == "add_file":
            add_file_to_codebase(updated_dag, updated_structure, operation)
            summary["file"] = operation["filepath"]
            summary["description"] = operation["description"]
        elif op_type == "add_folder":
            add_folder_to_codebase(updated_structure, operation)
            summary["folder"] = operation["folderpath"]
            summary["description"] = operation["description"]
        elif op_type == "add_file_to_empty_folder":
            add_file_to_empty_folder(updated_dag, updated_structure, operation)
            summary["file"] = operation["filepath"]
            summary["description"] = operation["description"]
        elif op_type == "delete_file":
            delete_file_from_codebase(updated_dag, updated_structure, operation)
            summary["file"] = operation["filepath"]
            summary["reason"] = operation["reason"]
        elif op_type == "delete_folder":
            delete_folder_from_codebase(updated_dag, updated_structure, operation)
            summary["folder"] = operation["folderpath"]
            summary["reason"] = operation["reason"]
        elif op_type == "rename_file":
            rename_file_in_codebase(updated_dag, updated_structure, operation)
            summary["old_file"] = operation["old_filepath"]
            summary["new_file"] = operation["new_filepath"]
            summary["reason"] = operation["reason"]
        elif op_type == "rename_folder":
            rename_folder_in_codebase(updated_dag, updated_structure, operation)
            summary["old_folder"] = operation["old_folderpath"]
            summary["new_folder"] = operation["new_folderpath"]
            summary["reason"] = operation["reason"]
        elif op_type == "move_file":
            move_file_in_codebase(updated_dag, updated_structure, operation)
            summary["source_file"] = operation["source_filepath"]
            summary["target_file"] = operation["target_filepath"]
            summary["reason"] = operation["reason"]
            has_move_operations = True
        elif op_type == "move_folder":
            move_folder_in_codebase(updated_dag, updated_structure, operation)
            summary["source_folder"] = operation["source_folderpath"]
            summary["target_folder"] = operation["target_folderpath"]
            summary["reason"] = operation["reason"]
            has_move_operations = True
            
        operation_summaries.append(summary)
    
    # Create a complete summary of filesystem operations
    fs_summary = {
        "total_operations": len(operation_summaries),
        "operations": operation_summaries
    }
    
    # Update imports if there were move operations and auto_import_updater is available
    if has_move_operations and AUTO_IMPORT_UPDATER_AVAILABLE:
        print("\n[UPDATE IMPORTS] Updating import statements after file moves...")
        try:
            # Use auto_import_updater to update import statements in affected files
            updated_dag = auto_import_updater.process_file_moves(original_dag, updated_dag, updated_structure)
            fs_summary["import_statements_updated"] = True
            print("[UPDATE IMPORTS] Successfully updated import statements")
        except Exception as e:
            print(f"[UPDATE IMPORTS] Error updating import statements: {str(e)}")
            fs_summary["import_statements_updated"] = False
    
    return updated_dag, updated_structure, fs_summary

##################
# Add Operations
##################

def add_file_to_codebase(dag, codebase_structure, operation):
    """
    Adds a new file to the codebase.
    Uses implement_single_file from write_code.py to generate the file content.
    
    Args:
        dag: The directed acyclic graph representing the codebase
        codebase_structure: The structure of the codebase
        operation: The add_file operation details
    """
    filepath = operation["filepath"]
    description = operation["description"]
    language = operation["programming_language"]
    dependencies = operation.get("dependencies", [])
    
    # Print creating file info
    print(f"\n[CREATE FILE] {filepath}")
    print(f"Description: {description}")
    print(f"Language: {language}")
    if dependencies:
        print(f"Dependencies: {', '.join(dependencies)}")
    
    # Create a FileNode for implement_single_file
    file_node = FileNode(
        filepath=filepath,
        file_description=description,
        programming_language=language,
        dependencies=dependencies
    )
    
    # Initialize the file in the DAG
    dag[filepath] = {
        "info": file_node,
        "rawc": "",
        "rawc_lines": [],
    }
    
    # Generate the file content using implement_single_file
    implement_single_file(file_node, dag)
    #implement_single_file_with_filepath(file_node, dag, filepath)
    
    # Update the codebase structure
    add_to_structure(codebase_structure, filepath, {
        "filename": os.path.basename(filepath),
        "filepath": filepath,
        "description": description,
        "rawc": dag[filepath]["rawc"],
        "rawc_lines": dag[filepath]["rawc_lines"]
    })
    
    # Print file creation completed info
    lines_added = len(dag[filepath]["rawc_lines"])
    print(f"File created with {lines_added} lines")
    
    # Show a preview of the file (up to 10 lines)
    max_lines = 10
    preview_lines = dag[filepath]["rawc"][:max_lines]
    for line in preview_lines:
        print(f"+ {line}")
    if lines_added > max_lines:
        print(f"+ ... ({lines_added - max_lines} more lines)")

def add_folder_to_codebase(codebase_structure, operation):
    """
    Adds a new folder to the codebase structure.
    
    Args:
        codebase_structure: The structure of the codebase
        operation: The add_folder operation details
    """
    folderpath = operation["folderpath"]
    description = operation.get("description", "")
    is_empty = operation.get("is_empty", False)
    
    # Print folder creation info
    print(f"\n[CREATE FOLDER] {folderpath}")
    print(f"Description: {description}")
    if is_empty:
        print("Type: Empty folder")
    
    # Create folder in structure
    add_folder_to_structure(codebase_structure, folderpath)
    
    # If this is explicitly marked as an empty folder, add a marker
    if is_empty:
        # Add an entry to the folder to mark it as intentionally empty
        # Get the folder reference
        folder_ref = get_folder_from_structure(codebase_structure, folderpath)
        if folder_ref is not None:
            folder_ref["__empty_folder_info__"] = {
                "description": description,
                "is_empty": True
            }

def add_file_to_empty_folder(dag, codebase_structure, operation):
    """
    Adds a file to an existing empty folder.
    
    Args:
        dag: The directed acyclic graph representing the codebase
        codebase_structure: The structure of the codebase
        operation: The add_file_to_empty_folder operation details
    """
    filepath = operation["filepath"]
    description = operation["description"]
    language = operation["programming_language"]
    dependencies = operation.get("dependencies", [])
    
    # Create a FileNode for implement_single_file
    file_node = FileNode(
        filepath=filepath,
        file_description=description,
        programming_language=language,
        dependencies=dependencies
    )
    
    # Initialize the file in the DAG
    dag[filepath] = {
        "info": file_node,
        "rawc": "",
        "rawc_lines": [],
    }
    
    # Generate the file content using implement_single_file
    implement_single_file(file_node, dag)
    
    # Update the codebase structure
    add_to_structure(codebase_structure, filepath, {
        "filename": os.path.basename(filepath),
        "filepath": filepath,
        "description": description,
        "rawc": dag[filepath]["rawc"],
        "rawc_lines": dag[filepath]["rawc_lines"]
    })
    
    # Check if folder was marked as empty and remove the marker
    folder_path = os.path.dirname(filepath)
    folder_ref = get_folder_from_structure(codebase_structure, folder_path)
    if folder_ref is not None and "__empty_folder_info__" in folder_ref:
        del folder_ref["__empty_folder_info__"]

##################
# Delete Operations
##################

def delete_file_from_codebase(dag, codebase_structure, operation):
    """
    Deletes a file from the codebase.
    
    Args:
        dag: The directed acyclic graph representing the codebase
        codebase_structure: The structure of the codebase
        operation: The delete_file operation details
    """
    filepath = operation["filepath"]
    reason = operation.get("reason", "")
    
    # Print file deletion info
    print(f"\n[DELETE FILE] {filepath}")
    if reason:
        print(f"Reason: {reason}")
    
    # Get file content before deletion for display
    if filepath in dag and "rawc_lines" in dag[filepath]:
        lines = dag[filepath]["rawc_lines"]
        line_count = len(lines)
        max_lines = 10
        
        print(f"Deleting file with {line_count} lines")
        # Show a preview of the deleted file (up to 10 lines)
        for line in lines[:max_lines]:
            print(f"- {line}")
        if line_count > max_lines:
            print(f"- ... ({line_count - max_lines} more lines)")
    
    # Remove from DAG
    if filepath in dag:
        del dag[filepath]
    
    # Remove from structure
    remove_from_structure(codebase_structure, filepath)

def delete_folder_from_codebase(dag, codebase_structure, operation):
    """
    Deletes a folder and all its contents from the codebase.
    
    Args:
        dag: The directed acyclic graph representing the codebase
        codebase_structure: The structure of the codebase
        operation: The delete_folder operation details
    """
    folderpath = operation["folderpath"]
    reason = operation.get("reason", "")
    
    # Print folder deletion info
    print(f"\n[DELETE FOLDER] {folderpath}")
    if reason:
        print(f"Reason: {reason}")
    
    # Find all files in this folder
    files_to_delete = []
    for filepath in dag.keys():
        if filepath.startswith(folderpath + "/"):
            files_to_delete.append(filepath)
    
    # Print info about files being deleted
    if files_to_delete:
        print(f"Deleting folder containing {len(files_to_delete)} files:")
        for filepath in files_to_delete[:10]:  # Show first 10 files
            print(f"  - {filepath}")
        if len(files_to_delete) > 10:
            print(f"  - ... ({len(files_to_delete) - 10} more files)")
    else:
        print("Folder is empty or contains only directories")
    
    # Remove all files from DAG
    for filepath in files_to_delete:
        if filepath in dag:
            del dag[filepath]
    
    # Remove folder from structure
    remove_folder_from_structure(codebase_structure, folderpath)

##################
# Rename Operations
##################

def rename_file_in_codebase(dag, codebase_structure, operation):
    """
    Renames a file in the codebase.
    
    Args:
        dag: The directed acyclic graph representing the codebase
        codebase_structure: The structure of the codebase
        operation: The rename_file operation details
    """
    old_filepath = operation["old_filepath"]
    new_filepath = operation["new_filepath"]
    reason = operation.get("reason", "")
    
    # Print rename info
    print(f"\n[RENAME FILE] {old_filepath} → {new_filepath}")
    if reason:
        print(f"Reason: {reason}")
    
    # Check if old file exists
    if old_filepath in dag:
        # Print file info
        if "rawc_lines" in dag[old_filepath]:
            line_count = len(dag[old_filepath]["rawc_lines"])
            print(f"Renamed file with {line_count} lines")
        
        # Copy the file data
        dag[new_filepath] = dag[old_filepath].copy()
        
        # Update filepath in info if it exists
        if "info" in dag[new_filepath]:
            dag[new_filepath]["info"].filepath = new_filepath
        
        # Delete the old file
        del dag[old_filepath]
        
        # Update structure
        file_data = get_from_structure(codebase_structure, old_filepath)
        if file_data:
            # Update filename
            file_data["filename"] = os.path.basename(new_filepath)
            file_data["filepath"] = new_filepath
            
            # Remove old and add new
            remove_from_structure(codebase_structure, old_filepath)
            add_to_structure(codebase_structure, new_filepath, file_data)

def rename_folder_in_codebase(dag, codebase_structure, operation):
    """
    Renames a folder in the codebase.
    
    Args:
        dag: The directed acyclic graph representing the codebase
        codebase_structure: The structure of the codebase
        operation: The rename_folder operation details
    """
    old_folderpath = operation["old_folderpath"]
    new_folderpath = operation["new_folderpath"]
    reason = operation.get("reason", "")
    
    # Print rename info
    print(f"\n[RENAME FOLDER] {old_folderpath} → {new_folderpath}")
    if reason:
        print(f"Reason: {reason}")
    
    # Find all files in this folder
    files_to_rename = {}
    for filepath in list(dag.keys()):
        if filepath.startswith(old_folderpath + "/"):
            new_path = filepath.replace(old_folderpath, new_folderpath, 1)
            files_to_rename[filepath] = new_path
    
    # Print files being renamed
    if files_to_rename:
        print(f"Renaming folder containing {len(files_to_rename)} files:")
        for i, (old_path, new_path) in enumerate(list(files_to_rename.items())[:10]):
            print(f"  - {old_path} → {new_path}")
        if len(files_to_rename) > 10:
            print(f"  - ... ({len(files_to_rename) - 10} more files)")
    else:
        print("Folder is empty or contains only directories")
    
    # Rename all files
    for old_path, new_path in files_to_rename.items():
        if old_path in dag:
            # Copy the file data
            dag[new_path] = dag[old_path].copy()
            
            # Update filepath in info if it exists
            if "info" in dag[new_path]:
                dag[new_path]["info"].filepath = new_path
            
            # Delete the old file
            del dag[old_path]
    
    # Rename folder in structure
    folder_data = get_folder_from_structure(codebase_structure, old_folderpath)
    if folder_data:
        remove_folder_from_structure(codebase_structure, old_folderpath)
        add_folder_with_contents(codebase_structure, new_folderpath, folder_data)

##################
# Move Operations
##################

def move_file_in_codebase(dag, codebase_structure, operation):
    """
    Moves a file to a new location in the codebase.
    
    Args:
        dag: The directed acyclic graph representing the codebase
        codebase_structure: The structure of the codebase
        operation: The move_file operation details
    """
    source_filepath = operation["source_filepath"]
    target_filepath = operation["target_filepath"]
    reason = operation.get("reason", "")
    
    # Print move info
    print(f"\n[MOVE FILE] {source_filepath} → {target_filepath}")
    if reason:
        print(f"Reason: {reason}")
    
    # Check if source file exists
    if source_filepath in dag:
        # Print file info
        if "rawc_lines" in dag[source_filepath]:
            line_count = len(dag[source_filepath]["rawc_lines"])
            print(f"Moving file with {line_count} lines")
        
        # Copy the file data
        dag[target_filepath] = dag[source_filepath].copy()
        
        # Update filepath in info if it exists
        if "info" in dag[target_filepath]:
            dag[target_filepath]["info"].filepath = target_filepath
        
        # Delete the source file
        del dag[source_filepath]
        
        # Update structure
        file_data = get_from_structure(codebase_structure, source_filepath)
        if file_data:
            # Update filename and filepath
            file_data["filename"] = os.path.basename(target_filepath)
            file_data["filepath"] = target_filepath
            
            # Remove source and add target
            remove_from_structure(codebase_structure, source_filepath)
            add_to_structure(codebase_structure, target_filepath, file_data)

def move_folder_in_codebase(dag, codebase_structure, operation):
    """
    Moves a folder to a new location in the codebase.
    
    Args:
        dag: The directed acyclic graph representing the codebase
        codebase_structure: The structure of the codebase
        operation: The move_folder operation details
    """
    source_folderpath = operation["source_folderpath"]
    target_folderpath = operation["target_folderpath"]
    reason = operation.get("reason", "")
    
    # Print move info
    print(f"\n[MOVE FOLDER] {source_folderpath} → {target_folderpath}")
    if reason:
        print(f"Reason: {reason}")
    
    # Find all files in this folder
    files_to_move = {}
    for filepath in list(dag.keys()):
        if filepath.startswith(source_folderpath + "/"):
            new_path = filepath.replace(source_folderpath, target_folderpath, 1)
            files_to_move[filepath] = new_path
    
    # Print files being moved
    if files_to_move:
        print(f"Moving folder containing {len(files_to_move)} files:")
        for i, (old_path, new_path) in enumerate(list(files_to_move.items())[:10]):
            print(f"  - {old_path} → {new_path}")
        if len(files_to_move) > 10:
            print(f"  - ... ({len(files_to_move) - 10} more files)")
    else:
        print("Folder is empty or contains only directories")
    
    # Move all files
    for old_path, new_path in files_to_move.items():
        if old_path in dag:
            # Copy the file data
            dag[new_path] = dag[old_path].copy()
            
            # Update filepath in info if it exists
            if "info" in dag[new_path]:
                dag[new_path]["info"].filepath = new_path
            
            # Delete the old file
            del dag[old_path]
    
    # Move folder in structure
    folder_data = get_folder_from_structure(codebase_structure, source_folderpath)
    if folder_data:
        remove_folder_from_structure(codebase_structure, source_folderpath)
        add_folder_with_contents(codebase_structure, target_folderpath, folder_data)

##################
# Structure Helper Functions
##################

def add_to_structure(structure, filepath, data):
    """
    Adds a file to the codebase structure.
    Creates parent directories if they don't exist.
    
    Args:
        structure: The codebase structure
        filepath: Path to the file
        data: File data to add
    """
    segments = filepath.split("/")
    filename = segments.pop()
    current = structure
    
    # Create parent directories
    for segment in segments:
        if segment not in current:
            current[segment] = {}
        current = current[segment]
    
    # Add file data
    current[filename] = data

def remove_from_structure(structure, filepath):
    """
    Removes a file from the codebase structure.
    
    Args:
        structure: The codebase structure
        filepath: Path to the file
    """
    segments = filepath.split("/")
    filename = segments.pop()
    current = structure
    
    # Navigate to parent directory
    for segment in segments:
        if segment not in current:
            return  # Path doesn't exist
        current = current[segment]
    
    # Remove file
    if filename in current:
        del current[filename]

def get_from_structure(structure, filepath):
    """
    Gets file data from the codebase structure.
    
    Args:
        structure: The codebase structure
        filepath: Path to the file
        
    Returns:
        dict: File data or None if not found
    """
    segments = filepath.split("/")
    current = structure
    
    # Navigate to file
    for segment in segments:
        if segment not in current:
            return None
        current = current[segment]
    
    return current

def add_folder_to_structure(structure, folderpath):
    """
    Adds a folder to the codebase structure.
    Creates parent directories if they don't exist.
    
    Args:
        structure: The codebase structure
        folderpath: Path to the folder
    """
    # Normalize path to remove any trailing slashes
    if folderpath.endswith("/"):
        folderpath = folderpath[:-1]
        
    segments = folderpath.split("/")
    current = structure
    
    # Create directory path
    for segment in segments:
        if not segment:  # Skip empty segments (could happen with multiple slashes)
            continue
            
        if segment not in current:
            current[segment] = {}
        current = current[segment]
        
    return current  # Return reference to the created folder

def remove_folder_from_structure(structure, folderpath):
    """
    Removes a folder from the codebase structure.
    
    Args:
        structure: The codebase structure
        folderpath: Path to the folder
    """
    segments = folderpath.split("/")
    
    # Special case for root level folder
    if len(segments) == 1:
        if segments[0] in structure:
            del structure[segments[0]]
        return
    
    parent_segments = segments[:-1]
    folder_name = segments[-1]
    current = structure
    
    # Navigate to parent directory
    for segment in parent_segments:
        if segment not in current:
            return  # Path doesn't exist
        current = current[segment]
    
    # Remove folder
    if folder_name in current:
        del current[folder_name]

def get_folder_from_structure(structure, folderpath):
    """
    Gets folder data from the codebase structure.
    
    Args:
        structure: The codebase structure
        folderpath: Path to the folder
        
    Returns:
        dict: Folder data or None if not found
    """
    segments = folderpath.split("/")
    current = structure
    
    # Navigate to folder
    for segment in segments:
        if segment not in current:
            return None
        current = current[segment]
    
    return current

def add_folder_with_contents(structure, folderpath, folder_data):
    """
    Adds a folder with all its contents to the codebase structure.
    
    Args:
        structure: The codebase structure
        folderpath: Path to the folder
        folder_data: Folder data to add
    """
    segments = folderpath.split("/")
    
    # Special case for root level folder
    if len(segments) == 1:
        structure[segments[0]] = folder_data
        return
    
    parent_segments = segments[:-1]
    folder_name = segments[-1]
    current = structure
    
    # Navigate to parent directory
    for segment in parent_segments:
        if segment not in current:
            current[segment] = {}
        current = current[segment]
    
    # Add folder
    current[folder_name] = folder_data 