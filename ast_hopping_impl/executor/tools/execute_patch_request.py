import os
import asyncio
import shutil
import re
from typing import List, Set, Dict, Any, Tuple
from ast_hopping_impl.globals.ast import get_ast, set_ast
from ast_hopping_impl.globals.feedback import set_feedback_data, save_feedback_to_json, get_feedback_data
from ast_hopping_impl.semantic.embedding_utils import ingest_single_file, remove_indexes_for_file
from ast_hopping_impl.hoptree_utils.build_hoptree import build_hoptree_from_file
from ast_hopping_impl.globals.context import get_current_repo_id
from ast_hopping_impl.models.hoptree import HopTree
from ast_hopping_impl.models.patch import Patch
from models import call_llm
from langchain_core.tools import StructuredTool
import ast_hopping_impl.globals.hoptree as hoptree_globals
from ast_hopping_impl.parser_utils import parse_tree
import ast_hopping_impl.globals.root_dir as root_dir_globals
from utils.cbimport.import_content import import_repo
import ast_hopping_impl.globals.dag as dag_globals
from auto_testing.auto_tester_agent import AutoTesterAgent

# Global flag to control auto testing - set to False to disable auto testing
AUTO_TEST_ENABLED = os.getenv("AUTO_TEST_ENABLED", "false").lower() == "true"

def apply_patch_directly(original_content: str, patch_diff: str) -> Tuple[bool, str, str]:
    """
    Apply a patch directly by extracting removals and additions.
    
    Args:
        original_content: The original content to patch
        patch_diff: The diff string with + and - lines
        
    Returns:
        Tuple of (success, updated_content, error_message)
    """
    try:
        lines = patch_diff.split('\n')
        
        # Extract content to remove and add
        to_remove = []
        to_add = []
        
        for line in lines:
            if line.startswith('-') and not line.startswith('---'):
                # Content to remove (strip the - prefix)
                to_remove.append(line[1:])
            elif line.startswith('+') and not line.startswith('+++'):
                # Content to add (strip the + prefix)
                to_add.append(line[1:])
        
        if not to_remove and not to_add:
            return True, original_content, "No changes to apply"
        
        updated_content = original_content
        
        # Remove old content first
        if to_remove:
            # Join removal lines and remove as a block
            removal_block = '\n'.join(to_remove)
            if removal_block in updated_content:
                updated_content = updated_content.replace(removal_block, '', 1)
            else:
                # Try removing individual lines
                for removal_line in to_remove:
                    if removal_line in updated_content:
                        updated_content = updated_content.replace(removal_line + '\n', '', 1)
                    elif removal_line.strip() in updated_content:
                        updated_content = updated_content.replace(removal_line.strip() + '\n', '', 1)
        
        # Add new content
        if to_add:
            addition_block = '\n'.join(to_add)
            
            # Find the best insertion point
            if to_remove:
                # If we removed content, add new content at the end
                updated_content = updated_content.rstrip() + '\n' + addition_block
            else:
                # If no removal, append at the end
                updated_content = updated_content.rstrip() + '\n' + addition_block
        
        # Clean up multiple consecutive newlines
        updated_content = re.sub(r'\n{3,}', '\n\n', updated_content)
        print("This is the updated content: ", updated_content)
        
        return True, updated_content, ""
        
    except Exception as e:
        return False, original_content, f"Patch application error: {str(e)}"

def clean_llm_code_output(content: str) -> str:
    """
    Clean LLM output to remove markdown formatting, quotes, and explanations.
    
    Args:
        content: Raw LLM output that might contain formatting
        
    Returns:
        Cleaned code content
    """
    # Remove leading/trailing whitespace
    content = content.strip()
    
    # Remove markdown code blocks
    if content.startswith("```"):
        lines = content.split('\n')
        # Remove first line if it's ```python, ```javascript, etc.
        if lines[0].startswith("```"):
            lines = lines[1:]
        # Remove last line if it's ```
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        content = '\n'.join(lines)
    
    # Remove surrounding quotes if they wrap the entire content
    content = content.strip()
    if len(content) >= 2:
        if (content.startswith('"') and content.endswith('"')) or \
           (content.startswith("'") and content.endswith("'")):
            # Only remove if they're wrapping the entire content
            if content.count(content[0]) == 2:  # Only start and end quotes
                content = content[1:-1]
    
    # Remove common explanatory text that might be added
    explanatory_prefixes = [
        "Here's the updated code:",
        "Here is the updated code:",
        "The updated code is:",
        "Updated code:",
        "Here's the code with the changes applied:",
        "Here is the code with the changes applied:",
        "The modified code:",
        "Modified code:",
    ]
    
    for prefix in explanatory_prefixes:
        if content.startswith(prefix):
            content = content[len(prefix):].strip()
            break
    
    return content

