from models import call_llm, call_37_sonnet
import concurrent.futures
import atexit
import os
import sys
from utils.cbdbg.complete_edit import get_code_from_dag_or_structure, chunk_large_code
from utils.cbdbg.complete_edit import get_edit_noedit_response
from utils.cbdbg.complete_edit import parse_edit_noedit
from utils.cbdbg.complete_edit import identify_code_ranges_for_edit
from utils.cbdbg.complete_edit import apply_edit_with_search_queries
from utils.cbdbg.complete_formatting import gather_dependency_summaries
from utils.cbdbg.complete_formatting import summarize_file_edits
from utils.cbdbg.complete_formatting import replace_ecode_in_original
from utils.cbdbg.intelligent_lint import on_file_created_or_edited
import logging

# Add the project root to sys.path if it's not already there
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Import auto-indexing (only if it exists)
try:
    from utils.index.auto_index import on_file_edited
    AUTO_INDEX_AVAILABLE = True
except ImportError:
    AUTO_INDEX_AVAILABLE = False

# Global thread pool executor for concurrently running linting tasks
# This is more efficient than creating separate executors for each linting task
LINT_EXECUTOR = concurrent.futures.ThreadPoolExecutor(max_workers=4)

##################
# Perform File Edits
##################

def perform_file_edits(dag, codebase_structure, user_edit_prompt, files_and_deps, base_dir=None):
    """
    For each file that needs editing (in concurrency order),
    gather edits/noedits, find the exact lines to edit, gather code, and do final transformations.
    
    Returns:
        dict: A dictionary mapping filepaths to summaries of edits made
    """
    concurrency_queue = build_concurrency_queue(files_and_deps)
    
    # Collect a final summary of edits for each file
    file_summaries = {}

    while concurrency_queue:
        current_files = concurrency_queue.pop(0)
        for fdata in current_files:
            # Gather summaries from any dependencies
            dep_summaries = gather_dependency_summaries(files_and_deps, fdata["filepath"], file_summaries)
            file_summary = process_single_file_edits(dag=dag, codebase_structure=codebase_structure, user_edit_prompt=user_edit_prompt, file_info=fdata, dependency_summaries=dep_summaries, base_dir=base_dir)
            file_summaries[fdata["filepath"]] = file_summary
        print(f"[DBG DEBUG] ============= FILE SUMMARIES =============\n{file_summaries}\n============= END FILE SUMMARIES =============")

    # Return the collected summaries
    return file_summaries, dag, codebase_structure

##################
# Build Concurrency Queue
##################

def build_concurrency_queue(files_and_deps):
    """
    Builds a queue of file groups that can be edited concurrently based on dependencies.
    Each element in the queue is a list of files that can be processed in parallel.
    
    Args:
        files_and_deps: Dict with format:
            {
                "files": ["filepath1", "filepath2", ...],
                "dependencies": {
                    "filepath1": ["filepath2", ...],
                    "filepath2": ["filepath3", ...],
                }
            }
            
    Returns:
        List of lists, where each inner list contains filepaths that can be edited
        concurrently. Earlier lists must be processed before later lists due to
        dependencies.
    """
    # Get all files and initialize dependency counts
    all_files = set(files_and_deps.get("files", []))
    dependencies = files_and_deps.get("dependencies", {})
    
    # Count how many dependencies each file has
    dep_counts = {file: 0 for file in all_files}
    for file in all_files:
        deps = dependencies.get(file, [])
        for dep in deps:
            if dep in dep_counts:
                dep_counts[dep] += 1
    
    # Build queue by finding files with no remaining dependencies
    queue = []
    remaining = set(all_files)
    
    while remaining:
        # Find all files with no dependencies
        ready = {
            file for file in remaining 
            if dep_counts[file] == 0
        }
        
        if not ready and remaining:
            # We have a circular dependency
            print("\nWarning: Circular dependency detected between files:")
            # Find and print the cycle for clarity
            cycle_files = list(remaining)
            cycle_str = " -> ".join(cycle_files)
            if len(cycle_files) > 1:
                cycle_str += f" -> {cycle_files[0]}"  # Complete the cycle
            print(cycle_str)
            print("Will process these files in their current order to resolve the cycle.\n")
            
            # Take a subset of remaining files that minimally breaks the cycle
            # We'll take the file with the most dependencies to minimize cascade effects
            max_deps = -1
            chosen_file = None
            for file in remaining:
                num_deps = len(dependencies.get(file, []))
                if num_deps > max_deps:
                    max_deps = num_deps
                    chosen_file = file
            
            ready = {chosen_file} if chosen_file else {next(iter(remaining))}
            
        # Add the ready files as a concurrent group
        queue.append([{"filepath": f} for f in ready])
        
        # Update dependency counts
        for file in ready:
            deps = dependencies.get(file, [])
            for dep in deps:
                if dep in dep_counts:
                    dep_counts[dep] -= 1
                    
        # Remove processed files
        remaining -= ready
        
    return queue

