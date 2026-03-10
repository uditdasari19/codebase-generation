from models import call_llm
from utils.cbdbg.structuring import generate_codebase_structure_brief
from utils.cbdbg.edit_code import perform_file_edits
from utils.cbdbg.fs_operations import detect_fs_operations, execute_fs_operations
from utils.cbdbg.qna import create_implementation_overview
import logging

##################
# F-FLOW
##################

def f_flow(dag, codebase_structure, user_edit_prompt, follow_up_questions=None, user_responses=None, base_dir=None):
    """
    Implementation of the F-FLOW once the prompt is either fully specific
    or the user told us to figure out missing parts.
    
    Returns:
        dict: A summary of the edits made to the codebase
    """
    # Step 1: Detect if filesystem operations (add/remove/rename/move files/folders) are needed
    fs_operations = detect_fs_operations(dag, codebase_structure, user_edit_prompt, follow_up_questions, user_responses)
    
    # Step 2: Execute filesystem operations if needed
    fs_summary = None
    if fs_operations["requires_fs_operations"]:
        logging.info(f"[DBG DEBUG] ============= FILESYSTEM OPERATIONS DETECTED =============\n{fs_operations}\n============= END FILESYSTEM OPERATIONS =============")
        dag, codebase_structure, fs_summary = execute_fs_operations(dag, codebase_structure, fs_operations)
        sync_file_operations_from_dag(dag, base_dir = base_dir)
    
    # Step 3: Proceed with regular file edits
    files_and_deps = pick_files_to_edit(codebase_structure, user_edit_prompt, follow_up_questions, user_responses)
    logging.info(f"[DBG DEBUG] ============= FILES AND DEPENDENCIES =============\n{files_and_deps}\n============= END FILES AND DEPENDENCIES =============")
    file_summaries, dag, codebase_structure = perform_file_edits(dag=dag, codebase_structure=codebase_structure, user_edit_prompt=user_edit_prompt, files_and_deps=files_and_deps, base_dir=base_dir)
    

    # Prepare a summary of all edits
    edit_summary = {
        "filesystem_operations": fs_summary if fs_summary else "No filesystem operations performed",
        "edited_files": file_summaries,
        "total_files_edited": len(files_and_deps.get("files", [])),
        "edit_request": user_edit_prompt
    }
    
    return edit_summary, dag, codebase_structure

##################
# Insert Code Function
##################

def insert_code(dag, codebase_structure, filepath, insert_point, new_code):
    """
    Inserts new code at a specific insertion point in a file without replacing any existing code.
    The function will include 20 lines before and after the insertion point as context.
    The insertion preserves all surrounding content, with content below simply being
    displaced downwards.
    
    Args:
        dag: The directed acyclic graph representing the codebase
        codebase_structure: The structure of the codebase
        filepath: Path to the file to edit
        insert_point: Line number where code should be inserted (0-based)
        new_code: Code to insert (string or list of lines)
        
    Returns:
        dict: A summary of the insertion operation
    """
    from utils.cbdbg.complete_edit import get_code_from_dag_or_structure_modified
    
    # Get the current file content
    original_rawc, original_lines = get_code_from_dag_or_structure_modified(dag, codebase_structure, filepath)
    
    # Validate insert point
    if not original_lines:
        # Empty file case
        insert_point = 0
    else:
        insert_point = max(0, min(insert_point, len(original_lines)))
    
    # Convert new code to list format if it's a string
    new_code_lines = new_code if isinstance(new_code, list) else new_code.splitlines()
    
    # Direct insertion approach that preserves all content
    # This is simpler and more reliable than using the replacement function
    updated_lines = original_lines[:insert_point] + new_code_lines + original_lines[insert_point:]
    updated_code = "\n".join(updated_lines)
    
    # Update the code in both structures
    from utils.cbdbg.complete_formatting import update_code_in_dag_and_structure_modified
    update_code_in_dag_and_structure_modified(dag, codebase_structure, filepath, updated_code, updated_lines)
    
    # Print streaming changes info
    print(f"\n[INSERT] {filepath} at line {insert_point}")
    print(f"Lines added: {len(new_code_lines)}")
    
    # Show the actual insertion (up to 10 lines to keep output reasonable)
    max_lines = 10
    for i, line in enumerate(new_code_lines[:max_lines]):
        print(f"+ {line}")
    if len(new_code_lines) > max_lines:
        print(f"+ ... ({len(new_code_lines) - max_lines} more lines)")
    
    # Return a summary of the operation
    return {
        "filepath": filepath,
        "insertion_point": insert_point,
        "lines_added": len(new_code_lines),
        "summary": f"Inserted {len(new_code_lines)} new lines at line {insert_point}"
    }


