#!/usr/bin/env python3
"""
cbtester - A tool for testing codebases using AI models

This tool takes a codebase structure dict and generates appropriate terminal commands
to test the codebase. It leverages AI models to understand the codebase structure and
create context-appropriate test commands.
"""

import os
import re
import json
from typing import List, Dict, Any, Tuple, Set

# Import required modules from the project
from utils.terminal_runner import get_terminal_manager
from utils.index.semantic_search import get_search_instance
from models import call_llm
from utils.cbdbg.structuring import generate_codebase_structure_brief


class CBTester:
    """Main class for the codebase tester tool"""
    
    def __init__(self, codebase_structure: Dict[str, Any]):
        """
        Initialize the codebase tester
        
        Args:
            codebase_structure: Dictionary containing the codebase structure
        """
        self.codebase_structure = codebase_structure
        self.readme_content = self._extract_readme_content()
        self.codebase_path = os.getcwd()  # Current directory where the terminal is initialized
        self.terminal_manager = get_terminal_manager()
        
        # Initialize search instance if needed for semantic search
        self.searcher = get_search_instance()
        
        # Create an index for the codebase structure
        self._index_codebase_structure()
        
        # Commands that should be blocked for safety
        self.blocked_commands = [
            r'\brm\s+-rf\s+/',  # Remove entire filesystem
            r'\brm\s+-rf\s+~',  # Remove home directory
            r'\bcd\s+/',        # Change to root directory
            r'\bcd\s+~',        # Change to home directory
            r'\bformat',        # Format commands
            r'\bmkfs',          # Make filesystem
            r'\bdd\s+if=',      # Low-level disk operations
            r'\breboot\b',      # Reboot system
            r'\bshutdown\b',    # Shutdown system
            r'\binit\s+0\b',    # Shutdown system
            r'\breset\b',       # Reset system
            r'^cd\s+[^.]',      # General cd command not starting with . or ..
        ]
    
    def _extract_readme_content(self) -> str:
        """Extract README content from codebase structure"""
        # Look for README.md in the root files
        for file_entry in self.codebase_structure.get('files', []):
            if file_entry.get('name', '').lower() == 'readme.md':
                return file_entry.get('raw_content', '')
        
        # If not found, try alternative names
        for file_entry in self.codebase_structure.get('files', []):
            if file_entry.get('name', '').lower() in ['readme', 'readme.txt']:
                return file_entry.get('raw_content', '')
        
        return ""  # No README found
    
    def _index_codebase_structure(self):
        """Index the contents of the codebase structure for semantic search"""
        # Create a temporary directory for indexing
        import tempfile
        import shutil
        
        # Create a temporary directory that will be automatically cleaned up
        with tempfile.TemporaryDirectory() as temp_dir:
            print(f"Created temporary directory for indexing: {temp_dir}")
            
            # Process the root level
            if 'files' in self.codebase_structure:
                for file_entry in self.codebase_structure.get('files', []):
                    if 'raw_content' in file_entry:
                        file_name = file_entry.get('name', 'unknown')
                        file_path = os.path.join(temp_dir, file_name)
                        
                        # Ensure parent directory exists
                        os.makedirs(os.path.dirname(file_path), exist_ok=True)
                        
                        # Write content to file
                        with open(file_path, 'w', encoding='utf-8') as f:
                            f.write(file_entry.get('raw_content', ''))
            
            # Process subdirectories
            def process_directory(directory, current_path):
                if 'name' in directory:
                    dir_path = os.path.join(current_path, directory.get('name', 'unknown'))
                    os.makedirs(dir_path, exist_ok=True)
                    
                    # Process files in this directory
                    for file_entry in directory.get('files', []):
                        if 'raw_content' in file_entry:
                            file_name = file_entry.get('name', 'unknown')
                            file_path = os.path.join(dir_path, file_name)
                            
                            # Write content to file
                            with open(file_path, 'w', encoding='utf-8') as f:
                                f.write(file_entry.get('raw_content', ''))
                    
                    # Recursively process subdirectories
                    for subdir in directory.get('directories', []):
                        process_directory(subdir, dir_path)
            
            # Process all directories recursively
            for subdir in self.codebase_structure.get('directories', []):
                process_directory(subdir, temp_dir)
            
            # Now index the entire temporary directory
            print(f"Indexing files from temporary directory")
            self.searcher.index_codebase(base_dir=temp_dir, verbose=True)
            
            # The temporary directory will be automatically cleaned up when exiting the 'with' block
    
    def _generate_search_queries(self, test_prompt: str) -> List[Dict[str, str]]:
        """
        Generate search queries to find relevant code snippets for testing,
        including both regex patterns and natural language queries.
        
        Args:
            test_prompt: The test prompt describing what to test
            
        Returns:
            List of dict with query type and text
        """
        # Developer prompt for generating search queries
        developer_prompt = """
        You are an expert software engineer tasked with finding relevant files and code sections
        needed to understand how to test a codebase.

        Given a test prompt, your task is to generate TWO TYPES OF SEARCH QUERIES:
        
        1. REGEX PATTERNS: Create precise regex patterns to match specific code constructs
           - These should be valid regular expressions that can be used for exact matching
           - Focus on test files, function definitions, class names, import statements, etc.
           - Include patterns for test frameworks (pytest, unittest, etc.), test runners, etc.
        
        2. SEMANTIC QUERIES: Create natural language queries for semantic search
           - These should describe concepts and functionality in plain language
           - Focus on finding test configuration, build scripts, testing utilities, etc.
           - Use descriptive phrases about testing concepts rather than exact code patterns
        
        Output a JSON object with two arrays, one for each type of query:
        
        {
            "regex": [
                "regex pattern 1", 
                "regex pattern 2",
                "..."
            ],
            "semantic": [
                "semantic query 1",
                "semantic query 2",
                "..."
            ]
        }
        
        EXAMPLES:
        
        Regex patterns:
        - "import\\s+pytest"            // Match pytest imports
        - "def\\s+test_\\w+"            // Match test function definitions
        - "@pytest\\.fixture"           // Match pytest fixtures
        - "requirements\\.txt"          // Match requirements files
        
        Semantic queries:
        - "Run tests"
        - "Python testing configuration"
        - "Testing dependencies"
        - "Virtual environment setup for tests"
        
        Aim for 3-5 queries of each type that will provide comprehensive test context.

        Output only the JSON object, no other text or comments.
        """
        
        # Call the model to generate search queries
        query_response = call_llm(
            developer_prompt=developer_prompt,
            user_prompt=f"Test prompt: {test_prompt}",
            reasoning_effort="high"
        )
        
        # Parse the response to extract queries
        try:
            queries = json.loads(query_response.strip())
            print(f"Generated {len(queries.get('regex', []))} regex patterns and {len(queries.get('semantic', []))} semantic queries")
            return queries
        except json.JSONDecodeError:
            print("Error parsing search queries, using default queries")
            # If parsing fails, use simple default queries
            return {
                "regex": [
                    r"def\s+test_\w+",
                    r"import\s+(pytest|unittest)",
                    r"requirements\.txt",
                    r"setup\.py"
                ],
                "semantic": [
                    f"test {test_prompt}",
                    "pytest configuration",
                    "how to run tests",
                    "install dependencies for testing"
                ]
            }
    
    def _perform_combined_search(self, search_queries: Dict[str, List[str]]) -> List[Dict]:
        """
        Performs both regex and semantic search on the codebase.
        
        Args:
            search_queries: Dict with 'regex' and 'semantic' query lists
            
        Returns:
            Combined list of search results
        """
        all_results = []
        
        # 1. Process regex patterns - use direct regex matching
        regex_patterns = search_queries.get('regex', [])
        if regex_patterns:
            print("\nPERFORMING REGEX SEARCH:")
            for i, pattern in enumerate(regex_patterns):
                print(f"  {i+1}. Pattern: {pattern}")
                # Use regex to find matches in indexed files
                try:
                    compiled_pattern = re.compile(pattern)
                    matches = []
                    
                    # Search through the code chunks in the searcher
                    for chunk in self.searcher.code_chunks:
                        if re.search(compiled_pattern, chunk.content):
                            matches.append({
                                'file_path': chunk.file_path,
                                'start_line': chunk.start_line,
                                'end_line': chunk.end_line,
                                'content': chunk.content,
                                'score': 1.0,  # Exact match gets maximum score
                                'match_type': 'regex'
                            })
                    
                    print(f"    Found {len(matches)} matches")
                    all_results.extend(matches)
                except re.error as e:
                    print(f"    Error in regex pattern: {str(e)}")
        
        # 2. Process semantic queries
        semantic_queries = search_queries.get('semantic', [])
        if semantic_queries:
            print("\nPERFORMING SEMANTIC SEARCH:")
            
            # Create query dictionary
            query_dict = {f"query_{i}": query for i, query in enumerate(semantic_queries)}
            
            # Print semantic queries
            for i, query in enumerate(semantic_queries):
                print(f"  {i+1}. Query: {query}")
            
            # Perform search with all queries at once (concurrent)
            results_dict = self.searcher.search(query_dict, top_k=5, min_score=0.6)
            
            # Process results
            for query_key, results in results_dict.items():
                query_idx = int(query_key.split('_')[1])
                query = semantic_queries[query_idx]
                print(f"  Results for: {query}")
                
                for result in results:
                    # Add match type to result
                    result['match_type'] = 'semantic'
                    print(f"    {result['file_path']} (Lines {result['start_line']+1}-{result['end_line']+1}) - Score: {result['score']:.3f}")
                    all_results.append(result)
        
        # 3. Deduplicate results
        deduplicated_results = []
        seen_locations = set()
        
        for result in all_results:
            # Create a unique identifier for this code snippet
            location_key = f"{result['file_path']}:{result['start_line']}-{result['end_line']}"
            
            # Only add if not already seen, or if this is a regex match (which we prioritize)
            if location_key not in seen_locations or result['match_type'] == 'regex':
                # If we've seen this location before, but this is a regex match, replace the previous entry
                if location_key in seen_locations:
                    # Remove the previous semantic match
                    deduplicated_results = [r for r in deduplicated_results 
                                          if f"{r['file_path']}:{r['start_line']}-{r['end_line']}" != location_key]
                
                seen_locations.add(location_key)
                deduplicated_results.append(result)
        
        # Sort results - regex matches first, then by score
        deduplicated_results.sort(key=lambda x: (-1 if x['match_type'] == 'regex' else 0, -x['score']))
        
        # Print deduplicated and sorted results
        print(f"\nDEDUPLICATED RESULTS: {len(deduplicated_results)} unique results")
        for i, result in enumerate(deduplicated_results[:5]):  # Only print top 5
            match_type = result['match_type'].upper()
            print(f"  {i+1}. [{match_type}] {result['file_path']} (Lines {result['start_line']+1}-{result['end_line']+1}) - Score: {result['score']:.3f}")
        if len(deduplicated_results) > 5:
            print(f"  ... and {len(deduplicated_results) - 5} more")
        
        return deduplicated_results
    
    def _is_command_safe(self, command: str) -> bool:
        """
        Check if a command is safe to execute
        
        Args:
            command: The command to check
            
        Returns:
            True if the command is safe, False otherwise
        """
        # Check against the list of blocked command patterns
        for pattern in self.blocked_commands:
            if re.search(pattern, command):
                return False
        return True
    
    def _sanitize_commands(self, commands: List[str]) -> List[str]:
        """
        Sanitize commands to ensure they are safe to run
        
        Args:
            commands: List of commands to sanitize
            
        Returns:
            List of sanitized commands
        """
        sanitized_commands = []
        for command in commands:
            # Skip empty commands
            if not command.strip():
                continue
                
            # Check if the command is safe
            if not self._is_command_safe(command):
                print(f"WARNING: Unsafe command blocked: {command}")
                continue
            
            sanitized_commands.append(command)
        
        return sanitized_commands
    
    def _parse_terminal_commands(self, model_output: str) -> Dict[str, List[str]]:
        """
        Parse model output to extract terminal commands with terminal IDs
        
        Args:
            model_output: The output from the model containing commands
            
        Returns:
            Dictionary mapping terminal IDs to lists of commands
        """
        terminal_commands = {}
        current_terminal = "default"
        
        # Split the output into lines
        lines = model_output.strip().split('\n')
        
        for line in lines:
            line = line.strip()
            
            # Skip empty lines and non-command lines (likely explanations)
            if not line or line.startswith('#') or line.startswith('//'):
                continue
            
            # Check for terminal marker (e.g., NT1: command)
            terminal_match = re.match(r'^NT(\d+):\s*(.+)$', line)
            if terminal_match:
                terminal_id = f"terminal_{terminal_match.group(1)}"
                command = terminal_match.group(2).strip()
                
                # Initialize terminal if it doesn't exist
                if terminal_id not in terminal_commands:
                    terminal_commands[terminal_id] = []
                
                # Add command to the terminal
                terminal_commands[terminal_id].append(command)
            elif line.startswith('NT'):
                # Handle case where NT is followed immediately by a number without a colon
                parts = re.match(r'^NT(\d+)\s+(.+)$', line)
                if parts:
                    terminal_id = f"terminal_{parts.group(1)}"
                    command = parts.group(2).strip()
                    
                    if terminal_id not in terminal_commands:
                        terminal_commands[terminal_id] = []
                    
                    terminal_commands[terminal_id].append(command)
            else:
                # Regular command for the current terminal
                if current_terminal not in terminal_commands:
                    terminal_commands[current_terminal] = []
                
                terminal_commands[current_terminal].append(line)
        
        return terminal_commands
    
    def generate_test_commands(self, test_prompt: str) -> Dict[str, List[str]]:
        """
        Generate test commands based on the codebase structure and README
        
        Args:
            test_prompt: Prompt describing what to test
            
        Returns:
            Dictionary mapping terminal IDs to lists of commands
        """
        # Generate search queries for finding relevant test files and configurations
        search_queries = self._generate_search_queries(test_prompt)
        
        # Perform combined search to find relevant files
        search_results = self._perform_combined_search(search_queries)
        
        # Prepare codebase structure information
        structure_brief = generate_codebase_structure_brief(self.codebase_structure)
        
        # Prepare search context from the search results
        search_context = ""
        for i, result in enumerate(search_results[:10]):  # Limit to top 10 results
            file_path = result['file_path']
            content = result['content']
            score = result['score']
            match_type = result['match_type'].upper()
            
            # Format the context
            search_context += f"\n--- Search Result {i+1} ({match_type}, Score: {score:.3f}) ---\n"
            search_context += f"File: {file_path} (Lines {result['start_line']+1}-{result['end_line']+1})\n"
            search_context += f"```\n{content}\n```\n\n"
        
        # Create developer prompt for the model
        developer_prompt = """
        You are an expert software developer tasked with creating terminal commands to test a codebase.
        Your job is to analyze the codebase structure, README, and search results provided to generate
        appropriate terminal commands that will test the functionality as requested.

        Guidelines:
        1. For Python codebases:
           - Always start by creating and activating a Python virtual environment
           - Install dependencies from requirements.txt (or similar) if present
           - Run appropriate test commands (pytest, unittest, etc.)
        
        2. For other languages, follow best practices for that ecosystem:
           - JavaScript/Node.js: npm/yarn commands
           - Java: Maven/Gradle commands
           - Go: go test commands
           - Etc.
        
        3. Multiple terminal support:
           - For commands that need to run in a separate terminal, prefix with "NT1:" for the first additional terminal
           - For commands that need to run in further terminals, use "NT2:", "NT3:", etc.
           - Commands for the same terminal should be listed sequentially
           - IMPORTANT: Commands in different terminals should be independent unless explicitly required
           - Do NOT make commands in one terminal dependent on commands in another terminal unless necessary
           - The only exception is if you're starting a server in one terminal and need to test it in another
        
        4. Command formatting:
           - Provide commands as a non-enumerated list, one per line
           - Do not include explanations or comments in the command list
           - For multi-step installations or tests, break down into individual commands

        5. Remember:
           - The terminal is already cd'd into the codebase directory
           - You can freely navigate within the codebase using relative paths
           - The virtual environment should be created in the codebase root
           - Commands running in a terminal maintain state (environment variables, current directory, etc.)
           - Each terminal operates independently with its own environment and state
           - Do not assume that a command in one terminal affects the state of another terminal

        6. IMPORTANT: Present the commands as a simple plain list, not numbered or bulleted.
           Just write each command on its own line.

        Output only the commands, no other text or comments.
        """
        
        # Create user prompt for the model
        user_prompt = f"""
        # Test Prompt
        {test_prompt}

        # Codebase Structure
        {structure_brief}

        # README Content
        {self.readme_content}

        # Relevant Search Results
        {search_context}

        Based on the above information, please generate the appropriate terminal commands
        to test this codebase as requested. Be sure to follow the guidelines in my instructions.
        """
        
        # Call the model to generate commands
        model_output = call_llm(
            developer_prompt=developer_prompt,
            user_prompt=user_prompt,
            reasoning_effort="high"
        )
        
        # Parse the model output into terminal commands
        terminal_commands = self._parse_terminal_commands(model_output)
        
        # Sanitize commands for safety
        for terminal_id in terminal_commands:
            terminal_commands[terminal_id] = self._sanitize_commands(terminal_commands[terminal_id])
        
        return terminal_commands
    
    def execute_test_commands(self, terminal_commands: Dict[str, List[str]]) -> Dict[str, Any]:
        """
        Execute the generated test commands
        
        Args:
            terminal_commands: Dictionary mapping terminal IDs to lists of commands
            
        Returns:
            Dictionary containing execution results
        """
        all_results = {}
        active_terminals = set()
        
        # Process each terminal's commands
        for terminal_id, commands in terminal_commands.items():
            # Skip terminals with no commands
            if not commands:
                continue
            
            print(f"\n--- Executing commands in {terminal_id} ---")
            
            # Execute the commands sequentially
            terminal_results = self.terminal_manager.execute_commands_sequential(
                commands=commands,
                terminal_id=terminal_id,
                working_dir=self.codebase_path
            )
            
            # Store results
            all_results[terminal_id] = terminal_results
            active_terminals.add(terminal_id)
            
            # Print results
            for i, result in enumerate(terminal_results):
                print(f"\nCommand: {result.command}")
                print(f"Status: {'SUCCESS' if result.return_code == 0 else 'FAILED'}")
                print(f"Output:")
                print("-----")
                print(result.output)
                print("-----")
        
        return all_results, active_terminals
    
    def _get_last_output_tokens(self, results: Dict[str, List[Any]], limit: int = 1000) -> Dict[str, str]:
        """
        Get the last N tokens of output for each terminal
        
        Args:
            results: Dictionary of terminal results
            limit: Maximum number of tokens to retrieve
            
        Returns:
            Dictionary mapping terminal IDs to their recent output
        """
        last_outputs = {}
        
        for terminal_id, terminal_results in results.items():
            # Get the last result for this terminal
            if terminal_results:
                last_result = terminal_results[-1]
                # Get the last N tokens of output
                output = last_result.output
                tokens = output.split()
                if len(tokens) > limit:
                    last_outputs[terminal_id] = ' '.join(tokens[-limit:])
                else:
                    last_outputs[terminal_id] = output
            else:
                last_outputs[terminal_id] = ""
        
        return last_outputs
    
    def _check_command_success(self, results: Dict[str, List[Any]]) -> Tuple[bool, Dict[str, str]]:
        """
        Check if all commands succeeded
        
        Args:
            results: Dictionary of terminal results
            
        Returns:
            Tuple of (all_succeeded, error_info)
            - all_succeeded: True if all commands succeeded, False otherwise
            - error_info: Dict mapping terminal_id to error info if any failed
        """
        all_succeeded = True
        error_info = {}
        
        for terminal_id, terminal_results in results.items():
            # Check if any command failed
            for result in terminal_results:
                if result.return_code != 0:
                    all_succeeded = False
                    error_info[terminal_id] = {
                        "command": result.command,
                        "output": result.output,
                        "return_code": result.return_code
                    }
                    break
        
        return all_succeeded, error_info
    
    def fix_command_issues(self, test_prompt: str, results: Dict[str, List[Any]], active_terminals: Set[str]) -> Dict[str, List[str]]:
        """
        Attempt to fix issues with failed commands
        
        Args:
            test_prompt: Original test prompt
            results: Dictionary of terminal results
            active_terminals: Set of active terminal IDs
            
        Returns:
            Dictionary with new commands to fix issues, or None if issues can't be fixed
        """
        # Get last output for each terminal
        last_outputs = self._get_last_output_tokens(results)
        
        # Prepare README and codebase structure brief
        structure_brief = generate_codebase_structure_brief(self.codebase_structure)
        
        # Create developer prompt for the model
        developer_prompt = """
        You are an expert software developer and DevOps engineer with deep expertise in debugging terminal command failures
        across multiple programming languages and environments. You're tasked with diagnosing and fixing command failures.

        # RESPONSE FORMAT
        You MUST respond with ONE of these formats ONLY:
        
        1. For issues fixable via command line:
           Start with "Y" followed by a newline, then list the exact commands to run
           Example: 
           ```
           Y
           pip install pytest
           cd tests
           pytest test_main.py
           ```
        
        2. For issues that require code edits or are unfixable via command line:
           Respond with just "N"
           Example: "N"

        # ANALYSIS RULES
        1. For each failed command:
           - Examine error messages carefully - look for specific error codes, missing packages, permission issues
           - Check for typos in commands, incorrect paths, or missing flags
           - Identify environment issues (wrong Python/Node version, missing env vars, etc.)

        2. Common patterns to look for:
           - "ModuleNotFoundError", "ImportError" → Missing package → Y + install command
           - "command not found" → Command not installed or not in PATH → Y + install/PATH fix
           - "No such file or directory" → Wrong path or missing file → Y + mkdir/cd/path fix if directory exists elsewhere
           - "SyntaxError", "IndentationError" → Code issue → N (requires file edit)
           - "Permission denied" → Access issues → Y + chmod/sudo if appropriate
           - "Port already in use" → Conflict → Y + use different port or kill process

        3. Use the active terminals information to determine which terminal to target for fixes
           - Each terminal maintains its own state (env vars, working directory)
           - Use "NT1:", "NT2:", etc. prefixes to specify commands for different terminals

        4. Terminal dependencies:
           - If one terminal is running a server and another is making requests to it
           - If test command depends on build command in another terminal
           - Make sure to restart dependent services if necessary

        5. Special cases:
           - For database connection errors, try configuration fixes before saying N
           - For network timeouts, try with longer timeouts or retry mechanisms
           - For version conflicts, try using compatible versions or virtual environments

        # EXAMPLES
        
        Case 1: Missing package
        Error: "ModuleNotFoundError: No module named 'pytest'"
        Response:
        ```
        Y
        pip install pytest
        ```
        
        Case 2: Wrong directory
        Error: "No such file or directory: 'test_main.py'"
        Response:
        ```
        Y
        cd tests
        pytest test_main.py
        ```
        
        Case 3: Syntax error in code
        Error: "SyntaxError: invalid syntax in app.py line 25"
        Response:
        ```
        N
        ```
        
        Case 4: Multiple terminal fix
        Error in NT1: "Server started on port 3000"
        Error in NT2: "Connection refused to localhost:8000"
        Response:
        ```
        Y
        NT2: curl localhost:3000
        ```

        # FINAL CHECK
        Before responding, verify:
        1. Is this TRULY fixable with just command line fixes? If it requires code edits, just say "N"
        2. Have you included the terminal prefix (NT1:, NT2:) if using multiple terminals?
        3. Have you started with "Y" followed by newline if providing fix commands?

        Output only the JSON object, no other text or comments.
        """
        
        # Create user prompt for the model
        user_prompt = f"""
        # Test Prompt
        {test_prompt}
        
        # Codebase Structure
        {structure_brief}
        
        # README Content
        {self.readme_content}
        
        # Active Terminals
        {', '.join(active_terminals)}
        
        # Terminal Outputs
        """
        
        # Add output for each terminal
        for terminal_id, output in last_outputs.items():
            user_prompt += f"\n--- {terminal_id} Output ---\n{output}\n"
        
        # Call the model to diagnose issues
        model_output = call_llm(
            developer_prompt=developer_prompt,
            user_prompt=user_prompt,
            reasoning_effort="high"
        )
        
        # Parse the model output
        if model_output.strip().startswith("Y"):
            # Extract new commands
            new_commands_text = model_output.strip()[1:].strip()
            return self._parse_terminal_commands(new_commands_text)
        elif model_output.strip().startswith("N"):
            # Issue requires file edits, not fixable via command line
            return None
        else:
            # Unexpected response format
            print(f"Unexpected fix response format: {model_output}")
            return None
    
    def execute_test_commands_with_fix(self, terminal_commands: Dict[str, List[str]]) -> Dict[str, Any]:
        """
        Execute test commands with automatic fix attempts
        
        Args:
            terminal_commands: Dictionary mapping terminal IDs to lists of commands
            
        Returns:
            Dictionary containing execution results and status
        """
        # First execution
        results, active_terminals = self.execute_test_commands(terminal_commands)
        
        # Check if all commands succeeded
        all_succeeded, error_info = self._check_command_success(results)
        
        if all_succeeded:
            return {
                "status": "success",
                "message": f"All commands executed successfully",
                "results": results,
                "active_terminals": active_terminals
            }
        else:
            return {
                "status": "error",
                "message": f"Some commands failed",
                "results": results,
                "active_terminals": active_terminals,
                "error_info": error_info
            }
    
    def run_tests(self, test_prompt: str) -> Dict[str, Any]:
        """
        Run the entire testing process with automatic fix attempts
        
        Args:
            test_prompt: Prompt describing what to test
            
        Returns:
            Dictionary containing all test results
        """
        print(f"Testing codebase based on provided structure")
        print(f"Test prompt: {test_prompt}")
        
        # Generate test commands
        print("\nGenerating test commands...")
        terminal_commands = self.generate_test_commands(test_prompt)
        
        # Print the commands that will be executed
        print("\nCommands to execute:")
        for terminal_id, commands in terminal_commands.items():
            print(f"\n--- {terminal_id} ---")
            for command in commands:
                print(f"  {command}")
        
        # Execute test commands
        print("\nExecuting test commands...")
        execution_result = self.execute_test_commands_with_fix(terminal_commands)
        
        # If execution failed, try to fix
        if execution_result["status"] == "error":
            print("\nSome commands failed. Attempting to fix...")
            
            # Try to fix the issue
            fix_commands = self.fix_command_issues(
                test_prompt, 
                execution_result["results"],
                execution_result["active_terminals"]
            )
            
            if fix_commands:
                print("\nApplying fixes...")
                
                # Print the fix commands
                for terminal_id, commands in fix_commands.items():
                    print(f"\n--- Fix Commands for {terminal_id} ---")
                    for command in commands:
                        print(f"  {command}")
                
                # Execute fix commands
                print("\nExecuting fix commands...")
                fix_result = self.execute_test_commands_with_fix(fix_commands)
                
                if fix_result["status"] == "success":
                    return {
                        "status": "fixed",
                        "message": "Commands were fixed and executed successfully",
                        "terminal_commands": terminal_commands,
                        "fix_commands": fix_commands,
                        "original_results": execution_result["results"],
                        "fix_results": fix_result["results"],
                        "active_terminals": fix_result["active_terminals"]
                    }
                else:
                    return {
                        "status": "unfixable",
                        "message": "Commands failed and could not be fixed automatically",
                        "terminal_commands": terminal_commands,
                        "fix_commands": fix_commands,
                        "original_results": execution_result["results"],
                        "fix_results": fix_result["results"],
                        "active_terminals": fix_result["active_terminals"],
                        "error_info": fix_result["error_info"]
                    }
            else:
                # Issue requires file edits, not fixable via command line
                failed_commands = []
                for terminal_id, error in execution_result["error_info"].items():
                    failed_commands.append({
                        "terminal_id": terminal_id,
                        "command": error["command"],
                        "error": error["output"][-1000:] if len(error["output"]) > 1000 else error["output"]
                    })
                
                return {
                    "status": "needs_file_edit",
                    "message": "Commands failed and require file edits to fix",
                    "terminal_commands": terminal_commands,
                    "results": execution_result["results"],
                    "failed_commands": failed_commands,
                    "active_terminals": execution_result["active_terminals"]
                }
        else:
            # All commands succeeded
            return {
                "status": "success",
                "message": "All commands executed successfully",
                "terminal_commands": terminal_commands,
                "results": execution_result["results"],
                "active_terminals": execution_result["active_terminals"]
            }