def set_auto_test_enabled(enabled: bool) -> None:
    """Enable or disable auto testing globally.
    
    Args:
        enabled: True to enable auto testing, False to disable
    """
    global AUTO_TEST_ENABLED
    AUTO_TEST_ENABLED = enabled
    print(f"🎛️ Auto testing {'enabled' if enabled else 'disabled'}")

def is_auto_test_enabled() -> bool:
    """Check if auto testing is currently enabled.
    
    Returns:
        True if auto testing is enabled, False otherwise
    """
    return AUTO_TEST_ENABLED

def validate_syntax_with_treesitter(file_path: str) -> Dict[str, Any]:
    """
    Validate syntax of a Python file using tree-sitter parser.
    
    Args:
        file_path: Path to the Python file to validate
        
    Returns:
        Dict with validation results containing:
        - valid: Boolean indicating if syntax is valid
        - error_count: Number of syntax errors found
        - error_details: List of detailed error information
        - error_message: Human-readable error summary
    """
    try:
        # Parse the file using tree-sitter
        tree = parse_tree.parse_to_tree(file_path)
        
        if not tree:
            return {
                "valid": False,
                "error_count": 1,
                "error_details": [{"type": "parse_failure", "message": "Failed to parse file"}],
                "error_message": "Failed to parse file with tree-sitter"
            }
        
        # Recursively check for error nodes in the tree
        error_nodes = []
        
        def find_error_nodes(node, depth=0):
            """Recursively find all error nodes in the syntax tree"""
            if node.type == "ERROR":
                # Get the text content of the error node
                with open(file_path, 'rb') as f:
                    content = f.read()
                error_text = content[node.start_byte:node.end_byte].decode('utf-8', errors='replace')
                
                error_nodes.append({
                    "type": "syntax_error",
                    "line": node.start_point[0] + 1,  # Convert to 1-indexed
                    "column": node.start_point[1] + 1,
                    "end_line": node.end_point[0] + 1,
                    "end_column": node.end_point[1] + 1,
                    "text": error_text.strip(),
                    "message": f"Syntax error at line {node.start_point[0] + 1}, column {node.start_point[1] + 1}"
                })
            
            # Check children
            for child in node.children:
                find_error_nodes(child, depth + 1)
        
        # Start the search from root node
        find_error_nodes(tree.root_node)
        
        # Check if the tree has any error nodes
        is_valid = len(error_nodes) == 0
        
        if is_valid:
            return {
                "valid": True,
                "error_count": 0,
                "error_details": [],
                "error_message": None
            }
        else:
            # Create human-readable error message
            error_summary = []
            for error in error_nodes:
                error_summary.append(f"Line {error['line']}: {error['message']}")
            
            return {
                "valid": False,
                "error_count": len(error_nodes),
                "error_details": error_nodes,
                "error_message": f"Found {len(error_nodes)} syntax error(s): " + "; ".join(error_summary)
            }
            
    except Exception as e:
        return {
            "valid": False,
            "error_count": 1,
            "error_details": [{"type": "validation_exception", "message": str(e)}],
            "error_message": f"Syntax validation failed: {str(e)}"
        }

def create_file_backup(file_path: str) -> str:
    """
    Create a backup of the file before applying patches.
    
    Args:
        file_path: Path to the file to backup
        
    Returns:
        Path to the backup file
    """
    backup_path = f"{file_path}.backup"
    try:
        shutil.copy2(file_path, backup_path)
        print(f"📝 Created backup: {backup_path}")
        return backup_path
    except Exception as e:
        print(f"⚠️ Failed to create backup for {file_path}: {str(e)}")
        return None

