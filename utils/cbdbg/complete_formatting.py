from models import call_llm
from utils.cbdbg.complete_edit import get_code_from_dag_or_structure, chunk_large_code
import re
import logging

##################
# Replace Ecode in Original
##################

def replace_ecode_in_original(dag, codebase_structure, filepath, old_ecode, new_ecode):
    """
    Replaces the old code snippet with the new code snippet in both dag and codebase_structure.
    Uses a more robust approach to handle edge cases and ensure stable replacements.
    
    Important behavior:
    - The function analyzes the first 20 lines of old_ecode as context
    - These context lines are preserved in the replacement
    - The actual edit occurs after these context lines
    - Longer replacements correctly push down subsequent code rather than overwriting it
    - Content surrounding the edited area is NEVER deleted or overwritten
    - Anything below the edited section simply gets displaced downwards
    """
    original_rawc, original_lines = get_code_from_dag_or_structure(dag, codebase_structure, filepath)
    
    # Convert inputs to consistent format
    old_ecode_lines = old_ecode if isinstance(old_ecode, list) else old_ecode.splitlines()
    new_ecode_lines = new_ecode if isinstance(new_ecode, list) else new_ecode.splitlines()
    
    # Identify the context lines (first 20 lines or less if the old code is shorter)
    context_line_count = min(20, len(old_ecode_lines))
    context_lines = old_ecode_lines[:context_line_count]
    edit_lines = old_ecode_lines[context_line_count:]
    
    # Check if the first N lines in new_ecode match the context lines
    # This indicates the model correctly preserved the context as instructed
    preserved_context = True
    if len(new_ecode_lines) >= context_line_count:
        for i in range(context_line_count):
            if i >= len(new_ecode_lines) or new_ecode_lines[i] != old_ecode_lines[i]:
                preserved_context = False
                break
    else:
        preserved_context = False
        
    # If context was preserved, we only want to use the part after the context for replacement
    if preserved_context:
        actual_new_code_lines = new_ecode_lines[context_line_count:]
    else:
        # Otherwise use the whole thing (fallback)
        actual_new_code_lines = new_ecode_lines
    
    # Create string versions for exact matching
    old_block_str = "\n".join(old_ecode_lines)
    context_block_str = "\n".join(context_lines)
    edit_block_str = "\n".join(edit_lines)
    new_block_str = "\n".join(actual_new_code_lines)
    
    # Option to replace the entire file if instructed (only whole file can be fully replaced)
    if len(old_ecode_lines) == len(original_lines) and "".join(old_ecode_lines).strip() == "".join(original_lines).strip():
        # This is a whole file replacement
        new_rawc = "\n".join(new_ecode_lines)
        new_rawc_lines = new_rawc.splitlines()
    elif old_block_str and old_block_str in original_rawc:
        # Direct string replacement when there's an exact match of the entire block
        # Find the start index to ensure we know exactly where the block begins
        start_idx = original_rawc.find(old_block_str)
        # Split the file into before, target, and after sections
        before_part = original_rawc[:start_idx]
        after_part = original_rawc[start_idx + len(old_block_str):]
        # Replace just the target section, preserving everything before and after
        new_rawc = before_part + "\n".join(new_ecode_lines) + after_part
        new_rawc_lines = new_rawc.splitlines()
    elif context_block_str and edit_block_str and context_block_str in original_rawc:
        # Look for the context followed by the edit portion
        context_pos = original_rawc.find(context_block_str)
        if context_pos >= 0:
            # Calculate where the edit portion should be
            expected_edit_pos = context_pos + len(context_block_str)
            
            # Find where the edit block actually starts in the original file
            # This handles cases where there might be extra newlines or spacing
            edit_pos = original_rawc.find(edit_block_str, expected_edit_pos)
            if edit_pos < 0:
                # If we can't find the exact edit portion, use the position right after context
                edit_pos = expected_edit_pos
                edit_end_pos = edit_pos  # Nothing to replace, just insert
            else:
                # Calculate the end position of the edit block
                edit_end_pos = edit_pos + len(edit_block_str)
            
            # Split the file into three parts: before context, context itself, and after edit
            before_context = original_rawc[:context_pos]
            after_edit = original_rawc[edit_end_pos:]
            
            # Reassemble the file with the new code inserted at the proper position
            # This preserves everything before and after the edited section
            new_rawc = before_context + context_block_str + new_block_str + after_edit
            new_rawc_lines = new_rawc.splitlines()
    else:
        # If exact match isn't found, try line-based approach with improved matching
        lines = original_lines
        
        # Try to find the best match for the old_ecode block in the original file
        best_match_index = -1
        best_match_score = 0
        
        # First try perfect matching for the entire block
        for i in range(len(lines) - len(old_ecode_lines) + 1):
            perfect_match = True
            for j in range(len(old_ecode_lines)):
                if i + j >= len(lines) or lines[i + j] != old_ecode_lines[j]:
                    perfect_match = False
                    break
            
            if perfect_match:
                best_match_index = i
                break
        
        # If no perfect match for the whole block, try matching just the context lines
        if best_match_index == -1 and len(context_lines) > 0:
            for i in range(len(lines) - len(context_lines) + 1):
                perfect_context_match = True
                for j in range(len(context_lines)):
                    if i + j >= len(lines) or lines[i + j] != context_lines[j]:
                        perfect_context_match = False
                        break
                
                if perfect_context_match:
                    # Found the context, the edit point is right after
                    best_match_index = i
                    break
        
        # If still no match, try fuzzy matching based on line similarity
        if best_match_index == -1 and len(old_ecode_lines) > 0:
            for i in range(len(lines)):
                match_score = 0
                # Don't require the entire block to match, just look for the best starting point
                for j in range(min(len(old_ecode_lines), len(lines) - i)):
                    # Calculate similarity between lines (simple string matching for now)
                    orig_line = lines[i + j].strip()
                    ecode_line = old_ecode_lines[j].strip()
                    
                    # Count matching characters
                    if orig_line == ecode_line:
                        match_score += 1
                    elif orig_line and ecode_line:
                        # Some partial matching heuristic
                        common_prefix_len = 0
                        for k in range(min(len(orig_line), len(ecode_line))):
                            if orig_line[k] == ecode_line[k]:
                                common_prefix_len += 1
                            else:
                                break
                        
                        if common_prefix_len > 0:
                            match_score += common_prefix_len / max(len(orig_line), len(ecode_line))
                
                # If this match is better than our current best, update
                if match_score > best_match_score:
                    best_match_score = match_score
                    best_match_index = i
        
        if best_match_index != -1:
            # We found a match, calculate the exact replacement range
            if preserved_context:
                # If context is preserved, we only replace the edit portion
                context_end_index = best_match_index + len(context_lines)
                # Determine how much of the edit section we can match
                edit_match_length = 0
                for j in range(len(edit_lines)):
                    if context_end_index + j < len(lines) and lines[context_end_index + j] == edit_lines[j]:
                        edit_match_length += 1
                    else:
                        break
                
                edit_end_index = context_end_index + edit_match_length
                
                # Keep everything before the edit point and everything after the edit
                # This ensures surrounding content is preserved
                updated_lines = lines[:context_end_index] + actual_new_code_lines + lines[edit_end_index:]
            else:
                # If no clear context boundary, we need to be careful about replacement
                # Try to identify how much of the beginning of old_ecode matches
                match_length = 0
                for j in range(len(old_ecode_lines)):
                    if best_match_index + j < len(lines) and lines[best_match_index + j] == old_ecode_lines[j]:
                        match_length += 1
                    else:
                        break
                
                # Calculate end index based on how much matched
                end_index = best_match_index + match_length
                
                # Replace only the portion that matched, preserving everything else
                updated_lines = lines[:best_match_index] + new_ecode_lines + lines[end_index:]
                
            new_rawc = "\n".join(updated_lines)
            new_rawc_lines = updated_lines
        else:
            # Special handling for when no good match is found
            # Instead of adding a comment and putting code at the end,
            # let's try to find the best insertion point based on the content
            
            # Look for imports, class definitions, or function definitions that might give a clue
            import_section_end = 0
            class_section_start = len(original_lines)
            
            # Find the end of imports
            for i, line in enumerate(original_lines):
                stripped = line.strip()
                if stripped.startswith(('import ', 'from ')) and i > import_section_end:
                    import_section_end = i + 1
            
            # Determine what we're trying to add (class, function, variable, etc.)
            adding_class = any(line.strip().startswith('class ') for line in new_ecode_lines)
            adding_function = any(line.strip().startswith('def ') for line in new_ecode_lines)
            adding_import = any(line.strip().startswith(('import ', 'from ')) for line in new_ecode_lines)
            
            if adding_import:
                # Add imports at the end of the import section
                insert_point = import_section_end
                print(f"No exact match found, inserting new imports at line {insert_point}")
                updated_lines = original_lines[:insert_point] + new_ecode_lines + original_lines[insert_point:]
            elif adding_class:
                # Add classes at the end of the file or before the last class
                print(f"No exact match found, inserting new class definition at the end")
                # Add two blank lines before class definition if the file doesn't end with blank lines
                if original_lines and original_lines[-1].strip():
                    updated_lines = original_lines + ['', ''] + new_ecode_lines
                else:
                    updated_lines = original_lines + new_ecode_lines
            elif adding_function:
                # Add functions right after imports and before classes
                # Or at the end of similar function definitions
                similar_function_end = import_section_end
                for i, line in enumerate(original_lines):
                    if line.strip().startswith('def '):
                        similar_function_end = i + 1
                        # Look for the end of this function (next def or class)
                        for j in range(i + 1, len(original_lines)):
                            if original_lines[j].strip().startswith(('def ', 'class ')):
                                break
                            similar_function_end = j + 1
                
                print(f"No exact match found, inserting new function at line {similar_function_end}")
                updated_lines = original_lines[:similar_function_end] + ['', ''] + new_ecode_lines + original_lines[similar_function_end:]
            else:
                # For other content, add at the end with a warning comment
                print(f"Warning: Could not find exact match for code to replace in {filepath}. " +
                      "Appending new code at the end of the file with a warning comment.")
                
                warning_comment = "\n\n# WARNING: The following code was intended to replace existing code, but the exact match wasn't found:\n\n"
                new_rawc = original_rawc + warning_comment + "\n".join(new_ecode_lines)
                new_rawc_lines = new_rawc.splitlines()
                return  # Early return to skip the update below
            
            new_rawc = "\n".join(updated_lines)
            new_rawc_lines = updated_lines
    
    # Print streaming changes
    print(f"\n[EDIT] {filepath}")
    lines_removed = len(old_ecode_lines)
    lines_added = len(new_ecode_lines)
    print(f"Lines removed: {lines_removed}, Lines added: {lines_added}")
    
    # Show the actual changes (up to 10 lines each way to keep output reasonable)
    max_lines = 10
    for i, line in enumerate(old_ecode_lines[:max_lines]):
        print(f"- {line}")
    if len(old_ecode_lines) > max_lines:
        print(f"- ... ({len(old_ecode_lines) - max_lines} more lines)")
    
    for i, line in enumerate(new_ecode_lines[:max_lines]):
        print(f"+ {line}")
    if len(new_ecode_lines) > max_lines:
        print(f"+ ... ({len(new_ecode_lines) - max_lines} more lines)")
    
    # Update the code in both structures
    update_code_in_dag_and_structure(dag, codebase_structure, filepath, new_rawc, new_rawc_lines)