##################
# Pick Files to Edit
##################

def pick_files_to_edit(codebase_structure, user_edit_prompt, follow_up_questions=None, user_responses=None):
    """
    Calls the model to pick which files to edit and the dependencies among them.
    Returns a structured list/dict of selected files and their dependencies.
    
    Args:
        codebase_structure: The structure of the codebase
        user_edit_prompt: The user's edit/debug request
        follow_up_questions: List of follow-up questions asked to the user
        user_responses: List of user responses to follow-up questions
        
    Returns:
        dict: JSON object with files to edit and their dependencies
    """
    if not follow_up_questions:
        follow_up_questions = []
    if not user_responses:
        user_responses = []

    combined_context = "DEBUG/EDIT REQUEST:\n" + user_edit_prompt + "\n\n"
    
    # If we have follow-up Q&A, generate a detailed implementation overview
    if follow_up_questions:
        implementation_overview = create_implementation_overview(
            follow_up_questions, 
            user_responses, 
            user_edit_prompt,
            codebase_structure
        )
        combined_context += "IMPLEMENTATION OVERVIEW:\n" + implementation_overview + "\n\n"
        
        # Removed the original Q&A since we have the comprehensive implementation overview
    
    combined_context += "CODEBASE:\n" + generate_codebase_structure_brief(codebase_structure)

    developer_prompt = (
        """
        You are a codebase editor that is given a debug/edit request, implementation overview, and a codebase,
        which contains the composition of a codebase and a summary of each file (it also includes 
        the filepaths of each file in the codebase, which is crucial for your decision making). 
        
        The various parts of the input are:
        - DEBUG/EDIT REQUEST: The request containing information on the changes or patches desired
        - IMPLEMENTATION OVERVIEW: A detailed plan that explains how to implement the changes
        - CODEBASE: Structure of the codebase with file summaries
        
        The IMPLEMENTATION OVERVIEW is the most important part as it provides a concrete implementation plan
        with all necessary details. Prioritize this information when choosing files to edit.
        
        You will receive the information in the following format:
        DEBUG/EDIT REQUEST:
        <debug/edit request>
        IMPLEMENTATION OVERVIEW:
        <implementation overview>
        CODEBASE:
        <codebase>

        You should decide which files in the codebase need editing based on the user's edit request. The
        given summaries should serve as context on each file to determine if it is to be edited or not.
        You should also consider the dependencies among files, i.e., if changes in one file must happen
        before changes in another. This can be determined from the summary, which includes information
        on any file imports from the file. If you are suggesting a file be edited, and expect the edit
        will change how another file, which imports the file to be edited, uses the import of the file
        after edits (e.g., a function header is changed for a function being imported and used in another file),
        then the file also requires edits and is dependent on the source file being edited.
        
        Note that any filesystem operations like creating, deleting, renaming, or moving files/folders have
        already been handled at this point. Focus only on the content changes needed for existing files.
    
        Output a structured JSON object indicating the files to edit by providing their filepaths, plus any
        dependencies among them. The JSON object should have the following format:
        {
            "files": ["filepath1", "filepath2", ...],
            "dependencies": {
                "filepath1": ["filepath2", ...],
                "filepath2": ["filepath3", ...],
            }
        }
        Do not deviate from this format or output anything else. You are allowed to output as few or as 
        many files to edit as necessary.

        NEVER nest your code in ``` tags (like the format ```<language> <code>```), just only output the code text.
        """
    )

    response = call_llm(
        developer_prompt=developer_prompt,
        user_prompt=combined_context,
        reasoning_effort="high"
    )
    print(f"[DBG DEBUG] ============= PICK FILES TO EDIT RESPONSE =============\n{response}\n============= END PICK FILES TO EDIT RESPONSE =============")
    return parse_files_and_deps_response(response)