def restore_file_from_backup(file_path: str, backup_path: str) -> bool:
    """
    Restore a file from its backup.
    
    Args:
        file_path: Path to the file to restore
        backup_path: Path to the backup file
        
    Returns:
        True if restoration was successful, False otherwise
    """
    try:
        if backup_path and os.path.exists(backup_path):
            shutil.copy2(backup_path, file_path)
            print(f"🔄 Restored file from backup: {file_path}")
            return True
        else:
            print(f"⚠️ No backup found for {file_path}")
            return False
    except Exception as e:
        print(f"❌ Failed to restore file from backup: {str(e)}")
        return False

def cleanup_backup(backup_path: str) -> None:
    """
    Clean up backup file after successful operation.
    
    Args:
        backup_path: Path to the backup file to remove
    """
    try:
        if backup_path and os.path.exists(backup_path):
            os.remove(backup_path)
            print(f"🧹 Cleaned up backup: {backup_path}")
    except Exception as e:
        print(f"⚠️ Failed to cleanup backup {backup_path}: {str(e)}")

def delete_hoptree_for_file(main_hoptree: HopTree, file_path: str) -> None:
    """Delete handles from the main HopTree by replacing all handles related to a specific file
    
    Args:
        main_hoptree: The main HopTree to update
        file_path: Path of the file that was updated
    """
    # Find all handles related to this file and collect their IDs
    handles_to_remove = set()
    
    for handle_id, handle in main_hoptree.handles.items():
        # Check if handle belongs to this file
        if f":{file_path}:" in handle_id or handle_id.startswith(f"module:{file_path}"):
            handles_to_remove.add(handle_id)
    
    # Remove all handles related to this file
    for handle_id in handles_to_remove:
        if handle_id in main_hoptree.handles:
            del main_hoptree.handles[handle_id]
        if handle_id in main_hoptree.root_handles:
            main_hoptree.root_handles.remove(handle_id)

def update_hoptree_for_file(main_hoptree: HopTree, file_hoptree: HopTree, file_path: str) -> None:
    """Update the main HopTree by replacing all handles related to a specific file
    with handles from a newly built file-specific HopTree.
    
    Args:
        main_hoptree: The main HopTree to update
        file_hoptree: The newly built HopTree for the specific file
        file_path: Path of the file that was updated
    """
    # Find all handles related to this file and collect their IDs
    handles_to_remove = set()
    
    for handle_id, handle in main_hoptree.handles.items():
        # Check if handle belongs to this file
        if f":{file_path}:" in handle_id or handle_id.startswith(f"module:{file_path}"):
            handles_to_remove.add(handle_id)
            
            # If this handle is in root_handles, remove it
            if handle_id in main_hoptree.root_handles:
                main_hoptree.root_handles.remove(handle_id)
    
    # Remove all handles related to this file
    for handle_id in handles_to_remove:
        if handle_id in main_hoptree.handles:
            del main_hoptree.handles[handle_id]
    
    # Add all handles from the newly built file_hoptree
    for handle_id, handle in file_hoptree.handles.items():
        main_hoptree.handles[handle_id] = handle
        
        # If this is a root handle, add it to root_handles
        if handle_id in file_hoptree.root_handles:
            main_hoptree.root_handles.append(handle_id)

def update_dag_for_file(file_path: str) -> None:
    """Update the DAG for the file"""
    try:
        # Get the root directory
        root_dir = root_dir_globals.get_root_dir()

        # Build the DAG for the affected file
        dag, _ = import_repo(root_dir, file_path=file_path)
        dag_globals.update_dag(os.path.relpath(file_path, root_dir), dag)
        
        print(f"Successfully updated DAG for file: {file_path}")
    except Exception as e:
        print(f"Error rebuilding DAG for file {file_path}: {str(e)}")

