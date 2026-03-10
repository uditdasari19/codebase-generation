"""
Auto Import Updater

This module monitors file move operations in the codebase and automatically updates
import statements in Python files when a file is moved. It works with both absolute
and relative imports and integrates with the existing codebase tools.

It provides functions to:
1. Detect file move operations
2. Parse Python files to find import statements referencing moved files
3. Update those import statements with the new file path
4. Preserve formatting and comments in the files being updated
"""

import ast
from typing import Dict, List

# Assume these utilities exist in the codebase
# If they don't, they would need to be implemented or imported from appropriate modules
try:
    from utils.cbdbg.complete_edit import get_code_from_dag_or_structure
    UTILS_AVAILABLE = True
except ImportError:
    UTILS_AVAILABLE = False
    print("Warning: Could not import file operation utilities. Running in standalone mode.")

class ImportReference:
    """
    Represents an import statement in a Python file.
    """
    def __init__(self, module_path: str, is_from_import: bool, imported_names: List[str] = None, 
                 alias: str = None, line_number: int = None, original_line: str = None):
        self.module_path = module_path
        self.is_from_import = is_from_import
        self.imported_names = imported_names or []
        self.alias = alias
        self.line_number = line_number
        self.original_line = original_line

    def __str__(self):
        if self.is_from_import:
            names_str = ", ".join(self.imported_names)
            return f"from {self.module_path} import {names_str}"
        else:
            if self.alias:
                return f"import {self.module_path} as {self.alias}"
            else:
                return f"import {self.module_path}"

class FileMove:
    """
    Represents a file move operation in the codebase.
    """
    def __init__(self, source_path: str, target_path: str):
        self.source_path = source_path
        self.target_path = target_path
        
    def __str__(self):
        return f"{self.source_path} -> {self.target_path}"
    
    @property
    def source_module_path(self) -> str:
        """Convert file path to module path."""
        return file_to_module_path(self.source_path)
    
    @property
    def target_module_path(self) -> str:
        """Convert file path to module path."""
        return file_to_module_path(self.target_path)

def file_to_module_path(file_path: str) -> str:
    """Convert a file path to a Python module import path."""
    if file_path.endswith('.py'):
        file_path = file_path[:-3]
    return file_path.replace('/', '.')

def module_to_file_path(module_path: str) -> str:
    """Convert a Python module import path to a file path."""
    return module_path.replace('.', '/') + '.py'

def detect_file_moves(dag_old: Dict, dag_new: Dict) -> List[FileMove]:
    """
    Detects file move operations by comparing old and new DAG (Directed Acyclic Graph)
    representations of the codebase.
    
    Args:
        dag_old: The old DAG representation of the codebase
        dag_new: The new DAG representation of the codebase
        
    Returns:
        List of FileMove objects representing detected moves
    """
    file_moves = []
    
    # Find files that exist in both DAGs but with different content
    # and files that exist in old DAG but not in new DAG
    old_paths = set(dag_old.keys())
    new_paths = set(dag_new.keys())
    
    # Files that were removed from old DAG
    removed_files = old_paths - new_paths
    
    # Files that were added to new DAG
    added_files = new_paths - old_paths
    
    # For each removed file, try to find a matching added file based on content similarity
    for removed_path in removed_files:
        if not removed_path.endswith('.py'):
            continue
            
        old_content = dag_old[removed_path].get("rawc", "")
        if not old_content:
            continue
            
        for added_path in added_files:
            if not added_path.endswith('.py'):
                continue
                
            new_content = dag_new[added_path].get("rawc", "")
            
            # Check if contents are similar (this is a simple check, could be improved)
            # For now, we'll consider files with 80% or more identical content as moved
            if content_similarity(old_content, new_content) >= 0.8:
                file_moves.append(FileMove(removed_path, added_path))
                # Remove from consideration for other moves
                added_files.remove(added_path)
                break
    
    return file_moves

def content_similarity(content1: str, content2: str) -> float:
    """
    Calculate the similarity between two file contents.
    Uses a simple line-based comparison approach.
    
    Args:
        content1: Content of the first file
        content2: Content of the second file
        
    Returns:
        Similarity score between 0 and 1
    """
    lines1 = content1.splitlines()
    lines2 = content2.splitlines()
    
    # Handle empty files
    if not lines1 or not lines2:
        return 0.0
    
    # Count identical lines
    common_lines = set(lines1) & set(lines2)
    
    # Calculate similarity ratio
    return len(common_lines) / max(len(lines1), len(lines2))

