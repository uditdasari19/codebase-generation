from models import call_llm, call_37_sonnet
from search import search_answer, search_answer_with_refinement
import re
import logging

##################
# Chunking Utilities 
##################

def chunk_large_code(code_or_lines, max_chunk_size=700):
    """
    Chunks large code blocks into smaller pieces, respecting indentation boundaries.
    If code is over 700 lines, it will be split into chunks of ~700 lines each.
    Chunks will never cut off functions, loops, classes or other indented blocks
    unless the block itself is longer than 500 lines.
    
    Args:
        code_or_lines: Either a string of code or a list of code lines
        max_chunk_size: Maximum number of lines per chunk (default 700)
    
    Returns:
        A list of code chunks, each chunk is a list of strings (lines)
    """
    # Convert string to list of lines if needed
    if isinstance(code_or_lines, str):
        code_lines = code_or_lines.splitlines()
    else:
        code_lines = code_or_lines
    
    # If the code is small enough, return it as a single chunk
    if len(code_lines) <= max_chunk_size:
        return [code_lines]
    
    chunks = []
    current_chunk = []
    current_indentation_stack = []  # Track indentation levels
    
    i = 0
    while i < len(code_lines):
        line = code_lines[i]
        
        # Skip empty lines
        if not line.strip():
            current_chunk.append(line)
            i += 1
            continue
        
        # Calculate indentation level of current line
        indent_level = len(line) - len(line.lstrip())
        
        # If we're at a new block start (increased indentation)
        if current_indentation_stack and indent_level > current_indentation_stack[-1]:
            current_indentation_stack.append(indent_level)
        
        # If we're ending a block (decreased indentation)
        while current_indentation_stack and indent_level < current_indentation_stack[-1]:
            current_indentation_stack.pop()
            
        # Add the current line to the chunk
        current_chunk.append(line)
        
        # Check if we should end the current chunk
        is_at_block_boundary = (not current_indentation_stack or 
                               indent_level <= current_indentation_stack[0])
        
        long_chunk = len(current_chunk) >= max_chunk_size
        
        if long_chunk and (is_at_block_boundary or len(current_chunk) >= max_chunk_size + 200):
            # Get the name of the current block if we're truncating in the middle
            truncate_message = ""
            if not is_at_block_boundary:
                # Try to find what we're truncating
                block_type = "block"
                block_name = "unknown"
                
                # Look backward to find the start of the block
                for j in range(len(current_chunk) - 1, -1, -1):
                    check_line = current_chunk[j]
                    # Look for function/class/loop definitions
                    if re.search(r'^\s*def\s+(\w+)', check_line):
                        block_type = "function"
                        match = re.search(r'^\s*def\s+(\w+)', check_line)
                        if match:
                            block_name = match.group(1)
                        break
                    elif re.search(r'^\s*class\s+(\w+)', check_line):
                        block_type = "class"
                        match = re.search(r'^\s*class\s+(\w+)', check_line)
                        if match:
                            block_name = match.group(1)
                        break
                    elif re.search(r'^\s*for\s+', check_line) or re.search(r'^\s*while\s+', check_line):
                        block_type = "loop"
                        break
                
                # Calculate remaining lines in this block
                remaining_lines = 0
                temp_indent = indent_level
                for j in range(i + 1, len(code_lines)):
                    if len(code_lines[j]) - len(code_lines[j].lstrip()) <= temp_indent and code_lines[j].strip():
                        break
                    remaining_lines += 1
                
                truncate_message = f"... {block_type} {block_name} truncated at this point, {remaining_lines} lines remaining"
                
            # Add the chunks
            chunks.append(current_chunk)
            
            # Start a new chunk
            current_chunk = []
            if truncate_message:
                current_chunk.append(f"# {truncate_message}")
            
            # Reset indentation tracking for the new chunk
            current_indentation_stack = []
            
        i += 1
    
    # Add the final chunk if there's anything left
    if current_chunk:
        chunks.append(current_chunk)
    
    return chunks

def create_chunked_prompt(developer_prompt, user_context, code_content, chunk_idx=0, total_chunks=1):
    """
    Creates a modified prompt for chunked code content.
    
    Args:
        developer_prompt: Original system prompt
        user_context: The user context template
        code_content: The current chunk of code content
        chunk_idx: Index of the current chunk (0-based)
        total_chunks: Total number of chunks
    
    Returns:
        Tuple of (modified_developer_prompt, modified_user_context)
    """
    modified_developer_prompt = developer_prompt
    
    # Add chunking awareness to system prompt if chunking is happening
    if total_chunks > 1:
        chunking_note = f"\n\nNOTE: The code being processed is large and has been divided into {total_chunks} chunks. "\
                        f"You are currently processing chunk {chunk_idx + 1} of {total_chunks}. "\
                        f"Some context may be missing due to this chunking process. "\
                        f"Lines marked with '# ...' indicate truncated content."
        
        modified_developer_prompt += chunking_note
    
    modified_user_context = user_context.replace('{code_content}', code_content)
    
    return modified_developer_prompt, modified_user_context

##################
# Get Code From DAG or Structure
##################

def get_code_from_dag_or_structure(dag, codebase_structure, filepath):
    """
    Utility to retrieve the rawc and rawc_lines from the dag or file structure.
    """
    if filepath in dag:
        entry = dag[filepath]
        rawc = entry.get("rawc", "")
        rawc_lines = entry.get("analysis", {}).get("rawc_lines", [])
        if not rawc_lines and entry.get("rawc_lines"):
            rawc_lines = entry["rawc_lines"]
        return rawc, rawc_lines
    segments = filepath.split("/")
    current = codebase_structure
    for seg in segments:
        if seg in current:
            current = current[seg]
        else:
            return "", []
    rawc = current.get("rawc", "")
    rawc_lines = current.get("rawc_lines", [])
    return rawc, rawc_lines



def get_code_from_dag_or_structure_modified(dag, codebase_structure, filepath, base_dir=None):
    """
    Utility to retrieve the rawc and rawc_lines from the dag or file structure.
    Assumes the relative path will always be a direct key in the dag.
    
    Args:
        dag: The DAG structure
        codebase_structure: The codebase structure
        filepath: The full path to the file
        base_dir: Optional base directory to strip from filepath
        
    Returns:
        tuple: (rawc, rawc_lines) for the specified file
    """
    
    #remove if coming from timemachine
    filepath = re.sub(r'^timemachine_logs/snapshot_\d+/', '', filepath)
    logging.info(f"Looking for filepath: {filepath}")
    logging.info(f"Looking for base_dir: {base_dir}")
    # Strip base_dir from filepath if provided
    if base_dir and filepath.startswith(base_dir):
        rel_path = filepath[len(base_dir):].lstrip('/')
    else:
        rel_path = filepath
    
    logging.info(f"Looking for file: {rel_path}")
    
    # Direct lookup in DAG using rel_path
    if rel_path in dag:
        entry = dag[rel_path]
        rawc = entry.get("rawc", "")
        rawc_lines = entry.get("analysis", {}).get("rawc_lines", [])
        if not rawc_lines and entry.get("rawc_lines"):
            rawc_lines = entry["rawc_lines"]
        return rawc, rawc_lines
    
    # If not found in DAG, try codebase_structure
    # First split the path into components
    path_components = rel_path.split("/")
    
    # Navigate through the components in the codebase structure
    current = codebase_structure
    for i, component in enumerate(path_components):
        if component in current:
            current = current[component]
            
            # If this is the final component and has rawc, return it
            if i == len(path_components) - 1 and isinstance(current, dict) and "rawc" in current:
                return current.get("rawc", ""), current.get("rawc_lines", [])
        else:
            # Path component not found
            break
    
    # If we got here, file was not found
    logging.info(f"Could not find file: {rel_path} in either structure")
    return "", []
##################
# Get Edit/NoEdit Response
##################