async def execute_patch_request(hoptree: HopTree, patches: List[Patch]) -> HopTree:
    """Execute a list of patches on the handles in the HopTree with syntax validation and rollback.
    
    Args:
        hoptree: The HopTree containing all handles
        patches: List of patches to apply
        
    Returns:
        Updated HopTree with patches applied (or original if rollback occurred)
    """
    # Verify all patches belong to the same file
    affected_files = set()
    
    for patch in patches:
        handle_id = patch.id
        if handle_id in hoptree.handles:
            id_parts = handle_id.split(":")
            file_path = id_parts[1]
            affected_files.add(file_path)
    
    if len(affected_files) > 1:
        raise ValueError(f"All patches must belong to the same file. Found multiple files: {affected_files}")
    
    if not affected_files:
        print("Warning: No valid patches to apply")
        return hoptree
    
    # Store the affected file path
    affected_file = list(affected_files)[0]
    
    # Create backup before applying any patches
    backup_path = create_file_backup(affected_file)
    syntax_errors_found = False
    patches_applied_successfully = False
    
    try:
        # Validate original file syntax first
        print(f"🔍 Validating original syntax of {affected_file}...")
        original_syntax = validate_syntax_with_treesitter(affected_file)
        if not original_syntax["valid"]:
            print(f"⚠️ Warning: Original file {affected_file} has syntax errors:")
            print(f"   {original_syntax['error_message']}")
            print("   Proceeding with patch application anyway...")
        
        # Read the original file content once
        with open(affected_file, 'rb') as f:
            original_file_content = f.read()
        
        # Prepare patches with their handles and sort by start_byte in descending order
        patch_data = []
        for patch in patches:
            handle_id = patch.id
            if handle_id not in hoptree.handles:
                print(f"Warning: Handle {handle_id} not found in HopTree, skipping patch")
                continue
            
            handle = hoptree.handles[handle_id]
            if not handle.byte_span:
                print(f"Warning: Handle {handle_id} has no byte span, skipping patch")
                continue
            
            if not handle.raw_content:
                print(f"Warning: Handle {handle_id} has no raw content, skipping patch")
                continue
            
            patch_data.append({
                'patch': patch,
                'handle': handle,
                'start_byte': handle.byte_span[0],
                'end_byte': handle.byte_span[1],
                'original_content': handle.raw_content
            })
        
        if not patch_data:
            print("Warning: No valid patches to apply after filtering")
            cleanup_backup(backup_path)
            return hoptree
        
        # Sort patches by start_byte in descending order to avoid byte offset issues
        patch_data.sort(key=lambda x: x['start_byte'], reverse=True)
        
        # Apply all patches directly without LLM
        updated_handles = {}
        for data in patch_data:
            patch = data['patch']
            handle = data['handle']
            current_content = data['original_content']
            
            print(f"Processing patch for handle {patch.id}")
            print(f"📋 Applying patch directly to content (length: {len(current_content)})")
            
            # Apply the patch directly
            success, updated_content, error_message = apply_patch_directly(current_content, patch.diff)
            
            if success:
                print(f"✅ Successfully applied patch {patch.id}")
                print(f"   Original content length: {len(current_content)}")
                print(f"   Updated content length: {len(updated_content)}")
                
                # Store the updated content for this handle
                updated_handles[patch.id] = updated_content
                print(f"Stored updated content for handle {patch.id}")
            else:
                print(f"❌ Failed to apply patch {patch.id}: {error_message}")
                print(f"📄 Diff content preview:")
                print(f"   {patch.diff[:200]}...")
                
                # Fallback: use original content (no change)
                print(f"⚠️ Using original content as fallback for handle {patch.id}")
                updated_handles[patch.id] = current_content
        
        # Now apply all patches to the file content atomically
        # Start with the original file content and apply patches in descending byte order
        final_file_content = original_file_content
        
        for data in patch_data:
            patch = data['patch']
            start_byte = data['start_byte']
            end_byte = data['end_byte']
            updated_content = updated_handles[patch.id]
            
            # Apply this patch to the file content
            final_file_content = (
                final_file_content[:start_byte] + 
                updated_content.encode() + 
                final_file_content[end_byte:]
            )
            print(f"Applied patch {patch.id} to file content")
        
        # Write the final updated content to the file
        with open(affected_file, 'wb') as f:
            f.write(final_file_content)
        
        print(f"Successfully wrote updated content to {affected_file}")
        
        # Update the AST by re-parsing the entire file (simpler and more reliable)
        try:
            new_ast = parse_tree.parse_to_tree(affected_file)
            if new_ast:
                set_ast(affected_file, new_ast)
                print(f"Successfully updated AST for {affected_file}")
            else:
                print(f"Warning: Failed to parse updated file {affected_file}")
        except Exception as e:
            print(f"Warning: Failed to update AST for {affected_file}: {str(e)}")
        
        patches_applied_successfully = True
        
        # CRITICAL: Validate syntax after applying all patches
        print(f"🔍 Validating syntax after applying patches to {affected_file}...")
        syntax_validation = validate_syntax_with_treesitter(affected_file)
        
        if not syntax_validation["valid"]:
            syntax_errors_found = True
            print(f"❌ SYNTAX ERRORS DETECTED after applying patches!")
            print(f"   Error count: {syntax_validation['error_count']}")
            print(f"   Error details: {syntax_validation['error_message']}")
            
            # Log detailed error information
            for error in syntax_validation["error_details"]:
                print(f"   - Line {error.get('line', '?')}: {error.get('message', 'Unknown error')}")
            
            # ROLLBACK: Restore the original file
            print(f"🔄 ROLLING BACK changes to {affected_file}...")
            if restore_file_from_backup(affected_file, backup_path):
                print(f"✅ Successfully restored {affected_file} from backup")
                
                # Restore the original AST
                try:
                    original_tree = parse_tree.parse_to_tree(affected_file)
                    if original_tree:
                        set_ast(affected_file, original_tree)
                        print(f"✅ Restored original AST for {affected_file}")
                except Exception as e:
                    print(f"⚠️ Failed to restore original AST: {str(e)}")
                
                # Return detailed error feedback
                error_feedback = {
                    "syntax_validation_failed": True,
                    "patches_applied": len(patch_data),
                    "syntax_errors": syntax_validation["error_details"],
                    "error_message": syntax_validation["error_message"],
                    "rollback_performed": True
                }
                
                # Store failure feedback
                change_description = f"SYNTAX ERROR: Applied {len(patches)} patches to {affected_file} but syntax errors were detected. Changes have been reverted."
                changes_attempted = [{"id": patch.id, "diff": patch.diff} for patch in patches]
                
                set_feedback_data(
                    source_file_path=affected_file,
                    change_attempted=changes_attempted,
                    test_file_path=None,
                    test_feedback=error_feedback,
                    change_description=change_description
                )
                save_feedback_to_json()
                
                # Cleanup backup since we're not proceeding
                cleanup_backup(backup_path)
                
                # Return original hoptree since we rolled back
                return hoptree
            else:
                print(f"❌ CRITICAL: Failed to restore backup for {affected_file}")
                print(f"   File may be in an inconsistent state!")
                
        else:
            print(f"✅ Syntax validation passed for {affected_file}")
            
        # Only proceed with HopTree rebuild if syntax validation passed
        if not syntax_errors_found:
            # After applying all patches successfully, rebuild the HopTree for the affected file
            try:
                file_hoptree = build_hoptree_from_file(affected_file)
                # Update the main HopTree with the newly built one
                update_hoptree_for_file(hoptree, file_hoptree, affected_file)
                
                print(f"Successfully rebuilt and updated HopTree for file: {affected_file}")
                
                # Call AutoTesterAgent to generate and run tests for the updated file
                try:
                    print(f"Running AutoTesterAgent for updated file: {affected_file}")
                    print(f"🎛️ Auto testing enabled: {AUTO_TEST_ENABLED}")
                    
                    # Check if we have existing feedback for this file and reuse test file path
                    existing_feedback = get_feedback_data()
                    existing_test_file = None
                    if (existing_feedback.get('source_file_path') == affected_file and 
                        existing_feedback.get('test_file_path')):
                        existing_test_file = existing_feedback.get('test_file_path')
                        print(f"Found existing test file for {affected_file}: {existing_test_file}")
                    
                    # Pass existing test file path and auto_test_enabled flag to AutoTesterAgent
                    if existing_test_file:
                        agent = AutoTesterAgent(affected_file, existing_test_file=existing_test_file, auto_test_enabled=AUTO_TEST_ENABLED)
                    else:
                        agent = AutoTesterAgent(affected_file, auto_test_enabled=AUTO_TEST_ENABLED)
                        
                    auto_test_result = agent.generate_and_test_with_retry()
                    print(f"AutoTester completed for {affected_file}")
                    print(f"Test UUID: {auto_test_result.get('test_uuid', 'N/A')}")
                    print(f"Test Filename: {auto_test_result.get('test_filename', 'N/A')}")
                    print(f"Test Success: {auto_test_result.get('success', False)}")
                    print(f"Test Skipped: {auto_test_result.get('skipped', False)}")
                    
                    # Collect feedback data
                    change_description = f"Applied {len(patches)} patches to {affected_file} (syntax validation passed)"
                    test_file_path = auto_test_result.get('test_file')
                    
                    # Convert patches to dict format for feedback
                    changes_attempted = [{"id": patch.id, "diff": patch.diff} for patch in patches]
                    
                    # Add feedback entry to global feedback object
                    set_feedback_data(
                        source_file_path=affected_file,
                        change_attempted=changes_attempted,
                        test_file_path=test_file_path,
                        test_feedback=auto_test_result,
                        change_description=change_description
                    )
                    
                    # Save feedback to JSON file
                    save_feedback_to_json()
                    
                except Exception as e:
                    print(f"Error running AutoTesterAgent for file {affected_file}: {str(e)}")
                    auto_test_result = {"error": str(e), "success": False}
                    
                    # Still collect feedback even if testing failed
                    change_description = f"Applied {len(patches)} patches to {affected_file} (AutoTester failed)"
                    
                    # Convert patches to dict format for feedback
                    changes_attempted = [{"id": patch.id, "diff": patch.diff} for patch in patches]
                    
                    set_feedback_data(
                        source_file_path=affected_file,
                        change_attempted=changes_attempted,
                        test_file_path=None,
                        test_feedback=auto_test_result,
                        change_description=change_description
                    )
                    
                    # Save feedback to JSON file
                    save_feedback_to_json()
                
            except Exception as e:
                print(f"Error rebuilding HopTree for file {affected_file}: {str(e)}")
                auto_test_result = {"error": f"HopTree rebuild failed: {str(e)}", "success": False}
                
                # Collect feedback for failed HopTree rebuild
                change_description = f"Failed to apply {len(patches)} patches to {affected_file} (HopTree rebuild failed)"
                
                # Convert patches to dict format for feedback
                changes_attempted = [{"id": patch.id, "diff": patch.diff} for patch in patches]
                
                set_feedback_data(
                    source_file_path=affected_file,
                    change_attempted=changes_attempted,
                    test_file_path=None,
                    test_feedback=auto_test_result,
                    change_description=change_description
                )
                
                # Save feedback to JSON file
                save_feedback_to_json()
            
            # Clean up backup after successful operation
            cleanup_backup(backup_path)
    
    except Exception as e:
        print(f"❌ Exception during patch application: {str(e)}")
        
        # Attempt rollback if patches were applied
        if patches_applied_successfully and backup_path:
            print(f"🔄 Attempting rollback due to exception...")
            if restore_file_from_backup(affected_file, backup_path):
                print(f"✅ Successfully restored {affected_file} from backup due to exception")
            else:
                print(f"❌ CRITICAL: Failed to restore backup for {affected_file} after exception")
        
        # Cleanup backup
        cleanup_backup(backup_path)
        
        # Re-raise the exception
        raise e
    
    return hoptree