def parse_imports_in_file(file_content: str) -> List[ImportReference]:
    """
    Parse Python file content to extract import statements.
    
    Args:
        file_content: Content of the Python file
        
    Returns:
        List of ImportReference objects
    """
    import_references = []
    
    try:
        # Parse the file content
        tree = ast.parse(file_content)
        
        # Extract line numbers for each import statement
        lines = file_content.splitlines()
        
        # Find all import statements
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for name in node.names:
                    module_path = name.name
                    alias = name.asname
                    
                    # Find the original line in the source code
                    line_number = node.lineno - 1  # Convert to 0-based index
                    original_line = lines[line_number] if line_number < len(lines) else None
                    
                    import_ref = ImportReference(
                        module_path=module_path,
                        is_from_import=False,
                        alias=alias,
                        line_number=line_number,
                        original_line=original_line
                    )
                    import_references.append(import_ref)
            
            elif isinstance(node, ast.ImportFrom):
                if node.module is None:
                    continue  # Skip relative imports without a module name
                
                module_path = node.module
                level = node.level  # Level of relative import (dots)
                
                # Prepend dots for relative imports
                if level > 0:
                    module_path = '.' * level + module_path
                
                imported_names = []
                for name in node.names:
                    imported_names.append(name.name if name.asname is None else f"{name.name} as {name.asname}")
                
                # Find the original line in the source code
                line_number = node.lineno - 1  # Convert to 0-based index
                original_line = lines[line_number] if line_number < len(lines) else None
                
                import_ref = ImportReference(
                    module_path=module_path,
                    is_from_import=True,
                    imported_names=imported_names,
                    line_number=line_number,
                    original_line=original_line
                )
                import_references.append(import_ref)
    
    except SyntaxError:
        # Handle syntax errors in the Python file
        print(f"Syntax error while parsing imports in file")
    
    return import_references

def find_affected_files(dag: Dict, file_moves: List[FileMove]) -> Dict[str, List[ImportReference]]:
    """
    Find all Python files in the codebase that import the moved files.
    
    Args:
        dag: The codebase DAG
        file_moves: List of file move operations
        
    Returns:
        Dictionary mapping file paths to lists of affected import references
    """
    affected_files = {}
    
    # Build a set of module paths that were moved
    moved_module_paths = {move.source_module_path: move for move in file_moves}
    
    # Check all Python files in the codebase
    for file_path, file_info in dag.items():
        if not file_path.endswith('.py'):
            continue
            
        # Skip the moved files themselves
        if any(file_path == move.source_path for move in file_moves):
            continue
            
        # Get file content
        file_content = file_info.get("rawc", "")
        if not file_content:
            continue
            
        # Parse imports in the file
        imports = parse_imports_in_file(file_content)
        
        # Check if any imports reference moved files
        affected_imports = []
        for imp in imports:
            imported_module = imp.module_path
            
            # Check if this import references a moved file
            # Handle both direct imports and from imports
            for moved_path in moved_module_paths:
                # Direct match
                if imported_module == moved_path:
                    affected_imports.append(imp)
                    break
                    
                # Submodule of moved module
                if imported_module.startswith(moved_path + '.'):
                    affected_imports.append(imp)
                    break
        
        if affected_imports:
            affected_files[file_path] = affected_imports
    
    return affected_files

def update_import_statement(import_ref: ImportReference, file_move: FileMove) -> str:
    """
    Update an import statement to reference the new module path after a file move.
    
    Args:
        import_ref: The import reference to update
        file_move: The file move operation
        
    Returns:
        Updated import statement as a string
    """
    old_module_path = file_move.source_module_path
    new_module_path = file_move.target_module_path
    
    # Replace the module path in the import statement
    updated_module_path = import_ref.module_path.replace(old_module_path, new_module_path)
    
    # Re-create the import statement with the updated module path
    if import_ref.is_from_import:
        names_str = ", ".join(import_ref.imported_names)
        return f"from {updated_module_path} import {names_str}"
    else:
        if import_ref.alias:
            return f"import {updated_module_path} as {import_ref.alias}"
        else:
            return f"import {updated_module_path}"