##################
# Update Code in DAG and Structure
##################

def update_code_in_dag_and_structure(dag, codebase_structure, filepath, new_rawc, new_rawc_lines):
    """
    Saves the new code into both dag and codebase_structure under the correct filepath.
    Also handles creation of new files in the structure if they don't exist.
    """
    # Update the file in the DAG
    if filepath in dag:
        dag[filepath]["rawc"] = new_rawc
        if "analysis" not in dag[filepath]:
            dag[filepath]["analysis"] = {}
        dag[filepath]["analysis"]["rawc_lines"] = new_rawc_lines
        dag[filepath]["rawc_lines"] = new_rawc_lines
    else:
        # File doesn't exist in DAG, add it
        file_extension = filepath.split('.')[-1].lower() if '.' in filepath else ''
        programming_language = determine_language_from_filepath(filepath)
        
        dag[filepath] = {
            "rawc": new_rawc,
            "rawc_lines": new_rawc_lines,
            "analysis": {
                "rawc_lines": new_rawc_lines
            },
            "filepath": filepath,
            "programming_language": programming_language,
            "description": f"Newly created file: {filepath.split('/')[-1]}"
        }
        print(f"Created new file entry in DAG: {filepath}")

    # Update the file in the codebase structure
    segments = filepath.split("/")
    current = codebase_structure
    
    # Navigate through existing segments
    for i, seg in enumerate(segments):
        if seg in current:
            if i == len(segments) - 1:
                # We've reached the file node, update it
                current[seg]["rawc"] = new_rawc
                current[seg]["rawc_lines"] = new_rawc_lines
                # If the structure has these fields, update them too
                if "filepath" in current[seg]:
                    current[seg]["filepath"] = filepath
                return
            current = current[seg]
        else:
            # If this is the last segment (file), create it
            if i == len(segments) - 1:
                programming_language = determine_language_from_filepath(filepath)
                current[seg] = {
                    "rawc": new_rawc,
                    "rawc_lines": new_rawc_lines,
                    "filepath": filepath,
                    "programming_language": programming_language,
                    "description": f"Newly created file: {seg}"
                }
                print(f"Created new file entry in codebase structure: {filepath}")
                return
            # Try to create intermediate directory if needed
            current[seg] = {}
            current = current[seg]