def get_edit_noedit_response(filepath, user_edit_prompt, rawc, codebase_structure):
    """
    Calls the model to find which sections (functions, classes, variables, etc.)
    to edit or not edit, along with any dependencies inside the file.
    """
    developer_prompt = ("""
        You are a codebase editor that is given a file path in a codebase and the file's raw code, a debug/edit request, and a codebase brief,
        which contains the filepath, description, and programming language of each file in the codebase. 
                        
        The debug/edit request is the request containing information on the changes or patches desired
        for the codebase, it may contain clarifying questions and responses, which are any additional information provided by follow-up
        questions that were asked to the user to gain more context on the edit request. If they are present,
        they can be used to further contextualize the debug/edit request. 
                        
        Based on the debug/edit request you should determine what in the file should be edited to fulfill the request
        given the file's raw code. You should use the codebase to contextualize the file's code to ensure your suggested
        edit categories are as appropriate and accurate as possible. You should also consider any internal dependencies among the 
        code in the file, such as when a function is called from another function in the same file. If a function is edited, and 
        another function in the same file uses the edited function, then the edited function should be listed as a dependency of 
        the other function.
        
        IMPORTANT: For each edit, you need to determine the best approach:
        1. EDIT - Replace existing code with new code
        2. INSERT - Add new code at a specific location without replacing anything
        
        You should use the "insert" approach when:
        - Adding a new function, class, or method that doesn't replace an existing one
        - Adding new imports at the top of a file
        - Adding new code blocks that don't replace existing functionality
        - Adding documentation or comments in a new location
        
        You should use the "edit" approach when:
        - Modifying existing functions, classes, or variables
        - Fixing bugs in existing code
        - Changing the implementation of existing functionality
        - Refactoring code while maintaining its purpose
                        
        Your goal is to output a structured JSON object with THREE fields: "edit", "insert", and "noedit". 
        
        The "edit" field comprises all aspects of the code that should be modified by replacing existing code.
        
        The "insert" field identifies locations where new code should be added without replacing anything. For each item in this category, 
        you must specify an "insert_point" which is a line number (0-based) where the new code should be inserted.
        
        The "noedit" field comprises all aspects of the code that under no circumstances should be edited/should remain unchanged; 
        "noedit" should be largely based on the debug/edit request, not necessarily just all of the contents of the code that 
        are not in "edit" or "insert".
        
        Inside of each field, you should break down the code into categories:
        "functions", "classes", "custom_types" (which includes enums, interfaces, records, etc. - named types except for not variables and classes), 
        "variables", "config_code", "testing", "external_imports" (non-standard imports, e.g., files in the codebase that are not general modules
        available for import in the programming language of the file), and "general_imports" (general modules available for import in the programming 
        language of the file). Only include categories that are present in the file and need to be added to "edit", "insert", or "noedit" (in other words,
        no category in any field should ever be empty). 
        
        In each category, you should list the items in the category (the name of the item should be given by the name in the file 
        (e.g., the name of the function, class, variable, etc.), or given a unique identifier if the name is used more than once in the file) 
        that should be edited, inserted, or made immutable, and provide a "reason" for why it should be edited, inserted, or made immutable. 
        
        For items in the "insert" category, you MUST also include an "insert_point" field specifying the line number (0-based) where the 
        new code should be inserted.
        
        The "reason" should be a 1-5 sentence technical summary on what should be changed and the purpose of changing it. If an item is a dependency of 
        another item, e.g., changes to the format of a class then changes the format of a function, such dependencies should be listed in the "dependencies" field
        (again, no need to include the field if there are no dependencies).
                        
        Here is an example JSON object of the output format:
        {
            "edit": {
                "functions": [
                    {
                        "name": "process_data",
                        "reason": "Need to add error handling for invalid input formats and update return type to include error status.",
                        "dependencies": ["validate_input", "format_output"]
                    },
                    {
                        "name": "validate_input",
                        "reason": "Add new validation rules for the updated input format requirements."
                    }
                ],
                "variables": [
                    {
                        "name": "MAX_RETRIES",
                        "reason": "Increase retry limit to handle intermittent network issues."
                    }
                ],
                "external_imports": [
                    {
                        "name": "from utils import error_handler",
                        "reason": "Need to import error handling utilities for the new validation system."
                    }
                ]
            },
            "noedit": {
                "functions": [
                    {
                        "name": "format_output",
                        "reason": "Output format must remain consistent with existing integrations."
                    }
                ],
                "classes": [
                    {
                        "name": "DataProcessor",
                        "reason": "Core class structure must be maintained for backward compatibility."
                    }
                ],
                "general_imports": [
                    {
                        "name": "import json",
                        "reason": "Required for core JSON processing functionality."
                    }
                ]
            }
        }

        You must output a valid JSON object following this exact format. Do not include any explanatory text before or after the JSON.
        The names in categories should not be too long or even code snippets, except in the import cases, like "from utils import error_handler"
        in the example. Again, Only include categories that have items in them, and ensure all items have the required fields.
                     
        NEVER nest your code in ``` tags (like the format ```<language> <code>```), just only output the code text.
        """
    )
    
    codebase_brief = build_codebase_brief_from_dag(codebase_structure)
    
    # Check if code needs to be chunked
    code_lines = rawc.splitlines()
    if len(code_lines) > 700:
        chunks = chunk_large_code(code_lines)
        all_responses = []
        
        for i, chunk in enumerate(chunks):
            chunk_content = "\n".join(chunk)
            # Create user context for this chunk
            chunk_user_context = (
                f"File path: {filepath}\n\n"
                f"Code:\n{chunk_content}\n\n"
                f"Edit/debug request:\n{user_edit_prompt}\n\n"
                f"Codebase brief:\n{codebase_brief}\n"
                f"NOTE: This is chunk {i+1} of {len(chunks)} of the file."
            )
            
            # Modify system prompt to indicate chunking
            chunk_developer_prompt = developer_prompt
            if len(chunks) > 1:
                chunk_developer_prompt += f"\n\nNOTE: The code being analyzed is large and has been divided into {len(chunks)} chunks. You are currently analyzing chunk {i+1} of {len(chunks)}. Some context may be missing due to chunking."
            
            # Call the model for this chunk
            chunk_response = call_llm(
                developer_prompt=chunk_developer_prompt,
                user_prompt=chunk_user_context,
                reasoning_effort="high"
            )
            all_responses.append(chunk_response)
        
        # Combine the responses (this will need to be parsed and merged properly)
        # For now, we'll just use the response from the first chunk as a simplified approach
        # A more robust implementation would merge the JSON responses
        response = all_responses[0]
    else:
        # Original code for small files
        user_context = (
            f"File path: {filepath}\n\n"
            f"Code:\n{rawc}\n\n"
            f"Edit/debug request:\n{user_edit_prompt}\n\n"
            f"Codebase brief:\n{codebase_brief}\n"
        )
        response = call_llm(
            developer_prompt=developer_prompt,
            user_prompt=user_context,
            reasoning_effort="high"
        )
    
    return response

##################
# Build Codebase Brief from DAG or Structure
##################

def build_codebase_brief_from_dag(codebase_structure):
    """
    Returns a short text with each file path and description.
    """
    out_lines = []
    def recurse_fs(fs):
        for k, v in fs.items():
            if isinstance(v, dict):
                if "filepath" in v and "description" in v and "programming_language" in v:
                    out_lines.append(f"{v['filepath']}: {v['description']}, {v['programming_language']}")
                else:
                    recurse_fs(v)
    recurse_fs(codebase_structure)
    print(f"[DBG DEBUG] ============= BUILD CODEBASE BRIEF =============\n{out_lines}\n============= END BUILD CODEBASE BRIEF =============")
    return "\n".join(out_lines)

##################
# Parse Edit/NoEdit
##################