##################
# Process Single File Edits
##################

def store_original_code(dag, codebase_structure, filepath):
    """
    Stores and returns the original code before any edits are made.
    """
    from utils.cbdbg.complete_edit import get_code_from_dag_or_structure_modified
    rawc, _ = get_code_from_dag_or_structure_modified(dag, codebase_structure, filepath)
    return rawc

def process_single_file_edits(dag, codebase_structure, user_edit_prompt, file_info, dependency_summaries=None, base_dir=None):
    """
    Calls the model to determine which parts of the file to edit and which to skip,
    identifies code ranges, and orchestrates final code replacement. Then summarizes
    the entire file's changes and returns that summary.
    """
    # Import required functions at the beginning
    from utils.cbdbg.complete_edit import get_code_from_dag_or_structure_modified
    from utils.cbdbg.complete_edit import get_edit_noedit_response, parse_edit_noedit
    
    if dependency_summaries is None:
        dependency_summaries = []

    filepath = file_info.get("filepath", "")
    
    logging.info(f"[DBG DEBUG] Processing file: {filepath}")
    
    # Store original code before any edits
    original_code = store_original_code(dag, codebase_structure, filepath)
    
    rawc, rawc_lines = get_code_from_dag_or_structure_modified(dag, codebase_structure, filepath)
    if not rawc_lines:
        rawc_lines = []

    edit_noedit_response = get_edit_noedit_response(filepath, user_edit_prompt, rawc, codebase_structure)
    logging.info(f"[DBG DEBUG] Edit noedit response: {edit_noedit_response}")
    edits_parsed = parse_edit_noedit(edit_noedit_response)
    logging.info(f"[DBG DEBUG] Edits parsed: {edits_parsed}")
    # Track all edits and their summaries
    edit_summaries = {}
    
    # First pass: Process all edits and gather their summaries
    for edit_category, edit_data in edits_parsed.get("edit", {}).items():
        for single_edit in edit_data:
            name = single_edit.get("name", "")
            ecode_info = identify_code_ranges_for_edit(rawc_lines, single_edit)
            ecode = ecode_info.get("ecode", [])
            reason = ecode_info.get("reason", "")
            dependencies = ecode_info.get("dependencies", [])
            logging.info(f"[DBG DEBUG] Ecode: {ecode}")
            logging.info(f"[DBG DEBUG] Reason: {reason}")
            logging.info(f"[DBG DEBUG] Dependencies: {dependencies}")
            new_code = apply_edit_with_search_queries(ecode, reason)
            
            # Get summary of this edit
            summary = summarize_edit(name, ecode, new_code, reason)
            edit_summaries[name] = {
                "summary": summary,
                "ecode": ecode,
                "new_code": new_code,
                "reason": reason,
                "dependencies": dependencies,
                "edit_type": "replace"  # Mark as a replacement edit
            }
    
    # Process all inserts
    from utils.cbdbg.editing import insert_code
    from utils.cbdbg.complete_edit import identify_insert_point
    
    for insert_category, insert_data in edits_parsed.get("insert", {}).items():
        for single_insert in insert_data:
            name = single_insert.get("name", "")
            reason = single_insert.get("reason", "")
            dependencies = single_insert.get("dependencies", [])
            
            # Determine the optimal insertion point
            insert_point = identify_insert_point(rawc_lines, single_insert)
            
            # For inserts, we need to generate the new code
            # Create a specific insert prompt that's different from the edit prompt
            insert_prompt = f"Generate code for: {name}\nReason: {reason}"
            
            # Get the surrounding context (20 lines before and after) for the insert point
            context_start = max(0, insert_point - 20)
            context_end = min(len(rawc_lines), insert_point + 20)
            context_lines = rawc_lines[context_start:context_end]
            context_code = "\n".join(context_lines)
            
            # Apply search queries with context to generate the code to insert
            new_code = apply_edit_with_search_queries(context_lines, insert_prompt)
            
            # Create a summary for this insert
            summary = f"Inserted new {insert_category[:-1] if insert_category.endswith('s') else insert_category}: {name}"
            
            # Add to edit summaries
            edit_summaries[name] = {
                "summary": summary,
                "insert_point": insert_point,
                "new_code": new_code,
                "reason": reason,
                "dependencies": dependencies,
                "edit_type": "insert"  # Mark as an insertion edit
            }
    
    # Second pass: Apply edits in dependency order with context
    processed_edits = set()
    while edit_summaries:
        # Find edits with no unprocessed dependencies
        ready_edits = {
            name: data for name, data in edit_summaries.items()
            if all(dep in processed_edits for dep in data["dependencies"])
        }
        
        if not ready_edits and edit_summaries:
            # Handle circular dependencies by picking one
            name, data = next(iter(edit_summaries.items()))
            ready_edits = {name: data}
        
        # Build context from processed edits
        edit_context = build_edit_context(processed_edits, edit_summaries, dependency_summaries)
        
        # Apply each ready edit with context
        for name, data in ready_edits.items():
            # Re-run the edit implementation with dependency context
            if data.get("edit_type") == "insert":
                # For inserts, we don't need to call implement_edit_with_context
                new_code = data["new_code"]
            else:
                # For replacements, we need to process context
                try:
                    new_code = implement_edit_with_context(
                        data["ecode"],
                        data["reason"],
                        edit_context,
                        data["new_code"]  # Pass original implementation as reference
                    )
                except KeyError as e:
                    print(f"Warning: Missing key '{e}' in edit data. Using original new_code instead.")
                    new_code = data["new_code"]
            
            # Apply the edit based on its type
            if data.get("edit_type") == "insert":
                # For insertions, use the insert_code function
                try:
                    from utils.cbdbg.editing import insert_code
                    insert_result = insert_code(
                        dag, 
                        codebase_structure, 
                        filepath, 
                        data["insert_point"], 
                        new_code
                    )
                    print(f"[DBG DEBUG] {insert_result['summary']}")
                except KeyError as e:
                    print(f"Warning: Missing key '{e}' for insert. Using fallback approach.")
                    # Fallback insert approach if insert_point is missing
                    # Try to get the file content and append to the end
                    from utils.cbdbg.complete_edit import get_code_from_dag_or_structure_modified
                    from utils.cbdbg.complete_formatting import update_code_in_dag_and_structure_modified
                    
                    rawc, rawc_lines = get_code_from_dag_or_structure_modified(dag, codebase_structure, filepath)
                    # Insert at the end of the file
                    updated_lines = rawc_lines + new_code.splitlines()
                    updated_code = "\n".join(updated_lines)
                    update_code_in_dag_and_structure_modified(dag, codebase_structure, filepath, updated_code, updated_lines)
                    print(f"[DBG DEBUG] Fallback insert at end of file {filepath}")
            else:
                # For replacements, use the replace function as before
                try:
                    replace_ecode_in_original(
                        dag, codebase_structure, filepath,
                        data["ecode"], new_code
                    )
                except KeyError as e:
                    print(f"Warning: Missing key '{e}' for replacement. Using fallback approach.")
                    # Fallback replacement approach
                    from utils.cbdbg.complete_edit import get_code_from_dag_or_structure_modified
                    from utils.cbdbg.complete_formatting import update_code_in_dag_and_structure_modified
                    
                    # Just replace the entire file as a last resort
                    update_code_in_dag_and_structure_modified(dag, codebase_structure, filepath, new_code, new_code.splitlines())
                    print(f"[DBG DEBUG] Fallback replace for entire file {filepath}")
            
            # Start intelligent linting in a separate thread concurrently
            # Submit the linting task to run concurrently using the global executor
            logging.info(f"[DBG DEBUG] Linting {filepath} in background")
            lint_future = LINT_EXECUTOR.submit(
                on_file_created_or_edited, 
                filepath, 
                dag, 
                codebase_structure,
                base_dir
            )
            
            # Continue with other tasks while linting runs in background
            # Update the dag and codebase_structure after each successful edit
            # to ensure the model always has the most up-to-date context
            rawc, rawc_lines = get_code_from_dag_or_structure_modified(dag, codebase_structure, filepath)
            
            # Now check the result of the linting (this won't block if already done)
            try:
                lint_success, lint_message = lint_future.result(timeout=0.1)  # Small timeout to avoid blocking
                if lint_success:
                    print(f"[DBG DEBUG] Successfully linted {filepath}: {lint_message}")
                else:
                    print(f"[DBG DEBUG] Could not lint {filepath}: {lint_message}")
            except concurrent.futures.TimeoutError:
                # Linting is still running, don't wait for it
                print(f"[DBG DEBUG] Linting {filepath} is running in background")
            except Exception as e:
                print(f"[DBG DEBUG] Error in background linting of {filepath}: {str(e)}")
            
            # Trigger auto-indexing for the edited file
            if AUTO_INDEX_AVAILABLE:
                try:
                    # Don't wait for indexing to complete
                    on_file_edited(filepath)
                except Exception as e:
                    print(f"[DBG DEBUG] Error triggering auto-indexing for {filepath}: {str(e)}")
            
            # Track as processed
            processed_edits.add(name)
            del edit_summaries[name]

    # Create a background thread for the final linting pass on the complete file
    logging.info(f"[DBG DEBUG] Major Linting {filepath} in background")
    final_lint_future = LINT_EXECUTOR.submit(
        on_file_created_or_edited, 
        filepath, 
        dag, 
        codebase_structure,
        base_dir
    )
    
    # While final linting is happening, generate the file summary
    current_code, _ = get_code_from_dag_or_structure_modified(dag, codebase_structure, filepath)
    
    # Check if any changes were actually made
    was_modified = current_code != original_code
    
    # Generate the file summary even if no changes were made
    if was_modified:
        file_summary = summarize_file_edits(filepath, original_code, dag, codebase_structure)
    else:
        # Create a minimal summary for files that were analyzed but not modified
        file_summary = {
            "summary": "File was analyzed but no changes were needed",
            "modified": False,
            "code_change_count": 0,
            "lines_added": 0,
            "lines_removed": 0
        }
    
    # Ensure all summaries have common fields
    if "modified" not in file_summary:
        file_summary["modified"] = was_modified
    if "code_change_count" not in file_summary:
        file_summary["code_change_count"] = 1 if was_modified else 0
    
    # Check if final linting is done, but don't block for more than 0.5 seconds
    try:
        lint_success, lint_message = final_lint_future.result(timeout=0.5)
        if lint_success:
            print(f"[DBG DEBUG] Final lint successful for {filepath}: {lint_message}")
        else:
            print(f"[DBG DEBUG] Final lint failed for {filepath}: {lint_message}")
    except concurrent.futures.TimeoutError:
        print(f"[DBG DEBUG] Final linting for {filepath} still running in background")
    except Exception as e:
        print(f"[DBG DEBUG] Error in final linting for {filepath}: {str(e)}")
    
    print(f"[DBG DEBUG] ============= FILE SUMMARY =============\n{file_summary}\n============= END FILE SUMMARY =============")
    return file_summary