def update_code_in_dag_and_structure_modified(dag, codebase_structure, filepath, new_rawc, new_rawc_lines, base_dir=None):
    """
    Saves the new code into both dag and codebase_structure under the correct filepath.
    Also handles creation of new files in the structure if they don't exist.
    
    Args:
        dag: The DAG structure
        codebase_structure: The codebase structure
        filepath: The full path to the file
        new_rawc: The new raw code to save
        new_rawc_lines: The new raw code lines to save
        base_dir: Optional base directory to strip from filepath
    """
    #remove if coming from timemachine
    filepath = re.sub(r'^timemachine_logs/snapshot_\d+/', '', filepath)
    # Strip base_dir from filepath if provided
    if base_dir and filepath.startswith(base_dir):
        rel_path = filepath[len(base_dir):].lstrip('/')
    else:
        rel_path = filepath
    
    filename = rel_path.split("/")[-1]
    logging.info(f"Updating file: {rel_path}")
    logging.info(new_rawc_lines)
    
    # Update the file in the DAG
    if rel_path in dag:
        dag[rel_path]["rawc"] = new_rawc
        if "analysis" not in dag[rel_path]:
            dag[rel_path]["analysis"] = {}
        dag[rel_path]["analysis"]["rawc_lines"] = new_rawc_lines
        if "rawc_lines" in dag[rel_path]:
            dag[rel_path]["rawc_lines"] = new_rawc_lines
        logging.info(f"Updated existing file in DAG: {rel_path}")
    else:
        # File doesn't exist in DAG, add it
        programming_language = determine_language_from_filepath(filename)
        
        dag[rel_path] = {
            "rawc": new_rawc,
            "rawc_lines": new_rawc_lines,
            "analysis": {
                "rawc_lines": new_rawc_lines
            },
            "info": {
                "filename": filename,
                "filepath": rel_path,
                "file_description": f"Newly created file: {rel_path}",
                "programming_language": programming_language,
                "dependencies": []
            },
            "dependencies": []
        }
        logging.info(f"Created new file entry in DAG: {rel_path}")

    # Update the file in the codebase structure
    # First split the path into components
    path_components = rel_path.split("/")
    
    # Create/navigate the path in the codebase structure
    current = codebase_structure
    for i, component in enumerate(path_components):
        # If this is the last component (the file itself)
        if i == len(path_components) - 1:
            # If the file exists, update it
            if component in current:
                current[component]["rawc"] = new_rawc
                current[component]["rawc_lines"] = new_rawc_lines
                print(f"Updated existing file in codebase structure: {rel_path}")
            else:
                # Create a new file entry
                programming_language = determine_language_from_filepath(filename)
                current[component] = {
                    "filename": filename,
                    "filepath": rel_path,
                    "rawc": new_rawc,
                    "rawc_lines": new_rawc_lines,
                    "description": f"Newly created file: {rel_path}",
                    "programming_language": programming_language,
                    "summary": ""
                }
                print(f"Created new file entry in codebase structure: {rel_path}")
        else:
            # This is a directory component
            if component not in current:
                # Create the directory if it doesn't exist
                current[component] = {}
                print(f"Created directory in codebase structure: {component}")
            current = current[component]