def parse_edit_noedit(response):
    """
    Parse the model's structured JSON output describing edits, inserts, and no-edits.
    
    Expected format:
    {
        "edit": {
            "functions": [
                {
                    "name": "function_name",
                    "reason": "reason for edit",
                    "dependencies": ["dep1", "dep2"]  # optional
                }
            ],
            "classes": [...],
            "custom_types": [...],
            "variables": [...],
            "config_code": [...],
            "testing": [...],
            "external_imports": [...],
            "general_imports": [...]
        },
        "insert": {
            "functions": [
                {
                    "name": "function_name",
                    "reason": "reason for insert",
                    "insert_point": 42,  # line number where to insert
                    "dependencies": ["dep1", "dep2"]  # optional
                }
            ],
            // same categories as "edit"
        },
        "noedit": {
            // same structure as "edit"
        }
    }
    """
    try:
        import json
        parsed = json.loads(response.strip())
        
        # Validate expected structure
        if not isinstance(parsed, dict):
            raise ValueError("Response must be a JSON object")
            
        if "edit" not in parsed or not isinstance(parsed["edit"], dict):
            raise ValueError("Response must contain 'edit' object")
        
        # Insert is optional in the original version, but we expect it now    
        if "insert" not in parsed:
            parsed["insert"] = {}
        elif not isinstance(parsed["insert"], dict):
            raise ValueError("'insert' must be an object if present")
            
        if "noedit" not in parsed or not isinstance(parsed["noedit"], dict):
            raise ValueError("Response must contain 'noedit' object")
            
        # Valid category names
        valid_categories = {
            "functions", "classes", "custom_types", "variables",
            "config_code", "testing", "external_imports", "general_imports"
        }
        
        # Validate edit categories
        for category, items in parsed["edit"].items():
            if category not in valid_categories:
                raise ValueError(f"Invalid category in edit: {category}")
            if not isinstance(items, list):
                raise ValueError(f"Category {category} must contain a list")
            
            # Validate each item in the category
            for item in items:
                if not isinstance(item, dict):
                    raise ValueError(f"Items in {category} must be objects")
                if "name" not in item:
                    raise ValueError(f"Items in {category} must have 'name'")
                if "reason" not in item:
                    raise ValueError(f"Items in {category} must have 'reason'")
                if "dependencies" in item and not isinstance(item["dependencies"], list):
                    raise ValueError(f"Dependencies in {category} must be a list")
        
        # Validate insert categories
        for category, items in parsed["insert"].items():
            if category not in valid_categories:
                raise ValueError(f"Invalid category in insert: {category}")
            if not isinstance(items, list):
                raise ValueError(f"Category {category} must contain a list")
            
            # Validate each item in the insert category
            for item in items:
                if not isinstance(item, dict):
                    raise ValueError(f"Items in {category} must be objects")
                if "name" not in item:
                    raise ValueError(f"Items in {category} must have 'name'")
                if "reason" not in item:
                    raise ValueError(f"Items in {category} must have 'reason'")
                if "insert_point" not in item:
                    raise ValueError(f"Items in insert.{category} must have 'insert_point'")
                try:
                    # Ensure insert_point is an integer
                    item["insert_point"] = int(item["insert_point"])
                except (ValueError, TypeError):
                    raise ValueError(f"insert_point must be an integer in insert.{category}")
                if "dependencies" in item and not isinstance(item["dependencies"], list):
                    raise ValueError(f"Dependencies in {category} must be a list")
                    
        # Validate noedit categories
        for category, items in parsed["noedit"].items():
            if category not in valid_categories:
                raise ValueError(f"Invalid category in noedit: {category}")
            if not isinstance(items, list):
                raise ValueError(f"Category {category} must contain a list")
            
            # Validate each item in the category
            for item in items:
                if not isinstance(item, dict):
                    raise ValueError(f"Items in {category} must be objects")
                if "name" not in item:
                    raise ValueError(f"Items in {category} must have 'name'")
                if "reason" not in item:
                    raise ValueError(f"Items in {category} must have 'reason'")
                if "dependencies" in item and not isinstance(item["dependencies"], list):
                    raise ValueError(f"Dependencies in {category} must be a list")
                    
        return parsed
        
    except json.JSONDecodeError:
        # If JSON parsing fails, return empty structure
        print("Warning: Invalid JSON format in edit/noedit response")
        return {
            "edit": {},
            "insert": {},
            "noedit": {}
        }
    except ValueError as e:
        # If validation fails, return empty structure
        print(f"Warning: Invalid response format - {str(e)}")
        return {
            "edit": {},
            "insert": {},
            "noedit": {}
        }

##################
# Identify Code Ranges for Edit
##################