def summarize_edit(name, old_code, new_code, reason):
    """
    Generates a concise summary of what changed in an edit.
    For large code blocks, chunks the code and builds an iterative summary.
    """
    developer_prompt = """
        You are a code change summarizer. Given the name of what was edited, the original code,
        the new code, and the reason for the edit, create a brief technical summary of what
        specifically changed.

        The summary should be 1-3 sentences and focus only on what actually changed in the
        implementation, not the motivation. For example:
        "Added null check parameter validation and modified return type from void to Result<T>.
        Updated error handling to use custom ValidationException."

        Output only the summary text, no other explanation or formatting.
    """

    # Check if we need chunking based on combined code length
    if isinstance(old_code, list):
        old_code_lines = old_code
    else:
        old_code_lines = old_code.splitlines()

    if isinstance(new_code, list):
        new_code_lines = new_code
    else:
        new_code_lines = new_code.splitlines()

    combined_length = len(old_code_lines) + len(new_code_lines)
    
    if combined_length > 700:
        # We need to chunk the code to fit within model constraints
        # Use a smaller chunk size since we're comparing old and new code
        chunk_size = 350
        
        # Create chunks for both old and new code
        old_chunks = chunk_large_code(old_code_lines, chunk_size)
        new_chunks = chunk_large_code(new_code_lines, chunk_size)
        
        # Determine total number of chunks (use max as they might differ)
        total_chunks = max(len(old_chunks), len(new_chunks))
        
        # Initialize a variable to store the iterative summary
        current_summary = ""
        
        # Process each chunk and iteratively build the summary
        for i in range(total_chunks):
            # Get current chunks
            old_chunk = old_chunks[min(i, len(old_chunks) - 1)]
            old_chunk_text = "\n".join(old_chunk)
            
            new_chunk = new_chunks[min(i, len(new_chunks) - 1)]
            new_chunk_text = "\n".join(new_chunk)
            
            # Modify the developer prompt to indicate chunking
            chunk_developer_prompt = """
                You are a code change summarizer tasked with updating an iterative summary of changes.
                
                You will be given:
                1. The name of what was edited
                2. The original code chunk
                3. The new code chunk
                4. The reason for the edit
                5. A previous summary of changes seen in earlier chunks (if any)
                
                Your job is to:
                
                1. Analyze the specific changes between the original and new code in this chunk
                2. Build upon the previous summary (if provided) without repeating information
                3. Create a coherent, progressive summary that captures all important changes
                4. Focus only on what actually changed in the implementation
                
                The summary should:
                - Be 1-3 sentences for this chunk's changes
                - Use precise technical language
                - Note specific implementation changes, not just the reason/motivation
                - Avoid repeating information already covered in the previous summary
                - Create a natural flow from the previous summary to the new information
                
                This code is being analyzed in multiple chunks due to its size. This is chunk {i+1} of {total_chunks}.
                
                Output only the updated summary text that incorporates both previous information and new changes.
                Do not label or format the response, just provide the flowing text of the complete summary.
            """
            
            # Create user context for this chunk
            chunk_user_context = (
                f"Edit name: {name}\n"
                f"Original code (Chunk {i+1} of {total_chunks}):\n{old_chunk_text}\n\n"
                f"New code (Chunk {i+1} of {total_chunks}):\n{new_chunk_text}\n\n"
                f"Edit reason:\n{reason}\n\n"
            )
            
            # Include previous summary if we have one
            if current_summary:
                chunk_user_context += f"Previous summary:\n{current_summary}\n\n"
                chunk_user_context += f"NOTE: Build upon this previous summary with the changes visible in the current chunk."
            
            # Call the model to get a summary for this chunk
            chunk_summary = call_llm(
                developer_prompt=chunk_developer_prompt,
                user_prompt=chunk_user_context,
                reasoning_effort="high"
            ).strip()
            
            # Update the current summary
            current_summary = chunk_summary
        
        # Return the final iterative summary
        return current_summary
    else:
        # Original code for small edits
        user_context = (
            f"Edit name: {name}\n"
            f"Original code:\n{old_code}\n\n"
            f"New code:\n{new_code}\n\n"
            f"Edit reason:\n{reason}"
        )
        
        return call_llm(
            developer_prompt=developer_prompt,
            user_prompt=user_context,
            reasoning_effort="medium"
        ).strip()