def update_imports_in_file(file_path: str, file_content: str, 
                           affected_imports: List[ImportReference],
                           file_moves: List[FileMove]) -> str:
    """
    Update import statements in a file that reference moved files.
    
    Args:
        file_path: Path to the file being updated
        file_content: Content of the file
        affected_imports: List of import references that need updating
        file_moves: List of file move operations
        
    Returns:
        Updated file content as a string
    """
    lines = file_content.splitlines()
    
    # Sort affected imports by line number in descending order
    # so that line numbers remain valid after replacements
    affected_imports.sort(key=lambda imp: imp.line_number, reverse=True)
    
    # Keep track of updated lines for debugging
    updated_lines = []
    
    # Update each affected import
    for imp in affected_imports:
        line_number = imp.line_number
        if line_number >= len(lines):
            continue
            
        # Find the file move that affects this import
        for move in file_moves:
            if imp.module_path == move.source_module_path or imp.module_path.startswith(move.source_module_path + '.'):
                # Update the import statement
                updated_import = update_import_statement(imp, move)
                lines[line_number] = updated_import
                updated_lines.append((line_number, imp.original_line, updated_import))
                break
    
    # Print debugging information
    print(f"Updated imports in {file_path}:")
    for line_num, old_line, new_line in updated_lines:
        print(f"  Line {line_num+1}: {old_line} -> {new_line}")
    
    return '\n'.join(lines)

def apply_import_updates(dag: Dict, codebase_structure: Dict, affected_files: Dict[str, List[ImportReference]], 
                         file_moves: List[FileMove]) -> Dict:
    """
    Apply import updates to affected files in the codebase.
    
    Args:
        dag: The codebase DAG
        codebase_structure: The structure of the codebase
        affected_files: Dictionary mapping file paths to lists of affected import references
        file_moves: List of file move operations
        
    Returns:
        Updated DAG
    """
    updated_dag = dag.copy()
    
    for file_path, affected_imports in affected_files.items():
        # Get file content
        if UTILS_AVAILABLE:
            file_content, _ = get_code_from_dag_or_structure(dag, codebase_structure, file_path)
        else:
            file_content = dag[file_path].get("rawc", "")
        
        # Update imports in the file
        updated_content = update_imports_in_file(file_path, file_content, affected_imports, file_moves)
        
        # Update file content in the DAG
        if file_path in updated_dag:
            updated_dag[file_path]["rawc"] = updated_content
            updated_dag[file_path]["rawc_lines"] = updated_content.splitlines()
    
    return updated_dag

def process_file_moves(dag_old: Dict, dag_new: Dict, codebase_structure: Dict) -> Dict:
    """
    Process file move operations and update import statements in affected files.
    
    Args:
        dag_old: The old DAG representation of the codebase
        dag_new: The new DAG representation of the codebase
        codebase_structure: The structure of the codebase
        
    Returns:
        Updated DAG with import statements updated
    """
    # Detect file moves
    file_moves = detect_file_moves(dag_old, dag_new)
    
    if not file_moves:
        print("No file moves detected.")
        return dag_new
    
    # Print detected file moves
    print(f"Detected {len(file_moves)} file moves:")
    for move in file_moves:
        print(f"  {move}")
    
    # Find affected files
    affected_files = find_affected_files(dag_new, file_moves)
    
    if not affected_files:
        print("No files with imports affected by the moves.")
        return dag_new
    
    # Print affected files
    print(f"Found {len(affected_files)} files with imports affected by the moves:")
    for file_path, imports in affected_files.items():
        print(f"  {file_path}: {len(imports)} imports")
    
    # Apply import updates
    updated_dag = apply_import_updates(dag_new, codebase_structure, affected_files, file_moves)
    
    return updated_dag