##################
# Parse Files and Deps Response
##################

def parse_files_and_deps_response(response):
    """
    Parses the model's JSON output describing files to edit and their dependencies
    into a Python dictionary.
    
    Expected format:
    {
        "files": ["filepath1", "filepath2", ...],
        "dependencies": {
            "filepath1": ["filepath2", ...],
            "filepath2": ["filepath3", ...],
        }
    }
    """
    try:
        import json
        parsed = json.loads(response.strip())
        
        # Validate expected structure
        if not isinstance(parsed, dict):
            raise ValueError("Response must be a JSON object")
            
        if "files" not in parsed or not isinstance(parsed["files"], list):
            raise ValueError("Response must contain 'files' array")
            
        if "dependencies" not in parsed or not isinstance(parsed["dependencies"], dict):
            raise ValueError("Response must contain 'dependencies' object")
            
        # Validate all entries are strings
        for filepath in parsed["files"]:
            if not isinstance(filepath, str):
                raise ValueError("All file paths must be strings")
                
        for source, deps in parsed["dependencies"].items():
            if not isinstance(source, str) or not isinstance(deps, list):
                raise ValueError("Dependencies must be string -> string[] mapping")
            for dep in deps:
                if not isinstance(dep, str):
                    raise ValueError("All dependency paths must be strings")
        print(f"[DBG DEBUG] ============= PARSED FILES AND DEPENDENCIES =============\n{parsed}\n============= END PARSED FILES AND DEPENDENCIES =============")
        return parsed
        
    except json.JSONDecodeError:
        # If JSON parsing fails, return empty structure
        return {
            "files": [],
            "dependencies": {}
        }
    except ValueError as e:
        # If validation fails, return empty structure
        print(f"Warning: Invalid response format - {str(e)}")
        return {
            "files": [],
            "dependencies": {}
        }

import os

def sync_file_operations_from_dag(dag, base_dir):
    """
    Synchronizes files on disk based on the DAG representation.
    
    Args:
        dag: Dictionary containing file information and contents
        base_dir: Base directory path where files should be synchronized
    """
    # Directories to preserve (not delete)
    preserved_dirs = ['.cb_metadata', 'timemachine_logs', 'watcher_logs', 'wireframe_output']
    
    # Step 1: Get all existing files in base_dir
    existing_files = []
    for root, dirs, files in os.walk(base_dir):
        # Filter out preserved directories
        dirs[:] = [d for d in dirs if d not in preserved_dirs]
        
        for file in files:
            rel_path = os.path.relpath(os.path.join(root, file), base_dir)
            existing_files.append(rel_path)
    
    # Step 2: Write/update files from DAG
    dag_files = []
    for filepath in dag:
        # Skip files without raw content
        if 'rawc' not in dag[filepath] or not dag[filepath]['rawc']:
            print(f"Skipping {filepath} - no raw content available")
            continue
            
        dag_files.append(filepath)
        full_path = os.path.join(base_dir, filepath)
        
        # Create directory if it doesn't exist
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        
        # Write file content
        with open(full_path, 'w') as f:
            f.write(dag[filepath]['rawc'])
        print(f"Written: {filepath}")
    
    # Step 3: Remove files that exist on disk but not in DAG
    files_to_remove = [f for f in existing_files if f not in dag_files]
    for filepath in files_to_remove:
        full_path = os.path.join(base_dir, filepath)
        try:
            os.remove(full_path)
            print(f"Removed: {filepath}")
        except Exception as e:
            print(f"Error removing {filepath}: {str(e)}")
    
    # Step 4: Remove empty directories (except preserved ones)
    for root, dirs, files in os.walk(base_dir, topdown=False):
        for dir_name in dirs:
            dir_path = os.path.join(root, dir_name)
            rel_dir = os.path.relpath(dir_path, base_dir)
            
            # Skip preserved directories
            if any(rel_dir == pdir or rel_dir.startswith(f"{pdir}/") for pdir in preserved_dirs):
                continue
                
            # Remove if empty
            if not os.listdir(dir_path):
                os.rmdir(dir_path)
                print(f"Removed empty directory: {rel_dir}")
    
    print(f"Synchronization complete. {len(dag_files)} files written, {len(files_to_remove)} files removed.")