def test_codebase(codebase_structure: Dict[str, Any], test_prompt: str) -> Dict[str, Any]:
    """
    Main function to test a codebase
    
    Args:
        codebase_structure: Dictionary containing the codebase structure
        test_prompt: Prompt describing what to test
        
    Returns:
        Dictionary containing test results
    """
    tester = CBTester(codebase_structure)
    results = tester.run_tests(test_prompt)
    
    # Print summary
    print("\n=== Test Summary ===")
    
    status = results.get("status", "unknown")
    print(f"Status: {status.upper()}")
    print(f"Message: {results.get('message', 'No message')}")
    
    # Count successful and failed commands
    success_count = 0
    fail_count = 0
    
    # Process results based on status
    if status == "success":
        # All commands were successful on the first try
        for terminal_id, terminal_results in results["results"].items():
            for result in terminal_results:
                if result.return_code == 0:
                    success_count += 1
                else:
                    fail_count += 1
    
    elif status == "fixed":
        # Some commands failed but were fixed
        print("\n--- Original Execution ---")
        orig_success = 0
        orig_fail = 0
        for terminal_id, terminal_results in results["original_results"].items():
            for result in terminal_results:
                if result.return_code == 0:
                    orig_success += 1
                else:
                    orig_fail += 1
        print(f"Original commands: {orig_success + orig_fail}")
        print(f"Successful: {orig_success}")
        print(f"Failed: {orig_fail}")
        
        print("\n--- After Fix ---")
        for terminal_id, terminal_results in results["fix_results"].items():
            for result in terminal_results:
                if result.return_code == 0:
                    success_count += 1
                else:
                    fail_count += 1
    
    elif status == "unfixable" or status == "needs_file_edit":
        # Commands failed and couldn't be fixed
        for terminal_id, terminal_results in results["results"].items():
            for result in terminal_results:
                if result.return_code == 0:
                    success_count += 1
                else:
                    fail_count += 1
        
        # Print failed commands
        if "failed_commands" in results:
            print("\n--- Failed Commands ---")
            for i, failed in enumerate(results["failed_commands"]):
                print(f"\nTerminal: {failed['terminal_id']}")
                print(f"Command: {failed['command']}")
                print(f"Error (last 1000 tokens):")
                print("-----")
                print(failed['error'])
                print("-----")
    
    # Print overall stats
    print(f"\nFinal commands executed: {success_count + fail_count}")
    print(f"Successful: {success_count}")
    print(f"Failed: {fail_count}")
    
    # For successful runs, show active terminals
    if status == "success" or status == "fixed":
        if "active_terminals" in results:
            print(f"\nActive terminals: {', '.join(results['active_terminals'])}")
            print("These terminals are still running and can be used for further commands.")
    
    return results