def identify_insert_point(rawc_lines, single_insert):
    """
    Calls the model to determine the optimal insertion point for new code.
    Handles cases where the model already provided an insert_point.
    Uses efficient chunking for large files and robust retry mechanisms.
    Returns an integer line number (0-based) where the insertion should occur.
    """
    from models import count_tokens, call_llm
    
    # If insert_point is already specified and valid, use it
    if "insert_point" in single_insert:
        try:
            insert_point = int(single_insert["insert_point"])
            # Validate the insert point is within the file
            if 0 <= insert_point < len(rawc_lines):
                return insert_point
        except (ValueError, TypeError):
            # If insert_point can't be converted to int, we'll calculate it
            pass
    
    category_name = single_insert.get("name", "")
    reason = single_insert.get("reason", "")
    total_lines = len(rawc_lines)
    
    # Create a specific insertion prompt that's different from the developer edit prompt
    # This only requires identifying one line number, not determining ranges
    developer_prompt = (f"""
        You are a code insertion analyst that is given a file's raw code as a list of lines, and details about
        a code element that needs to be added to that file. 
        
        Your ONLY task is to identify the EXACT line number (1-based) where the new code should be inserted.
        
        The file has exactly {total_lines} lines, numbered from 1 to {total_lines}.
        
        CRITICAL INSTRUCTIONS:
        - You MUST output ONLY a single integer representing the line number (1-based) where the insertion should occur.
        - For example, if the insertion should happen at line 42, your response MUST be exactly: 42
        - NEVER use 0 as a line number - counting starts at 1!
        - Your entire response must be only this number - no explanation, no other text.
        - If you cannot determine an appropriate insertion point in the current chunk of code, output only the letter "N".
        
        Important guidelines for determining the insert point:
        1. For new functions/methods: Insert after the last function/method in the appropriate section
        2. For new imports: Insert with other similar imports or at the top of the file
        3. For new class members: Insert within the class definition after related members
        4. For new parameters/arguments: Insert in the correct position in parameter lists
        5. For new variables: Insert near other related variable declarations
        6. CRITICAL: The line number MUST be within the valid range of 1 to {total_lines}
        7. The insertion point must not break code syntax (e.g., don't insert in the middle of a statement)
        
        Remember: Your output MUST be ONLY the selected line number as a single integer or "N" if you cannot find a suitable
        insertion point in this chunk. Any other format is unacceptable and will cause the process to fail.
        """)
    
    # Function to annotate code with line numbers
    def annotate_code_with_line_numbers(code_lines, start_line=0):
        """Add line numbers to each line in the format [L<num>]"""
        # Use 1-based line numbering for LLM (start_line is 0-based internally)
        return [f"[L{i+start_line+1}] {line}" for i, line in enumerate(code_lines)]
    
    # Function to parse a response and extract a line number
    def parse_line_number(response_text, total_lines):
        """Extract a valid line number from a response, with retries on failure"""
        MAX_RETRIES = 3
        
        for retry in range(MAX_RETRIES):
            try:
                # Clean response and check if it's "N" (not found in this chunk)
                cleaned_response = response_text.strip()
                if cleaned_response.upper() == "N":
                    return None
                
                # If it's just a digit, parse it directly
                if cleaned_response.isdigit():
                    line_number = int(cleaned_response)
                    # Convert from 1-based (LLM) to 0-based (internal)
                    insert_point = line_number - 1
                    if 0 <= insert_point < total_lines:
                        return insert_point
                    else:
                        print(f"Warning: Line number {line_number} is out of range (1-{total_lines})")
                        # If out of range but close, clamp to valid range
                        return max(0, min(insert_point, total_lines-1))
                
                # Try to extract a number, even if formatted with extra text
                import re
                number_match = re.search(r'\b(\d+)\b', cleaned_response)
                if number_match:
                    line_number = int(number_match.group(1))
                    # Convert from 1-based (LLM) to 0-based (internal)
                    insert_point = line_number - 1
                    if 0 <= insert_point < total_lines:
                        return insert_point
                    else:
                        print(f"Warning: Extracted line number {line_number} is out of range (1-{total_lines})")
                        # If out of range but close, clamp to valid range
                        return max(0, min(insert_point, total_lines-1))
                
                # If we get here, we couldn't parse a valid number
                if retry < MAX_RETRIES - 1:
                    # Retry with a stronger prompt that emphasizes the format
                    more_specific_prompt = f"""
                    I need you to provide ONLY a single line number (between 1 and {total_lines}) 
                    where the code should be inserted.
                    
                    Just output a single number like "42" without any explanation or additional text.
                    NEVER use 0 as a line number - counting starts at 1!
                    
                    If you can't determine an insertion point, output only "N".
                    """
                    
                    # We'll retry in the calling function
                    print(f"Warning: Could not parse line number from '{cleaned_response}', retrying...")
                    return "RETRY"
            except (ValueError, TypeError) as e:
                print(f"Warning: Error parsing line number: {str(e)}")
                if retry < MAX_RETRIES - 1:
                    print(f"Retrying ({retry+1}/{MAX_RETRIES})...")
                    return "RETRY"
        
        # If we get here after all retries, return None to signal failure
        return None
    
    # Calculate approximate token count for chunking decision
    code_text = "\n".join(rawc_lines)
    code_tokens = count_tokens(code_text)
    
    # For very large files, use efficient chunking with summaries
    if code_tokens > 45000:
        print(f"Large file detected ({code_tokens} tokens), using efficient chunking")
        
        # Target chunk size in tokens (20K tokens per chunk)
        TARGET_CHUNK_SIZE = 20000
        
        # Prepare chunking metadata
        chunks = []
        chunk_start_lines = []
        current_chunk = []
        current_chunk_tokens = 0
        current_start_line = 0
        
        # Split into chunks while tracking line numbers
        for i, line in enumerate(rawc_lines):
            line_tokens = count_tokens(line)
            
            # If adding this line would exceed the target size, finalize chunk
            if current_chunk and current_chunk_tokens + line_tokens > TARGET_CHUNK_SIZE:
                chunks.append(current_chunk)
                chunk_start_lines.append(current_start_line)
                current_chunk = []
                current_chunk_tokens = 0
                current_start_line = i
            
            # Add line to current chunk
            current_chunk.append(line)
            current_chunk_tokens += line_tokens
        
        # Add the last chunk if it's not empty
        if current_chunk:
            chunks.append(current_chunk)
            chunk_start_lines.append(current_start_line)
        
        # Process chunks in order, with summaries of previous chunks
        summary_context = ""
        
        for i, (chunk, start_line) in enumerate(zip(chunks, chunk_start_lines)):
            # Annotate code with actual line numbers
            annotated_chunk = annotate_code_with_line_numbers(chunk, start_line)
            chunk_content = "\n".join(annotated_chunk)
            
            # Create user context for this chunk
            chunk_user_context = (
                f"Insert item name: {category_name}\n"
                f"Insert reason: {reason}\n\n"
                f"Code (with line numbers, format [L<n>]):\n{chunk_content}\n\n"
            )
            
            # Add summary context from previous chunks if available
            if summary_context:
                chunk_user_context = (
                    f"Summary of previous code:\n{summary_context}\n\n"
                    f"{chunk_user_context}"
                )
            
            # Modify developer prompt to indicate chunking
            chunk_developer_prompt = developer_prompt
            chunk_developer_prompt += f"\n\nThis is chunk {i+1} of {len(chunks)}. This chunk covers lines {start_line} to {start_line + len(chunk) - 1}."
            
            # Make up to 3 attempts to get a valid response from this chunk
            insert_point = None
            for attempt in range(3):
                # Call the model for this chunk
                chunk_response = call_llm(
                    developer_prompt=chunk_developer_prompt,
                    user_prompt=chunk_user_context,
                    reasoning_effort="high"
                )
                
                # Parse the response
                result = parse_line_number(chunk_response, total_lines)
                
                # If we need to retry with a better prompt
                if result == "RETRY":
                    # Update the prompt to be more demanding about the format
                    chunk_developer_prompt += "\n\nIMPORTANT: You MUST output ONLY a single integer or 'N'. Nothing else."
                    continue
                    
                # If we got a valid line number, we're done
                if result is not None:
                    insert_point = result
                    break
                
                # If the response was "N", move to the next chunk
                if chunk_response.strip().upper() == "N":
                    # Before moving to next chunk, generate a summary of this chunk
                    summary_system_prompt = """
                    Provide a technical summary of the code shown. Focus on structure, key functions, classes, 
                    and control flow. Be specific about the interfaces and implementation details.
                    Your summary should be 1-2 sentences long, dense with technical information, and
                    help the next chunk understand what came before it to make appropriate insertion point decisions.
                    """
                    
                    summary_response = call_37_sonnet(
                        system_prompt=summary_system_prompt,
                        user_prompt=f"Code to summarize:\n{chunk_content}"
                    )
                    
                    # Append this summary to the growing context
                    if summary_context:
                        summary_context += "\n"
                    summary_context += f"Lines {start_line}-{start_line + len(chunk) - 1}: {summary_response.strip()}"
                    break
            
            # If we found an insertion point, we're done
            if insert_point is not None:
                return insert_point
        
        # If we went through all chunks and couldn't find an insertion point
        print("Warning: Could not determine valid insert point in any chunk, defaulting to end of file")
        return total_lines - 1  # Insert at the end of the file as a last resort
    
    # For smaller files or when chunking isn't necessary
    elif len(rawc_lines) > 700:
        # Use the original chunking for moderately large files
        chunks = chunk_large_code(rawc_lines)
        
        # Add line number annotations to each chunk
        annotated_chunks = []
        chunk_offset = 0
        for chunk in chunks:
            annotated_chunk = annotate_code_with_line_numbers(chunk, chunk_offset)
            annotated_chunks.append(annotated_chunk)
            chunk_offset += len(chunk)
        
        # Try each chunk and use the first valid insertion point
        for i, chunk in enumerate(annotated_chunks):
            chunk_content = "\n".join(chunk)
            chunk_start_line = sum(len(chunks[j]) for j in range(i))
            chunk_end_line = chunk_start_line + len(chunks[i]) - 1
            
            # Create user context for this chunk
            chunk_user_context = (
                f"Insert item name: {category_name}\n"
                f"Insert reason: {reason}\n\n"
                f"Code (with line numbers, format [L<n>]):\n{chunk_content}\n\n"
                f"NOTE: This is chunk {i+1} of {len(chunks)} of the code. This chunk covers lines {chunk_start_line} to {chunk_end_line}."
            )
            
            # Modify system prompt to indicate chunking
            chunk_developer_prompt = developer_prompt
            chunk_developer_prompt += f"\n\nNOTE: The code being analyzed is large and has been divided into {len(chunks)} chunks. You are currently analyzing chunk {i+1} of {len(chunks)}. The lines are explicitly labeled with their actual line numbers in the format [L<n>] at the start of each line."
            
            # Make up to 3 attempts to get a valid line number from this chunk
            for attempt in range(3):
                # Call the model for this chunk
                chunk_response = call_llm(
                    developer_prompt=chunk_developer_prompt,
                    user_prompt=chunk_user_context,
                    reasoning_effort="high"
                )
                
                # Parse the response
                result = parse_line_number(chunk_response, total_lines)
                
                # If we need to retry with a better prompt
                if result == "RETRY":
                    # Update the prompt to be more demanding about the format
                    chunk_developer_prompt += "\n\nIMPORTANT: You MUST output ONLY a single integer or 'N'. Nothing else."
                    continue
                    
                # If we got a valid line number, we're done
                if result is not None:
                    return result
                    
                # If we didn't get a valid result, but not a RETRY signal, try the next chunk
                break
    else:
        # For small files, use a direct approach without chunking
        annotated_code = annotate_code_with_line_numbers(rawc_lines)
        combined_code = "\n".join(annotated_code)
        
        user_context = (
            f"Insert item name: {category_name}\n"
            f"Insert reason: {reason}\n\n"
            f"Code (with line numbers, format [L<n>]):\n{combined_code}"
        )
        
        # Make up to 3 attempts to get a valid line number
        for attempt in range(3):
            response = call_llm(
                developer_prompt=developer_prompt,
                user_prompt=user_context,
                reasoning_effort="high"
            )
            
            # Parse the response
            result = parse_line_number(response, total_lines)
            
            # If we need to retry with a better prompt
            if result == "RETRY":
                # Update the prompt to be more demanding about the format
                developer_prompt += "\n\nIMPORTANT: You MUST output ONLY a single integer. Nothing else."
                continue
                
            # If we got a valid line number, we're done
            if result is not None:
                return result
    
    # Fallback to a reasonable default if all attempts fail
    # For classes, functions, methods - end of file is usually better
    if "function" in category_name.lower() or "method" in category_name.lower() or "class" in category_name.lower():
        print("Warning: Could not determine valid insert point, defaulting to end of file")
        return total_lines - 1  # End of file
    else:
        # For imports, variables, etc. - beginning of file is often better
        print("Warning: Could not determine valid insert point, defaulting to beginning of file")
        return 0  # Beginning of file