async def execute_patch_request_tool_impl(
    patches: List[Dict[str, str]] = [], 
) -> Dict[str, Any]:
    """Applies code changes (patches) to the codebase and updates the code model with syntax validation.
    
    This tool executes a series of code modifications defined as patches. Each patch
    contains an identifier for the code element to modify and a diff describing the 
    changes to make. The tool uses an LLM to intelligently apply these changes to the
    corresponding code elements, validates syntax using tree-sitter parsing, and 
    automatically rolls back changes if syntax errors are detected.

    Args:
        patches: A list of patch dictionaries, each containing:
                - 'id': The handle ID of the code element to modify
                - 'diff': A unified diff string showing the changes to apply
                
                Example patch:
                {
                  "id": "F:src/utils.py:42",
                  "diff": "@@ -1,5 +1,7 @@\n def calculate(x):\n-    return x * 2\n+    # Add multiplier for more flexibility\n+    multiplier = 3\n+    return x * multiplier"
                }
        worktree_path: The path of the worktree to use for the operation.
                
    Returns:
        A dictionary with:
        - 'success': Boolean indicating if all patches were applied successfully
        - 'message': Description of the operation result
        - 'updated_files': List of files that were modified
        - 'errors': List of any errors encountered (if any)
        - 'syntax_errors': List of syntax errors if validation failed
        - 'rollback_performed': Boolean indicating if changes were rolled back
        
    Notes:
        - All patches must target code elements in the same file
        - Syntax validation is performed after applying patches
        - Changes are automatically rolled back if syntax errors are detected
        - The code model (HopTree) is automatically updated after applying the patches
        - Backups are created before applying changes and cleaned up after success
    """
    
    # CRITICAL VALIDATION: Check for empty patches
    if not patches or len(patches) == 0:
        return {
            "success": False,
            "message": "❌ CRITICAL ERROR: execute_patch_request_tool called with NO PATCHES! You must provide actual patch data with 'id' and 'diff' fields.",
            "errors": ["Empty patches list - this tool requires actual patch data to function"],
            "syntax_errors": [],
            "rollback_performed": False,
            "help": "Example: patches=[{'id': 'ERROR:/path/file.py:0-100', 'diff': '@@ -1,3 +1,4 @@\\ndef function():\\n-    return x\\n+    return x:'}]"
        }
    
    # Additional validation for patch content
    for i, patch in enumerate(patches):
        if not isinstance(patch, dict):
            return {
                "success": False,
                "message": f"❌ CRITICAL ERROR: Patch {i} is not a dictionary. Each patch must be a dict with 'id' and 'diff' keys.",
                "errors": [f"Patch {i} has invalid format"],
                "syntax_errors": [],
                "rollback_performed": False
            }
        
        if 'id' not in patch or 'diff' not in patch:
            return {
                "success": False,
                "message": f"❌ CRITICAL ERROR: Patch {i} missing required 'id' or 'diff' field. Both are required.",
                "errors": [f"Patch {i} missing required fields"],
                "syntax_errors": [],
                "rollback_performed": False
            }
        
        if not patch['id'] or not patch['diff']:
            return {
                "success": False,
                "message": f"❌ CRITICAL ERROR: Patch {i} has empty 'id' or 'diff' field. Both must contain actual data.",
                "errors": [f"Patch {i} has empty required fields"],
                "syntax_errors": [],
                "rollback_performed": False
            }
    
    print(f"🔧 execute_patch_request_tool called with {len(patches)} patches")
    for i, patch in enumerate(patches):
        print(f"   Patch {i+1}: ID='{patch['id']}', Diff length={len(patch['diff'])} chars")

    # Get the global HopTree instance
    hoptree = hoptree_globals.get_hoptree(worktree_path)
    if not hoptree:
        return {
            "success": False, 
            "message": "No HopTree available", 
            "errors": ["HopTree not initialized"],
            "syntax_errors": [],
            "rollback_performed": False
        }
    
    # 🔍 DEBUG: Get and print handle details for each patch
    print("🔍 DEBUG: Fetching handle details for each patch...")
    try:
        from ast_hopping_impl.executor.tools.get_handle import get_handle_tool
        for i, patch in enumerate(patches):
            handle_id = patch['id']
            print(f"   📋 Patch {i+1} Handle ID: {handle_id}")
            try:
                if get_handle_tool:
                    handle_result = await get_handle_tool.ainvoke({"handle_id": handle_id}, return_raw_content=True)
                    if isinstance(handle_result, dict) and handle_result:
                        print(f"   ✅ Handle found: {handle_result.get('name', 'Unknown')} ({handle_result.get('type', 'Unknown')})")
                        print(f"      📄 Signature: {handle_result.get('signature', 'None')}")
                        if 'raw_content' in handle_result and handle_result['raw_content']:
                            content_preview = handle_result['raw_content'][:200] + "..." if len(handle_result['raw_content']) > 200 else handle_result['raw_content']
                            print(f"      📝 Content preview: {content_preview}")
                        else:
                            print(f"      📝 No raw content available")
                    else:
                        print(f"   ❌ Handle NOT FOUND in current HopTree!")
                        print(f"      This handle ID may be stale or from a different repo/version")
                else:
                    print(f"   ⚠️ get_handle_tool not available")
            except Exception as e:
                print(f"   ❌ Error fetching handle {handle_id}: {str(e)}")
    except ImportError as e:
        print(f"   ⚠️ Could not import get_handle_tool for debugging: {e}")
    
    print("🔍 DEBUG: Handle details fetching complete, proceeding with patch execution...")
    
    # Convert dict patches to Patch objects
    patch_objects = []
    for patch_dict in patches:
        try:
            patch_objects.append(Patch(
                id=patch_dict["id"],
                diff=patch_dict["diff"]
            ))
        except KeyError as e:
            return {
                "success": False, 
                "message": f"Invalid patch format: missing {e} field", 
                "errors": [str(e)],
                "syntax_errors": [],
                "rollback_performed": False
            }
    
    # Track results
    result = {
        "success": True,
        "message": "",
        "updated_files": set(),
        "errors": [],
        "syntax_errors": [],
        "rollback_performed": False
    }

    try:
        # Apply the patches with syntax validation and rollback
        updated_hoptree = await execute_patch_request(hoptree, patch_objects)

        # Extract the file path
        id_parts = patch_objects[0].id.split(":")
        file_path = id_parts[1]

        # Check if patches were applied successfully (no rollback)
        feedback_data = get_feedback_data()
        if feedback_data.get("test_feedback", {}).get("syntax_validation_failed"):
            # Rollback occurred due to syntax errors
            result["success"] = False
            result["rollback_performed"] = True
            result["message"] = f"Patches were applied but syntax errors were detected. Changes have been reverted."
            result["syntax_errors"] = feedback_data.get("test_feedback", {}).get("syntax_errors", [])
            result["errors"] = [feedback_data.get("test_feedback", {}).get("error_message", "Syntax validation failed")]
        else:
            # Patches applied successfully
            result["message"] = f"Successfully applied {len(patch_objects)} patches to {file_path} with syntax validation"
            result["updated_files"] = {file_path}
            
            # Set updated tree globally only if patches were successful
            hoptree_globals.set_hoptree(updated_hoptree)

        # Remove old semantics
        remove_indexes_for_file(file_path)

        # Add updated semantics
        try:
            repo_id = get_current_repo_id()
            if repo_id:
                # Get the updated hoptree for this file to pass to ingest_single_file
                from ast_hopping_impl.hoptree_utils.build_hoptree import build_hoptree_from_file
                file_hoptree = build_hoptree_from_file(file_path)
                await ingest_single_file(file_hoptree, repo_id)
                result["message"] += f". Semantic indexes updated for {file_path}"
            else:
                result["message"] += f". Warning: No repo_id found, semantic indexes not updated"
        except Exception as e:
            result["errors"].append(f"Failed to update semantic indexes: {str(e)}")
            result["message"] += f". Warning: Semantic index update failed"

    except Exception as e:
        result["success"] = False
        result["message"] = f"Patch execution failed: {str(e)}"
        result["errors"].append(str(e))

    return result


# Register tool using StructuredTool with coroutine
execute_patch_request_tool = StructuredTool.from_function(
    coroutine=execute_patch_request_tool_impl,
    name="execute_patch_request_tool",
    description="""Apply code changes (patches) to files with syntax validation and automatic rollback.

CRITICAL: This tool requires ACTUAL PATCHES - DO NOT call with empty parameters!

Required Parameter:
- patches: List of patch dictionaries, each containing 'id' (handle ID) and 'diff' (unified diff)

Example usage:
patches=[{
    "id": "ERROR:/path/file.py:0-100", 
    "diff": "@@ -1,3 +1,4 @@\\ndef function():\\n-    return x\\n+    # Fixed missing colon\\n+    return x:"
}]

This tool will:
1. Apply patches to the specified code handles
2. Validate syntax using tree-sitter
3. Automatically rollback if syntax errors are detected
4. Update the HopTree and semantic indexes

⚠️ NEVER call this tool without providing actual patch data!"""
)