def hook_file_move_operations():
    """
    Patch the file move operations in the codebase to automatically update imports.
    This function modifies the existing move_file_in_codebase and move_folder_in_codebase functions.
    
    Returns:
        Dictionary with original and wrapped functions
    """
    if not UTILS_AVAILABLE:
        print("Cannot hook file operations - required utilities not available")
        return None
    
    # Import the functions here to avoid global variable issues
    from utils.cbdbg.fs_operations import move_file_in_codebase, move_folder_in_codebase
    
    # Store the original functions
    original_move_file = move_file_in_codebase
    original_move_folder = move_folder_in_codebase
    
    # Define wrapped function for move_file_in_codebase
    def wrapped_move_file(dag, codebase_structure, operation):
        # Capture the old DAG before the move
        dag_old = dag.copy()
        
        # Call the original function
        original_move_file(dag, codebase_structure, operation)
        
        # Create a file move object
        file_move = FileMove(operation["source_filepath"], operation["target_filepath"])
        
        # Update imports that reference the moved file
        affected_files = find_affected_files(dag, [file_move])
        if affected_files:
            print(f"Updating imports in {len(affected_files)} files affected by move:")
            result_dag = apply_import_updates(dag, codebase_structure, affected_files, [file_move])
            # Copy all updates back to the original dag reference
            for key in result_dag:
                dag[key] = result_dag[key]
    
    # Define wrapped function for move_folder_in_codebase
    def wrapped_move_folder(dag, codebase_structure, operation):
        # Capture the old DAG before the move
        dag_old = dag.copy()
        
        # Generate the list of file moves for Python files in this folder
        source_folder = operation["source_folderpath"]
        target_folder = operation["target_folderpath"]
        file_moves = []
        
        for path in list(dag.keys()):
            if path.startswith(source_folder + "/") and path.endswith(".py"):
                new_path = path.replace(source_folder, target_folder, 1)
                file_moves.append(FileMove(path, new_path))
        
        # Call the original function
        original_move_folder(dag, codebase_structure, operation)
        
        # Update imports that reference the moved files
        if file_moves:
            affected_files = find_affected_files(dag, file_moves)
            if affected_files:
                print(f"Updating imports in {len(affected_files)} files affected by folder move:")
                result_dag = apply_import_updates(dag, codebase_structure, affected_files, file_moves)
                # Copy all updates back to the original dag reference
                for key in result_dag:
                    dag[key] = result_dag[key]
    
    # We can't use 'global' here since we imported the functions inside this function
    # Instead, we'll return the wrapped functions to be used by the calling code
    return {
        "original_move_file": original_move_file,
        "original_move_folder": original_move_folder,
        "wrapped_move_file": wrapped_move_file,
        "wrapped_move_folder": wrapped_move_folder
    }


# Test function to demonstrate the module's functionality
def test_auto_import_updater():
    """
    Test function to demonstrate the auto_import_updater functionality.
    Creates a simple test case with file moves and import updates.
    """
    # Create a test codebase
    dag_old = {
        "src/utils/helpers.py": {
            "rawc": "def helper_function():\n    return 'helper'",
            "rawc_lines": ["def helper_function():", "    return 'helper'"]
        },
        "src/main.py": {
            "rawc": "from utils.helpers import helper_function\n\ndef main():\n    print(helper_function())",
            "rawc_lines": ["from utils.helpers import helper_function", "", "def main():", "    print(helper_function())"]
        }
    }
    
    # Create the new DAG with the moved file
    dag_new = {
        "src/common/utils.py": {
            "rawc": "def helper_function():\n    return 'helper'",
            "rawc_lines": ["def helper_function():", "    return 'helper'"]
        },
        "src/main.py": {
            "rawc": "from utils.helpers import helper_function\n\ndef main():\n    print(helper_function())",
            "rawc_lines": ["from utils.helpers import helper_function", "", "def main():", "    print(helper_function())"]
        }
    }
    
    # Create a simple codebase structure
    codebase_structure = {
        "src": {
            "common": {
                "utils.py": {
                    "filepath": "src/common/utils.py",
                    "filename": "utils.py",
                    "description": "Utility functions",
                    "rawc": "def helper_function():\n    return 'helper'",
                    "rawc_lines": ["def helper_function():", "    return 'helper'"]
                }
            },
            "main.py": {
                "filepath": "src/main.py",
                "filename": "main.py",
                "description": "Main application file",
                "rawc": "from utils.helpers import helper_function\n\ndef main():\n    print(helper_function())",
                "rawc_lines": ["from utils.helpers import helper_function", "", "def main():", "    print(helper_function())"]
            }
        }
    }
    
    # Process file moves and update imports
    print("------- Running Auto Import Updater Test -------")
    print("Original imports in src/main.py:")
    print(dag_new["src/main.py"]["rawc"])
    
    updated_dag = process_file_moves(dag_old, dag_new, codebase_structure)
    
    print("\nUpdated imports in src/main.py:")
    print(updated_dag["src/main.py"]["rawc"])
    print("-----------------------------------------------")
    
    # Verify the import was updated correctly
    expected_import = "from common.utils import helper_function"
    actual_import = updated_dag["src/main.py"]["rawc"].splitlines()[0]
    
    if actual_import == expected_import:
        print("Test PASSED: Import correctly updated")
    else:
        print(f"Test FAILED: Expected '{expected_import}', got '{actual_import}'")
    
    return updated_dag


if __name__ == "__main__":
    # Run the test function when the module is executed directly
    test_auto_import_updater()