def identify_code_ranges_for_edit(rawc_lines, single_edit):
    logging.info(f"[DBG DEBUG] Identifying code ranges for edit: {single_edit}")
    logging.info(f"[DBG DEBUG] Rawc lines: {rawc_lines}")
    """
    Calls the model to determine code line ranges to change for a single edit item.
    Returns a dict with 'ecode' as a list of strings, 'reason', and 'dependencies'.
    """
    category_name = single_edit.get("name", "")
    reason = single_edit.get("reason", "")
    total_lines = len(rawc_lines)
    
    developer_prompt = (f"""
        You are a code range identifier that is given a file's raw code as a list of lines, and an edit item
        that needs to be made to that code. The edit item contains the name of what needs to be edited (e.g.,
        a function name, class name, variable name, etc.) and the reason for the edit, which explains what
        changes need to be made.
        
        Your goal is to identify the exact line ranges in the code that need to be modified to implement the
        requested edit. You should be precise and include all necessary context - for example, if editing a 
        function, include its full definition including decorators and docstring. If editing a class, include
        the full class definition including any relevant methods that need modification.
        
        IMPORTANT: You must include at least 20 lines of code before the section that needs to be modified as context.
        This context will not be modified, but will help ensure the edit is properly integrated with the surrounding code.
        
        The file has exactly {total_lines} lines, numbered from 1 to {total_lines}.
        
        You should output your response in the following format:
        <start_line>-<end_line>
        <start_line>-<end_line>
        ...
        
        For example:
        15-32
        45-67
        89-92
        
        Each range should be on its own line. Line numbers are 1-based (first line is 1, NOT 0). The ranges should be
        inclusive (both start and end lines should be included in the edit). NEVER use 0 as a line number.
        
        Important guidelines:
        1. ALWAYS include at least 20 lines before the actual edit point as context (if available)
        2. Only include ranges that are actually needed for the edit
        3. Include enough context around the edit points (e.g., full function definitions)
        4. Ranges can be non-contiguous if multiple separated sections need editing
        5. Don't include ranges that would break code structure (e.g., partial function definitions)
        6. If editing an import, include the full import statement
        7. For class edits, include all affected methods but not unaffected ones
        8. For variables, include the full assignment statement and any closely related lines
        9. CRITICAL: All line numbers MUST be within the valid range of 1 to {total_lines}
        10. If you want to edit the entire file, use the range 1-{total_lines}
        
        You must output only the line ranges in the specified format, nothing else. Each range must be valid 
        within the provided code's length, and ranges must not overlap.

        ALWAYS format the range with the format <start_line>-<end_line>. You MUST use the hyphen character (-) 
        between the numbers with no spaces. For example, "1-10" is valid, but "0-1" or "1 - 2" would be invalid. 
        Remember to NEVER use 0 as a line number - counting starts at 1!
                     
        NEVER nest your code in ``` tags (like the format ```<language> <code>```), just only output the code text.
        """)
        
    # Check if code needs to be chunked
    if len(rawc_lines) > 700:
        chunks = chunk_large_code(rawc_lines)
        all_responses = []
        
        # Add line number annotations to each chunk
        annotated_chunks = []
        chunk_offset = 0
        for chunk in chunks:
            # Create a modified chunk with line numbers
            annotated_chunk = []
            for i, line in enumerate(chunk):
                actual_line_num = i + chunk_offset
                annotated_chunk.append(f"[L{actual_line_num}] {line}")
            annotated_chunks.append(annotated_chunk)
            chunk_offset += len(chunk)
        
        for i, chunk in enumerate(annotated_chunks):
            chunk_content = "\n".join(chunk)
            chunk_start_line = sum(len(chunks[j]) for j in range(i))
            chunk_end_line = chunk_start_line + len(chunks[i]) - 1
            
            # Create user context for this chunk
            chunk_user_context = (
                f"Edit item name: {category_name}\n"
                f"Edit reason: {reason}\n\n"
                f"Code (with line numbers, format [L<n>]):\n{chunk_content}\n\n"
                f"NOTE: This is chunk {i+1} of {len(chunks)} of the code. This chunk covers lines {chunk_start_line} to {chunk_end_line}."
            )
            
            # Modify system prompt to indicate chunking
            chunk_developer_prompt = developer_prompt
            if len(chunks) > 1:
                chunk_developer_prompt += f"\n\nNOTE: The code being analyzed is large and has been divided into {len(chunks)} chunks. You are currently analyzing chunk {i+1} of {len(chunks)}. The lines are explicitly labeled with their actual line numbers in the format [L<n>] at the start of each line. This chunk covers lines {chunk_start_line} to {chunk_end_line}. Some context may be missing due to chunking."
            
            # Call the model for this chunk
            chunk_response = call_llm(
                developer_prompt=chunk_developer_prompt,
                user_prompt=chunk_user_context,
                reasoning_effort="high"
            )
            all_responses.append(chunk_response)
        
        # Import re module for regex pattern matching
        import re
        
        # Process responses to compile ranges across chunks
        ecode = []
        
        for response_text in all_responses:
            try:
                for range_str in response_text.strip().splitlines():
                    # Skip empty lines 
                    if not range_str.strip():
                        continue
                    
                    # Try parsing with regex for better handling of various formats
                    range_match = re.match(r'^\s*(\d+)\s*-\s*(\d+)\s*$', range_str)
                    if range_match:
                        try:
                            start = int(range_match.group(1))
                            end = int(range_match.group(2))
                            # Handle reversed ranges
                            if start > end:
                                print(f"Warning: Range {start}-{end} has start > end, swapping values")
                                start, end = end, start
                        except ValueError:
                            print(f"Warning: Could not parse line numbers in range: '{range_str}'")
                            continue
                    else:
                        # Try to extract any two numbers as a fallback
                        numbers = re.findall(r'\b(\d+)\b', range_str)
                        if len(numbers) >= 2:
                            try:
                                start = int(numbers[0])
                                end = int(numbers[1])
                                # Handle reversed ranges
                                if start > end:
                                    print(f"Warning: Range {start}-{end} has start > end, swapping values")
                                    start, end = end, start
                                print(f"Warning: Non-standard range format. Extracted range {start}-{end}")
                            except ValueError:
                                print(f"Warning: Could not parse line numbers in range: '{range_str}'")
                                continue
                        else:
                            print(f"Warning: Malformed range format: '{range_str}'. Expected format: 'start-end'")
                            continue
                    
                    # Handle reversed ranges
                    if start > end:
                        print(f"Warning: Range {start}-{end} has start > end, swapping values")
                        start, end = end, start
                    
                    # Convert from 1-based (LLM output) to 0-based (internal)
                    start_0indexed = start - 1
                    end_0indexed = end - 1
                    
                    # Validate range against total file length
                    if 0 <= start_0indexed <= end_0indexed < total_lines:
                        # Add the lines from the original rawc_lines
                        ecode.extend(rawc_lines[start_0indexed:end_0indexed+1])
                    else:
                        print(f"Warning: Invalid line range {range_str} for file with {total_lines} lines")
                        # Use closest valid range if out of bounds
                        valid_start_0indexed = max(0, min(start_0indexed, total_lines-1))
                        valid_end_0indexed = max(0, min(end_0indexed, total_lines-1))
                        if valid_start_0indexed <= valid_end_0indexed:
                            # Convert back to 1-based for display
                            print(f"Adjusted to valid range {valid_start_0indexed+1}-{valid_end_0indexed+1}")
                            ecode.extend(rawc_lines[valid_start_0indexed:valid_end_0indexed+1])
            except Exception as e:
                print(f"Warning: Error parsing line ranges: {str(e)}")
                
            # If no valid ranges found in this chunk, try again with a clearer prompt
            if not ecode and "range" in response_text.lower():
                try:
                    # Try to clarify what we need
                    retry_prompt = f"""
                    I need ONLY line ranges in the format start-end (e.g., 15-32).
                    Each range must be on its own line.
                    Line numbers must be between 1 and {total_lines}.
                    NEVER use 0 as a line number - counting starts at 1!
                    """
                    # We'll handle retry in the calling function
                    print("Warning: Could not extract valid ranges, but text seems range-related. Consider retrying with clearer instructions.")
                except Exception as e:
                    print(f"Warning: Error setting up retry: {str(e)}")
    else:
        # Add line numbers to each line for clarity (use 1-based numbering for LLM)
        annotated_code = []
        for i, line in enumerate(rawc_lines):
            # Use 1-based line numbers for display to LLM
            annotated_code.append(f"[L{i+1}] {line}")
        
        combined_code = "\n".join(annotated_code)
        user_context = (
            f"Edit item name: {category_name}\n"
            f"Edit reason: {reason}\n\n"
            f"Code (with line numbers, format [L<n>]):\n{combined_code}"
        )
        logging.info(f"[DBG DEBUG] User context: {user_context}")
        response = call_llm(
            developer_prompt=developer_prompt,
            user_prompt=user_context,
            reasoning_effort="high"
        )
        logging.info(f"[DBG DEBUG] Response: {response}")
        # Function to parse ranges with robust error handling and retries
        def parse_range_with_retries(range_response, total_lines, max_retries=3):
            ranges = []
            
            # Loop through each line of the response
            for range_str in range_response.strip().splitlines():
                # Skip empty lines 
                if not range_str.strip():
                    continue
                
                # Try to parse the range
                parsed_range = parse_single_range(range_str, total_lines)
                if parsed_range:
                    ranges.append(parsed_range)
            
            # If we couldn't parse any valid ranges, retry with a clearer prompt
            if not ranges and max_retries > 0:
                print(f"Warning: No valid ranges found in response. Retrying with clearer instructions...")
                retry_prompt = f"""
                I need you to provide the exact line ranges to edit in the format 'start-end'.
                For example, '15-32' means edit lines 15 through 32 inclusive.
                
                Line numbers must be between 0 and {total_lines-1}.
                Each range must be on its own line.
                
                Please provide ONLY the ranges, one per line, with no other text.
                """
                
                # Signal to the caller that we need to retry
                return "RETRY", retry_prompt
            
            return ranges, None
        
        # Helper function to parse a single range
        def parse_single_range(range_str, total_lines):
            import re
            # Try different formats of ranges
            
            # First, try the standard format (start-end)
            range_match = re.match(r'^\s*(\d+)\s*-\s*(\d+)\s*$', range_str)
            if range_match:
                try:
                    start = int(range_match.group(1))
                    end = int(range_match.group(2))
                    
                    # Validate and adjust the range
                    if start > end:
                        start, end = end, start  # Swap if reversed
                        
                    # Ensure range is within file bounds
                    start = max(0, min(start, total_lines-1))
                    end = max(0, min(end, total_lines-1))
                    
                    return (start, end)
                except (ValueError, TypeError):
                    pass
            
            # Try to find any numbers in the string as a fallback
            numbers = re.findall(r'\b(\d+)\b', range_str)
            if len(numbers) >= 2:
                try:
                    start = int(numbers[0])
                    end = int(numbers[1])
                    
                    # Validate and adjust the range
                    if start > end:
                        start, end = end, start  # Swap if reversed
                        
                    # Ensure range is within file bounds
                    start = max(0, min(start, total_lines-1))
                    end = max(0, min(end, total_lines-1))
                    
                    print(f"Warning: Non-standard range format detected. Extracted range {start}-{end}")
                    return (start, end)
                except (ValueError, TypeError):
                    pass
            
            # Could not parse this range
            print(f"Warning: Could not parse range '{range_str}'")
            return None
        
        # Parse the ranges and build ecode, with retries if needed
        ecode = []
        retry_count = 0
        MAX_RETRIES = 3
        
        while retry_count < MAX_RETRIES:
            # Parse the ranges from the response
            ranges, retry_prompt = parse_range_with_retries(response, total_lines, MAX_RETRIES - retry_count)
            
            # If we need to retry
            if ranges == "RETRY":
                retry_count += 1
                print(f"Retry attempt {retry_count}/{MAX_RETRIES}...")
                
                # Update the developer prompt
                retry_developer_prompt = developer_prompt + "\n\n" + retry_prompt
                
                # Call the model again with the updated prompt
                response = call_llm(
                    developer_prompt=retry_developer_prompt,
                    user_prompt=user_context,
                    reasoning_effort="high"
                )
                
                # Continue to the next iteration
                continue
            
            # Process valid ranges
            for start, end in ranges:
                # Add these lines to the ecode
                logging.info(f"[DBG DEBUG] Adding lines {start}:{end+1} to ecode")
                ecode.extend(rawc_lines[max(0, start-1):min(total_lines, end+1)])
            
            # If we have valid ranges, we're done
            if ecode:
                break
            
            # If we had no valid ranges but did not get a RETRY signal, increment retry count
            retry_count += 1
            
            if retry_count < MAX_RETRIES:
                print(f"No valid ranges found. Retry attempt {retry_count}/{MAX_RETRIES}...")
                
                # Update the developer prompt to be even clearer
                developer_prompt += f"\n\nYOU MUST OUTPUT AT LEAST ONE VALID RANGE. Each range must be in the format 'start-end' where both numbers are between 0 and {total_lines-1}."
                
                # Call the model again
                response = call_llm(
                    developer_prompt=developer_prompt,
                    user_prompt=user_context,
                    reasoning_effort="high"
                )
            else:
                print(f"Warning: Failed to get valid ranges after {MAX_RETRIES} attempts")
        
        # If we still have no ecode after all retries, use the entire file as a fallback
        if not ecode:
            print("Warning: Could not determine valid ranges, using entire file as fallback")
            ecode = rawc_lines.copy()
    
    # Special case - if no valid ranges were found or empty response, include entire file
    if not ecode and reason.lower().find("entire file") >= 0:
        print(f"Editing entire file as requested in reason: {reason}")
        ecode = rawc_lines
    
    dependencies = single_edit.get("dependencies", [])
    return {
        "ecode": ecode,
        "reason": reason,
        "dependencies": dependencies
    }