def determine_language_from_filepath(filepath):
    """
    Determines the programming language based on file extension and content.
    Uses an LLM to analyze the file's content and extension to determine
    the language accurately, including frameworks and specific file types.
    """
    from models import call_llm, count_tokens
    
    # Get the file extension
    ext = filepath.split('.')[-1].lower() if '.' in filepath else ''
    
    try:
        # Try to read the first part of the file for content analysis
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read(50000)  # Read up to 50000 characters
            
        # Count tokens to ensure we stay under the limit
        token_count = count_tokens(content)
        if token_count > 1000:
            # Truncate to approximately 1000 tokens
            content = content[:int(len(content) * (1000 / token_count))]
    except Exception as e:
        # If file can't be read (binary file, permission error, etc.)
        content = f"[Unable to extract text content: {str(e)}]"
    
    # Define system prompt for language detection
    developer_prompt = """
    You are a programming language detector. Given a file extension and the beginning of a file's content, 
    identify the exact programming language, framework, or file type. 
    
    Guidelines:
    - Return ONLY the name of the language/framework/file type - no other text
    - Use standard abbreviations (JS not JavaScript, HTML not HyperText Markup Language)
    - Identify frameworks when possible (React, Vue, Angular, Django, etc.)
    - For non-programming files, identify the file type (PNG, JPEG, PDF, etc.)
    - For binary files where text can't be extracted, rely on the extension
    - For unknown file types, return "Unknown"
    
    Examples of valid outputs:
    - Python
    - React JS
    - TypeScript
    - C#
    - Go
    - HTML
    - CSS
    - SQL
    - Shell
    - Markdown
    - YAML
    - XML
    - JSON
    - PNG
    - JPEG
    - GIF
    - PDF
    - DOCX
    - XLSX
    """
    
    # Create prompt for the model
    user_prompt = f"""
    File Extension: {ext}
    
    File Content (first 1000 tokens):
    {content}
    """
    
    # Call the model to determine the language
    language = call_llm(
        developer_prompt=developer_prompt,
        user_prompt=user_prompt,
        reasoning_effort="medium"
    ).strip()
    
    return language