def build_edit_context(processed_edits, edit_summaries, dependency_summaries=None):
    """
    Builds a context string from processed edits to inform dependent changes.
    """
    context_parts = []
    for name in processed_edits:
        if name in edit_summaries:
            context_parts.append(f"{name}: {edit_summaries[name]['summary']}")
    # Include edit summaries from the files on which this file depends
    if dependency_summaries:
        context_parts.append("DEPENDENCY FILE CHANGES:")
        for dep_summary in dependency_summaries:
            context_parts.append(dep_summary)
    return "\n\n".join(context_parts)

def implement_edit_with_context(ecode_str, reason, edit_context, original_implementation):
    """
    Implements an edit with awareness of other related changes that were made.
    """
    if not edit_context:
        return original_implementation
        
    developer_prompt = """
        You are a code editor that is given a code snippet that needs to be edited, the reason for the edit,
        a summary of related changes already made to dependent code, and an initial implementation of the
        changes. The code snippet is the exact section of code that needs modification, the reason explains
        what changes need to be made, the related changes summary describes how dependent code was modified,
        and the initial implementation is a first attempt at the changes that may need revision.

        Your goal is to review and potentially revise the initial implementation to ensure it properly
        accounts for and integrates with the related changes that were already made. The implementation
        should maintain consistency with any modified signatures, types, or patterns established by the
        dependent changes while preserving the original intent of the edit.

        Important guidelines for implementation:
        1. Maintain consistency with changed signatures or types in dependent code
        2. Adapt to any modified error handling approaches
        3. Update any calls to changed functions/methods
        4. Preserve the original edit's intent while integrating with dependencies
        5. Keep the same code style and conventions
        6. Don't introduce unnecessary changes
        7. Ensure proper integration with all dependent changes

        If the initial implementation already properly accounts for all dependencies and maintains
        consistency, output it unchanged. Otherwise, output the revised implementation that properly
        integrates with the dependent changes.

        Output only the final implementation code, exactly as it should appear in the file. Do not include
        any explanatory text or multiple options.

        If your needed edit is to delete the code snippet, output an empty string and nothing else.

        If your edit includes placeholder content (should rarely, if ever, be needed), add a comment to indicate there's a placeholder.

        NEVER nest your code in ``` tags (like the format ```<language> <code>```), just only output the code text.
    """
    
    # Check if we need to chunk the code
    code_lines = ecode_str.splitlines() if isinstance(ecode_str, str) else ecode_str
    original_impl_lines = original_implementation.splitlines() if isinstance(original_implementation, str) else original_implementation
    
    combined_length = len(code_lines) + len(original_impl_lines)
    
    if combined_length > 700:
        # Need to chunk for processing
        chunk_size = 350
        code_chunks = chunk_large_code(code_lines, chunk_size)
        impl_chunks = chunk_large_code(original_impl_lines, chunk_size)
        
        # Process chunks and rebuild
        all_chunks_output = []
        total_chunks = max(len(code_chunks), len(impl_chunks))
        
        for i in range(total_chunks):
            # Get current code chunk
            code_chunk = code_chunks[min(i, len(code_chunks) - 1)]
            code_chunk_text = "\n".join(code_chunk)
            
            # Get current implementation chunk
            impl_chunk = impl_chunks[min(i, len(impl_chunks) - 1)]
            impl_chunk_text = "\n".join(impl_chunk)
            
            # Modify system prompt for chunking
            chunk_developer_prompt = developer_prompt
            if total_chunks > 1:
                chunk_developer_prompt += f"\n\nNOTE: The code being edited is large and has been divided into {total_chunks} chunks. "\
                                      f"You are currently editing chunk {i + 1} of {total_chunks}. "\
                                      f"Some context may be missing due to chunking. Lines marked with '# ...' indicate truncated content."
            
            # Create context for this chunk
            chunk_user_context = (
                f"Code to edit (Chunk {i + 1} of {total_chunks}):\n{code_chunk_text}\n\n"
                f"Edit reason:\n{reason}\n\n"
                f"Related changes already made:\n{edit_context}\n\n"
                f"Initial implementation (Chunk {i + 1} of {total_chunks}):\n{impl_chunk_text}\n\n"
                f"NOTE: This is chunk {i + 1} of {total_chunks}. Focus on edits visible in this chunk."
            )
            
            # Call the model for this chunk
            chunk_response = call_llm(
                developer_prompt=chunk_developer_prompt,
                user_prompt=chunk_user_context,
                reasoning_effort="high"
            ).strip()
            
            all_chunks_output.append(chunk_response)
        
        # Combine all chunks
        return "\n".join(all_chunks_output)
    else:
        # Original code for small edits
        user_context = (
            f"Code to edit:\n{ecode_str}\n\n"
            f"Edit reason:\n{reason}\n\n"
            f"Related changes already made:\n{edit_context}\n\n"
            f"Initial implementation:\n{original_implementation}"
        )
        
        return call_llm(
            developer_prompt=developer_prompt,
            user_prompt=user_context,
            reasoning_effort="high"
        ).strip()

# Register cleanup function to properly shut down the executor when the process exits

@atexit.register
def cleanup_executor():
    """
    Ensures the global thread pool executor is properly shutdown when the process exits.
    This prevents hanging threads and ensures clean process termination.
    """
    if LINT_EXECUTOR is not None:
        print("Shutting down linting executor...")
        LINT_EXECUTOR.shutdown(wait=True)
        print("Linting executor shutdown complete.")