##################
# Apply Edit with Search Queries
##################

def apply_edit_with_search_queries(ecode, reason):
    """
    For each ecode snippet, call the model to request search queries,
    do the actual search (both external and codebase search), and apply final code transformations.
    Returns the updated code block as a list of lines or a single string.
    """
    ecode_str = "\n".join(ecode)
    
    # Detect indentation of the original code block for later normalization
    base_indent = ""
    for line in ecode:
        if line.strip():  # Find first non-empty line
            base_indent = line[:len(line) - len(line.lstrip())]
            break
    
    codebase_queries = request_codebase_search_queries(ecode_str, reason)
    # Initialize variables for external search loop
    external_queries = request_external_search_queries(ecode_str, reason)
    all_external_queries = external_queries
    all_search_results = []
    prev_search_results = None
    max_external_iterations = 3
    iteration = 0

    while iteration < max_external_iterations and external_queries != "NO_MORE_QUERIES":
        # Perform external search with current queries
        if external_queries:
            search_result = retrieve_search_info(external_queries)
            all_search_results.append(search_result)
            # Use accumulated search results as feedback for next iteration
            prev_search_results = "\n\n".join(all_search_results)
            external_queries = request_external_search_queries(ecode_str, reason, prev_search_results)
            if external_queries != "NO_MORE_QUERIES":
                all_external_queries.extend(external_queries)
        else:
            search_result = "No external search queries were generated."
            break
        iteration += 1

    # Combine all search results into final result
    search_result = "\n\n".join(all_search_results) if all_search_results else "No external search queries were generated."

    # To create combined queries:
    combined_queries = list(set(codebase_queries + ([] if all_external_queries == "NO_MORE_QUERIES" else all_external_queries)))
    if not combined_queries:
        combined_queries = ["N"]
    combined_response = "\n".join(combined_queries)
    
    # Combined queries list for backward compatibility  
    queries_list = parse_search_queries(combined_response)
    
    # Skip if model indicated no search is needed with 'N'
    if len(queries_list) == 1 and queries_list[0] == 'N':
        # Skip search for trivial edits
        search_result = "No search needed for this simple edit."
        semantic_search_result = "No semantic search needed for this simple edit."
    else:
        # Use the accumulated search results from the loop
        if not search_result:
            search_result = "No external search queries were generated."
        # Perform semantic search with codebase queries
        if codebase_queries:
            semantic_search_result = perform_semantic_search(codebase_queries)
        else:
            semantic_search_result = "No codebase search queries were generated."
        
        # Combine the search results
        if search_result and semantic_search_result:
            if "No external search queries" not in search_result and "No codebase search queries" not in semantic_search_result:
                combined_result = f"EXTERNAL SEARCH RESULTS:\n{search_result}\n\nCODEBASE SEARCH RESULTS:\n{semantic_search_result}"
            else:
                # Use whichever result has content
                combined_result = search_result if "No external search queries" not in search_result else semantic_search_result
        else:
            combined_result = search_result or semantic_search_result or "No search results found."
    
    # Implement the edit using the search results
    # If we have both kinds of results, use them both; otherwise use whichever is available
    if "No search needed" not in search_result and "No search needed" not in semantic_search_result:
        combined_search_results = f"EXTERNAL SEARCH RESULTS:\n{search_result}\n\nCODEBASE SEARCH RESULTS:\n{semantic_search_result}"
    elif "No search needed" not in semantic_search_result:
        combined_search_results = semantic_search_result
    else:
        combined_search_results = search_result
    
    updated_code = implement_edit(ecode_str, reason, combined_search_results)
    
    # Process the updated code to maintain consistent indentation
    if updated_code.strip():  # Only process if there's content (skip for deletions)
        updated_lines = updated_code.splitlines()
        
        # Detect the indentation of the first non-empty line in the edit
        edit_base_indent = ""
        for line in updated_lines:
            if line.strip():
                edit_base_indent = line[:len(line) - len(line.lstrip())]
                break
                
        # Detect the indentation of the first non-empty line in the original code
        original_base_indent = ""
        for line in ecode:
            if isinstance(line, str) and line.strip():
                original_base_indent = line[:len(line) - len(line.lstrip())]
                break
        
        # Use original indentation if we found it, otherwise keep whatever the model produced
        base_indent = original_base_indent if original_base_indent else base_indent
        
        # Normalize indentation - remove any common indent and then apply the original indent
        if edit_base_indent:
            normalized_lines = []
            for line in updated_lines:
                if line.strip():  # Only process non-empty lines
                    # Remove the edit's base indentation and add the original indentation
                    if line.startswith(edit_base_indent):
                        normalized_lines.append(base_indent + line[len(edit_base_indent):])
                    else:
                        # If line doesn't have the base indent, it might be a specially indented line
                        # Try to keep its relative indentation to the base
                        line_indent = line[:len(line) - len(line.lstrip())]
                        if len(line_indent) >= len(edit_base_indent):
                            # More indented than base - keep additional indentation
                            extra_indent = line_indent[len(edit_base_indent):]
                            normalized_lines.append(base_indent + extra_indent + line.lstrip())
                        else:
                            # Less indented than base - unusual, but add to base indent
                            normalized_lines.append(base_indent + line.lstrip())
                else:
                    # For empty lines, just add them as is
                    normalized_lines.append(line)
            
            updated_lines = normalized_lines
    else:
        # Empty content means the edit is deleting everything
        updated_lines = []
    
    print(f"[DBG DEBUG] ============= IMPLEMENT EDIT RESPONSE =============\n{updated_code}\n============= END IMPLEMENT EDIT RESPONSE =============")
    return updated_lines