##################
# Gather Dependency Summaries
##################

def gather_dependency_summaries(files_and_deps, filepath, file_summaries):
    """
    Returns a list of file-level summaries for each dependency of 'filepath'.
    """
    deps = files_and_deps.get("dependencies", {}).get(filepath, [])
    return [file_summaries[d] for d in deps if d in file_summaries]

##################
# Summarize File Edits
##################

def summarize_file_edits(filepath, original_code, dag, codebase_structure):
    """
    Generates a detailed changelog by comparing the original and updated versions of the file.
    Returns a concise but informative summary of all changes made.
    
    Returns:
        dict: A dictionary containing summary information including a text summary,
              modification status, and other metadata about the changes
    """
    updated_rawc, _ = get_code_from_dag_or_structure(dag, codebase_structure, filepath)
    
    # Fast path - if files are identical, no need to call the model
    if original_code == updated_rawc:
        return {
            "summary": "No changes were made to this file",
            "modified": False,
            "code_change_count": 0,
            "lines_added": 0,
            "lines_removed": 0
        }
    
    developer_prompt = """
        You are a code change summarizer tasked with generating a clear and informative changelog entry.
        You will be given:
        1. The filepath that was modified
        2. The original code before any changes
        3. The updated code after all changes
        
        Generate a detailed but concise changelog that describes the key changes made to this file.
        Focus on concrete, specific changes such as:
        - Modified function/method signatures or return types
        - Changes to class interfaces or attributes
        - Updates to logic, control flow, or algorithms
        - Added, modified, or removed functions/methods/classes
        - Changes to error handling or validation
        - Updates to dependencies, imports, or configurations
        - Performance or security-related changes
        
        Guidelines for the changelog:
        1. Start with a high-level summary of the change purpose (1 sentence)
        2. List specific technical changes in a clear, organized way
        3. Note any breaking changes or backward compatibility impacts
        4. Mention any significant behavioral changes
        5. Include relevant version numbers or dependencies if changed
        
        The changelog should be technical but readable, aimed at other developers who need to understand
        what changed and how it might affect their code.
        
        Output only the changelog text in clear, concise language. No other explanation or formatting.
        Aim for 3-7 sentences total, depending on the scope of changes.
    """
    
    # Check if we need to chunk the code based on combined length
    original_lines = original_code.splitlines()
    updated_lines = updated_rawc.splitlines()
    combined_length = len(original_lines) + len(updated_lines)
    
    if combined_length > 700:
        # We need to chunk both files with roughly equal sizes
        # Aim for each chunk to be at most 350 lines (half of 700) to fit both original and updated
        chunk_size = 350
        
        # Create chunks for original and updated code
        original_chunks = chunk_large_code(original_lines, chunk_size)
        updated_chunks = chunk_large_code(updated_lines, chunk_size)
        
        # Determine total number of chunks (take max of both)
        total_chunks = max(len(original_chunks), len(updated_chunks))
        
        # Process each chunk and collect results
        all_summaries = []
        
        for i in range(total_chunks):
            # Get the current chunk of original code
            original_chunk = original_chunks[min(i, len(original_chunks) - 1)]
            original_chunk_text = "\n".join(original_chunk)
            
            # Get the current chunk of updated code
            updated_chunk = updated_chunks[min(i, len(updated_chunks) - 1)]
            updated_chunk_text = "\n".join(updated_chunk)
            
            # Modify the developer prompt to indicate chunking
            chunk_developer_prompt = developer_prompt
            if total_chunks > 1:
                chunk_developer_prompt += f"\n\nNOTE: The code being analyzed is large and has been divided into {total_chunks} chunks. "\
                                         f"You are currently analyzing chunk {i + 1} of {total_chunks}. "\
                                         f"Some context may be missing due to chunking. "\
                                         f"Focus on changes visible in this chunk only."
            
            # Create user context for this chunk
            chunk_user_context = (
                f"File: {filepath}\n\n"
                f"Original code (Chunk {i + 1} of {total_chunks}):\n{original_chunk_text}\n\n"
                f"Updated code (Chunk {i + 1} of {total_chunks}):\n{updated_chunk_text}\n\n"
                f"NOTE: This is chunk {i + 1} of {total_chunks}. Please focus on changes visible in this chunk."
            )
            
            # Call the model for this chunk
            chunk_summary = call_llm(
                developer_prompt=chunk_developer_prompt,
                user_prompt=chunk_user_context,
                reasoning_effort="high"
            ).strip()
            
            all_summaries.append(chunk_summary)
        
        # Combine the summaries with a header for each chunk
        combined_summary = ""
        if total_chunks > 1:
            combined_summary = f"Changes to {filepath} (analyzed in {total_chunks} chunks due to file size):\n\n"
            for i, summary in enumerate(all_summaries):
                combined_summary += f"CHUNK {i + 1} CHANGES:\n{summary}\n\n"
            
            # Remove the last newlines
            combined_summary = combined_summary.rstrip()
        else:
            combined_summary = all_summaries[0]
        
        summary_text = combined_summary
    else:
        # Original code for small files
        user_context = (
            f"File: {filepath}\n\n"
            f"Original code:\n{original_code}\n\n"
            f"Updated code:\n{updated_rawc}"
        )
        
        summary_text = call_llm(
            developer_prompt=developer_prompt,
            user_prompt=user_context,
            reasoning_effort="high"
        ).strip()
    
    # Count line differences
    original_lines = original_code.splitlines()
    updated_lines = updated_rawc.splitlines()
    
    # Create a standardized summary object
    return {
        "summary": summary_text,
        "modified": True,
        "code_change_count": 1,  # Could be refined with more detailed analysis
        "lines_added": max(0, len(updated_lines) - len(original_lines)),
        "lines_removed": max(0, len(original_lines) - len(updated_lines))
    }