def perform_semantic_search(codebase_queries):
    """
    Perform semantic search within the codebase for the given codebase-specific queries.
    
    Args:
        codebase_queries: List of codebase search query strings optimized for searching within the project
    
    Returns:
        A formatted string with semantic search results
    """
    if not codebase_queries:
        return "No codebase search queries were generated."
        
    try:
        # Import the semantic search module
        from utils.index.semantic_search import get_search_instance
        
        # Get the search instance
        searcher = get_search_instance()
        
        # Add context about the purpose of the semantic search
        header = """
CODEBASE SEARCH RESULTS:
The following results were found in the current codebase through semantic search.
These show how similar functionality is implemented in the project, relevant patterns, 
conventions, and available utilities that might be helpful for your implementation.
Pay special attention to the coding style, patterns, and naming conventions in these results.
        """.strip()
        
        # If only one query, do single query search
        if len(codebase_queries) == 1:
            results = searcher.search(codebase_queries[0], top_k=5)
            formatted_results = searcher.format_results(results)
            return f"{header}\n\nSemantic search results for '{codebase_queries[0]}':\n{formatted_results}"
        
        # For multiple queries, use concurrent search with a dictionary
        else:
            queries_dict = {f"query_{i}": query for i, query in enumerate(codebase_queries)}
            all_results = searcher.search(queries_dict, top_k=3)  # Fewer results per query for multiple queries
            
            # Format each result set
            formatted_sections = []
            for query_id, results in all_results.items():
                query_text = queries_dict[query_id]
                formatted_results = searcher.format_results(results)
                formatted_sections.append(f"Semantic search results for '{query_text}':\n{formatted_results}")
            
            # Combine all formatted results with the header
            return f"{header}\n\n" + "\n\n".join(formatted_sections)
    
    except Exception as e:
        print(f"[DBG DEBUG] Semantic search error: {str(e)}")
        return "Unable to perform semantic search on the codebase."

##################
# Request Search Queries for Edit
##################

def generate_queries(developer_prompt, code_lines, reason):

    """
    Helper function to generate queries with a specific prompt.
    Handles code chunking for large files.
    """
    if len(code_lines) > 700:
        chunks = chunk_large_code(code_lines)
        all_responses = []
        
        for i, chunk in enumerate(chunks):
            chunk_content = "\n".join(chunk)
            
            # Create user context for this chunk
            chunk_user_context = (
                f"Code to edit:\n{chunk_content}\n\n"
                f"Edit reason:\n{reason}\n\n"
                f"NOTE: This is chunk {i+1} of {len(chunks)} of the code."
            )
            
            # Modify developer prompt to indicate chunking
            chunk_developer_prompt = developer_prompt
            if len(chunks) > 1:
                chunk_developer_prompt += f"\n\nNOTE: The code being analyzed is large and has been divided into {len(chunks)} chunks. You are currently analyzing chunk {i+1} of {len(chunks)}. Some context may be missing due to chunking."
            
            # Call the model for this chunk
            chunk_response = call_llm(
                developer_prompt=chunk_developer_prompt,
                user_prompt=chunk_user_context,
                reasoning_effort="high"
            )
            all_responses.append(chunk_response)
        
        # Combine unique queries from all responses
        unique_queries = set()
        for response in all_responses:
            queries = response.strip().splitlines()
            for q in queries:
                if q.strip():  # Only add non-empty queries
                    unique_queries.add(q)
        
        return "\n".join(list(unique_queries))
    else:
        # Original code for small files
        user_context = (
            f"Code to edit:\n{code_lines}\n\n"
            f"Edit reason:\n{reason}"
        )
        
        response = call_llm(
            developer_prompt=developer_prompt,
            user_prompt=user_context,
            reasoning_effort="high"
        )
        return response

def request_codebase_search_queries(ecode_str, reason):
    """
    Asks the model for codebase search queries to clarify the edit implementation.
    Returns a list of codebase search queries.
    """

    # Generate codebase search queries
    codebase_developer_prompt = ("""
        You are a codebase search query generator that is given a code snippet that needs to be edited and the reason
        for the edit. The code snippet is the exact section of code that needs modification, and the reason
        explains what changes need to be made to that code.
        
        Your goal is to generate CODEBASE SEARCH QUERIES - These queries will be used for semantic search within 
        the EXISTING codebase to find relevant components, implementations, and patterns that ALREADY EXIST in 
        the project. This is CRITICAL because your edit should use existing functions, classes, variables, and 
        types rather than inventing new ones that might not be compatible with the rest of the codebase. 
        
        Your codebase queries should focus on:
        - Finding existing functions, classes, or types needed for your implementation
        - Identifying utility functions that already handle similar tasks
        - Discovering how related functionality is implemented elsewhere
        - Finding usage examples of project-specific APIs
        - Locating configuration patterns or constants needed for your edit
        - Finding exactly how similar code is structured in the project
        - Identifying project-specific naming conventions and coding styles
        - Searching for specific patterns using regex (e.g., "function.*pattern" or "class.*interface")
        
        Important guidelines for generating codebase search queries:
        1. Use regex-style patterns when appropriate (e.g., "load_.*data" or "class.*Handler")
        2. Look for project-specific implementations of or content needed for functionality you need
        3. Search for reusable helper functions that might already exist
        4. Focus on finding existing patterns rather than creating new approaches
        5. Try to find how similar code is implemented elsewhere in the project
        6. For complex code structures, use specific patterns to match indentation or nested blocks
        7. Consider using wildcards to match variable parts (e.g., "process_*_data")
        8. In general, when searching for code, we recommend searching specific patterns using Regex as opposed to search whole concepts or words,
           though you may do so if necessary.
        Output format:
        <query1>
        <query2>
        <query3>
        ...
        
        You must output only the search queries, one per line. Do not include any explanatory text,
        labels, or numbering. Generate as many queries as needed to cover all aspects of the edit for codebase
        search, but typically 3-5 queries. Each query should be concise but specific enough to return relevant results.
        
        If the edit is trivial and requires no additional information (e.g., renaming a variable),
        output only the single character "N".
        """)

    # Check if code needs to be chunked
    code_lines = ecode_str.splitlines()
    
    # Generate codebase queries
    codebase_queries_response = generate_queries(codebase_developer_prompt, code_lines, reason)
    print(f"[DBG DEBUG] ============= CODEBASE SEARCH QUERIES RESPONSE =============\n{codebase_queries_response}\n============= END CODEBASE SEARCH QUERIES RESPONSE =============")

    
    # Parse the response into query list
    codebase_queries = parse_search_queries(codebase_queries_response)
    
    # Check if query type indicates no search is needed
    if len(codebase_queries) == 1 and codebase_queries[0] == 'N':
        codebase_queries = []
        
    return codebase_queries

def request_external_search_queries(ecode_str, reason, prev_query_response=None):
    """
    Asks the model for external search queries to clarify the edit implementation.
    Takes into account previous queries and responses to generate better follow-up queries.
    

    Args:
        ecode_str: The code snippet to be edited
        reason: The reason for the edit
        prev_query_response: Containing previous queries and their responses
        
    Returns:
        A list of external search queries, or "NO_MORE_QUERIES" if no more queries needed
    """
    # Generate external search queries
    external_developer_prompt = ("""
        You are an external search query generator that is given a code snippet that needs to be edited and the reason
        for the edit. The code snippet is the exact section of code that needs modification, and the reason
        explains what changes need to be made to that code.
        
        Your goal is to generate EXTERNAL SEARCH QUERIES - These queries will be used to search for general information, 
        best practices, and examples from external sources like documentation, Stack Overflow, GitHub, or technical blogs.
        
        These queries should focus on:
        - Implementation details and best practices
        - Technical documentation for libraries and frameworks
        - Code examples for specific functionality
        - Performance considerations
        - Security implications
        - Common patterns for solving this type of problem
        - API references and usage examples
        - Error handling strategies
        
        Important guidelines for generating external search queries:
        1. Be specific about the language, framework, or library being used
        2. Target modern/current best practices and approaches
        3. Include version-specific queries if the code uses specific versions
        4. Focus on technical details that would help implementation
        5. Include performance and security considerations
        6. Consider maintenance implications
        7. Look for established design patterns relevant to the problem
        8. Search for common pitfalls or "gotchas" related to the implementation
        
        VERY IMPORTANT:
        If you determine that no additional queries are needed for ANY reason, such as:
        - The previous queries/responses already provide sufficient information
        - The edit is trivial or straightforward
        - The required information is already available
        - Further queries would be redundant
        Then output ONLY "NO_MORE_QUERIES" and nothing else.
        """)

    # Add context about previous queries if available
    if prev_query_response:
        external_developer_prompt += f"""
        
        Previous queries and their responses have been made:
        {prev_query_response}
        
        Please carefully evaluate if these previous responses provide sufficient information.
        If they do, return "NO_MORE_QUERIES". Otherwise, generate follow-up queries that build on 
        this information and fill any remaining gaps.
        """

    external_developer_prompt += """
        Output format:
        If more queries are needed:
        <query1>
        <query2>
        <query3>
        ...
        
        If no more queries are needed:
        NO_MORE_QUERIES
        
        You must output either "NO_MORE_QUERIES" or only the search queries, one per line.
        Do not include any explanatory text, labels, or numbering.
        If generating queries, each should be concise but specific enough to return relevant results.
        """

    # Check if code needs to be chunked
    code_lines = ecode_str.splitlines()
    
    # Generate external queries
    external_queries_response = generate_queries(external_developer_prompt, code_lines, reason)
    print(f"[DBG DEBUG] ============= EXTERNAL SEARCH QUERIES RESPONSE =============\n{external_queries_response}\n============= END EXTERNAL SEARCH QUERIES RESPONSE =============")
    
    # Parse the response into query list
    external_queries = parse_search_queries(external_queries_response)
    
    # Check if response indicates no more queries needed
    if len(external_queries) == 1 and external_queries[0].upper() == 'NO_MORE_QUERIES':
        return "NO_MORE_QUERIES"
        
    return external_queries


##################
# Parse Search Queries
##################

def parse_search_queries(queries_resp):
    """
    Splits the model output into a list of search queries.
    """
    return queries_resp.strip().splitlines()

##################
# Retrieve Search Info
##################

def retrieve_search_info(external_queries):
    """
    Calls search_answer for each query to gather relevant data from external sources.
    
    Args:
        external_queries: List of external search query strings optimized for searching external information
    
    Returns:
        A formatted string with external search results
    """
    if not external_queries:
        return "No external search queries were generated."
        
    # Add context about the purpose of the external search
    header = """
EXTERNAL SEARCH RESULTS:
The following results were found from external sources to help with implementation.
These provide best practices, documentation references, examples, and general information 
that may be useful for your implementation.
    """.strip()
    
    # If there's only one query, pass it directly
    if len(external_queries) == 1:
        result = search_answer(
            external_queries[0]
        )
        return f"{header}\n\nExternal search results for '{external_queries[0]}':\n{result}"
    else:
        # For multiple queries, process each one and format the results
        formatted_results = []
        for query in external_queries:
            result = search_answer(
                query
            )
            formatted_results.append(f"External search results for '{query}':\n{result}")
        
        # Combine all formatted results with the header
        return f"{header}\n\n" + "\n\n".join(formatted_results)

##################
#Implement Edit
##################

def implement_edit(ecode_str, reason, search_result):
    """
    Calls the model to output the exact edited code (no enumerated list).
    Returns the updated code as a string.
    """
    system_prompt = ("""
        You are a code editor that is given a code snippet that needs to be edited, the reason for the edit,
        and search results containing relevant implementation details. The code snippet is the exact section
        of code that needs modification, the reason explains what changes need to be made, and the search
        results provide technical information, best practices, and examples to help implement the changes
        correctly.
        
        IMPORTANT: The first 20 lines of the provided code snippet are context that should NOT be modified. These
        lines are included to help you understand the surrounding code, but your edits should only target the code
        after these first 20 lines. When you output your final edited code, include these context lines unchanged, 
        followed by your modified code.
        
        The search results include two types of information:
        1. CODEBASE SEARCH RESULTS: Results from semantic search within the EXISTING codebase, showing relevant code
           patterns, implementations, and contextual information specific to this project. These results show how
           similar functionality is implemented elsewhere in the codebase, which functions/classes/patterns are
           ALREADY AVAILABLE to use, and project-specific conventions. Pay careful attention to these results to ensure your
           edits are consistent with the rest of the codebase.
           
        2. EXTERNAL SEARCH RESULTS: General information, documentation, best practices, and examples from external
           sources that provide technical guidance for implementation.
        
        Your goal is to implement the requested changes in the code snippet, ensuring the modifications are:
        1. Consistent with the original code style and conventions
        2. Follow patterns and conventions from the codebase search results
        3. Integrate properly with related code shown in the codebase search results
        4. Apply best practices from the external search results
        5. Maintain or improve code readability
        6. Consider performance and maintainability
        7. Preserve any critical functionality not mentioned in the edit reason
        8. Handle edge cases and error conditions appropriately
        
        CRITICAL: Only use existing functions, classes, variables, and types from the codebase that you can see in the
        search results or in the code snippet. DO NOT make up or invent:
        - Function names that don't exist in the codebase
        - Classes that aren't defined in the codebase
        - Variables that aren't in scope
        - Types that aren't imported or defined
        - Modules or libraries that aren't already imported
        
        If you need to create new functions, classes, variables or types, make sure they are:
        1. Properly defined within your edited code
        2. Follow similar naming conventions to what's shown in the codebase search results
        3. Have appropriate docstrings or comments explaining their purpose
        
        The search results may include multiple pieces of information. You should synthesize this information
        to implement the best solution for the specific context. Consider:
        - Codebase-specific patterns and approaches shown in the semantic search results
        - Language-specific idioms and patterns
        - Modern best practices and approaches
        - Security implications
        - Performance characteristics
        - Integration with existing code
        
        Important implementation guidelines:
        1. NEVER modify the first 20 lines of context - include them unchanged in your output
        2. Keep the same indentation style as the original code - pay careful attention to indentation!
        3. Preserve important comments if present
        4. Add or update docstrings if the function signature changes
        5. Use consistent naming conventions with the rest of the code
        6. Follow patterns shown in the codebase search results
        7. Don't introduce unnecessary complexity
        8. Ensure the edit reason is fully addressed
        9. Handle indentation meticulously - the edited code will be inserted directly into the file
        
        You must output only the final edited code, exactly as it should appear in the file. Do not include
        any explanatory text, comments about the changes, or multiple options. The output should be the
        complete, ready-to-use code that can replace the original snippet seamlessly and without
        introducing any errors.
                        
        If your needed edit is to delete the code snippet, output only the 20 lines of context followed by an empty line.
                     
        NEVER nest your code in ``` tags (like the format ```<language> <code>```), just only output the code text.
        DO NOT deviate from these instructions or you could break the code, and do NOT overedesign the code, just
        do what's needed for what's asked.
        """)
    
    # Check if code needs to be chunked
    code_lines = ecode_str.splitlines()
    if len(code_lines) > 700:
        chunks = chunk_large_code(code_lines)
        all_edited_chunks = []
        
        for i, chunk in enumerate(chunks):
            chunk_content = "\n".join(chunk)
            
            # Create user context for this chunk - FIX HERE
            # First join the code lines into a string
            chunk_str = "\n".join(chunk)
            
            # Then use the joined string in the f-string
            chunk_user_context = (
                f"Code to edit:\n{chunk_str}\n\n"
                f"Edit reason:\n{reason}\n\n"
                f"Search results:\n{search_result}\n\n"
                f"NOTE: This is chunk {i+1} of {len(chunks)} of the code."
            )
            
            # Modify system prompt to indicate chunking
            chunk_system_prompt = system_prompt
            if len(chunks) > 1:
                chunk_system_prompt += f"\n\nNOTE: The code being edited is large and has been divided into {len(chunks)} chunks. You are currently editing chunk {i+1} of {len(chunks)}. Some context may be missing due to chunking."
            
            # Call the model for this chunk
            chunk_response = call_37_sonnet(
                system_prompt=chunk_system_prompt,
                user_prompt=chunk_user_context,
            )
            all_edited_chunks.append(chunk_response)
        
        # Combine edited chunks into a single response
        response = "\n".join(all_edited_chunks)
    else:
        # Original code for small files - FIX HERE
        # First join the code lines into a string if ecode_str is a list
        if isinstance(ecode_str, list):
            code_str = "\n".join(ecode_str)
        else:
            code_str = ecode_str
            
        # Then use the joined string in the f-string
        user_context = (
            f"Code to edit:\n{code_str}\n\n"
            f"Edit reason:\n{reason}\n\n"
            f"Search results:\n{search_result}"
        )
        
        response = call_37_sonnet(
            system_prompt=system_prompt,
            user_prompt=user_context,
        )
    
    print(f"[DBG DEBUG] ============= IMPLEMENT EDIT RESPONSE =============\n{response}\n============= END IMPLEMENT EDIT RESPONSE =============")
    return response