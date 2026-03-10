import json
import logging
import os
import shutil
import sys
import re

# Add the project root to the Python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.append(project_root)
BASE_PATH = "/Users/uditdasari/projects/codebase-generation"
from cbimport import importcb
from models import call_gemini_2_5_flash, call_llm
from utils.cbdbg.intelligent_lint import intelligent_lint_file
from utils.ctorust import (
    run_cargo_check, 
    run_cargo_clippy, 
    run_cargo_audit,
    run_cargo_bench,
    run_cargo_test,
    run_cargo_tarpaulin,
    run_cargo_build
)
from utils.ctorust.rust_analyser import RustAnalyzer
from utils.cbimport.import_content import import_repo
from utils.terminal_use.terminal_use_agent import execute_nl_command

# logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)



from collections import defaultdict, deque


def process_dag(d, remove_rawc=False):
    result = {}
    for k, v in d.items():
        if isinstance(v, dict):
            if "info" in v:
                v.pop("info")
            if "rawc" in v:
                # Generate code structure summary using LLM
                developer_prompt = """Analyze this C code and provide a summary focusing on:
                1. Code structure (functions, classes, etc.)
                2. Import/include dependencies
                3. Key function signatures and their dependencies
                4. Brief overview of logic (secondary focus)"""
                
                v["code_structure"] = call_llm(developer_prompt, v["rawc"], "high")
                if remove_rawc:
                    v.pop("rawc")
            if "rawc_lines" in v:
                v.pop("rawc_lines")
            result[k] = process_dag(v)
        else:
            result[k] = v
    return result


def topological_sort(rust_dag):
    """
    Perform topological sort on the Rust DAG based on dependencies.
    Returns a list of files in the order they should be processed.
    """
    # Create adjacency list
    graph = defaultdict(list)
    in_degree = defaultdict(int)
    
    # Add all nodes to in_degree to handle nodes with no dependencies
    for file_path in rust_dag:
        in_degree[file_path] = 0
    
    # Build the graph
    for file_path, data in rust_dag.items():
        deps = data.get('dependencies', [])
        for dep in deps:
            graph[dep].append(file_path)
            in_degree[file_path] += 1
    
    # Queue for nodes with no incoming edges
    queue = deque([file_path for file_path, degree in in_degree.items() if degree == 0])
    
    # Result list
    sorted_files = []
    
    # Process the queue
    while queue:
        current = queue.popleft()
        sorted_files.append(current)
        
        # Reduce in-degrees of adjacent nodes
        for neighbor in graph[current]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)
    
    # If not all nodes are in the result, there's a cycle
    if len(sorted_files) != len(rust_dag):
        print("Warning: Cycle detected in the dependency graph")
    
    return sorted_files


def get_c_file_content(c_dag, c_file_path):
    """
    Retrieve the raw C code content for a given file path from the C DAG.
    """
    if c_file_path in c_dag and "rawc" in c_dag[c_file_path]:
        return c_dag[c_file_path]["rawc"]
    elif c_file_path in c_dag and "rawc_lines" in c_dag[c_file_path]:
        return "\n".join(c_dag[c_file_path]["rawc_lines"])
    return None


def generate_rust_file(rust_file_path, rust_file_info, c_dag, generated_files, output_dir, rust_dag):
    """
    Generate a Rust file based on the C code and dependencies.
    
    Args:
        rust_file_info: Information about the Rust file to generate
        c_dag: The C code DAG with raw code
        generated_files: Dict of already generated Rust files
        output_dir: Root directory for output
        rust_dag: The Rust DAG to update with generated code
    """
    print(f"\n=== Processing {rust_file_path} ===")
    print(f"- Output directory: {output_dir}")
    
    # Skip if the file is not a Rust source file (like README.md or Cargo.toml)
    if not rust_file_path.endswith('.rs') and not rust_file_path == 'Cargo.toml':
        print(f"- File is not a Rust source file or Cargo.toml: {rust_file_path}")
        if rust_file_path == 'README.md':
            print(f"- Found README.md, attempting to copy it")
            # Just copy the README
            src_content = None
            for c_file in rust_file_info.get('required_c_files', []):
                if c_file == 'README.md':
                    print(f"- Looking for README content in C file: {c_file}")
                    src_content = get_c_file_content(c_dag, c_file)
                    if src_content:
                        print(f"- Found README content in {c_file}")
                    break
            
            if src_content:
                # Create README.md in the output directory
                output_path = os.path.join(output_dir, rust_file_path)
                print(f"- Writing README to: {output_path}")
                os.makedirs(os.path.dirname(output_path), exist_ok=True)
                with open(output_path, 'w') as f:
                    f.write(src_content)
                print(f"- Successfully copied {rust_file_path}")
                
                # Add raw content to the Rust DAG
                if rust_file_path in rust_dag:
                    rust_dag[rust_file_path]["raw_rust"] = src_content
                    print(f"- Updated Rust DAG with README content")
            else:
                print(f"- No README content found in C files")
        return
    
    print(f"- Collecting C code from required files")
    # Collect C code from required files
    c_code_sections = []
    for c_file in rust_file_info.get('c_sources', []):
        print(f"  - Processing required C file: {c_file}")
        content = get_c_file_content(c_dag, c_file)
        if content:
            print(f"    - Found content ({len(content)} bytes)")
            c_code_sections.append(f"/* {c_file} */\n{content}")
        else:
            print(f"    - WARNING: Could not find content for C file {c_file}")
    
    c_code = "\n\n".join(c_code_sections)
    print(f"- Collected {len(c_code_sections)} C code sections")
    
    print(f"- Collecting Rust code from dependencies")
    # Collect Rust code from dependencies
    rust_deps_code = []
    for dep in rust_file_info.get('dependencies', []):
        print(f"  - Processing dependency: {dep}")
        if dep in generated_files:
            print(f"    - Found generated dependency ({len(generated_files[dep])} bytes)")
            rust_deps_code.append(f"/* Dependency: {dep} */\n{generated_files[dep]}")
        else:
            print(f"    - WARNING: Dependency {dep} not found in generated files")
    
    rust_deps = "\n\n".join(rust_deps_code)
    print(f"- Collected {len(rust_deps_code)} Rust dependency code sections")
    
    # Build the prompt for O3 Mini
    if rust_file_path == 'Cargo.toml':
        print(f"- Generating Cargo.toml file")
        prompt = """Create a very basic Cargo.toml file without any dependencies.
        It should have a name, version, and edition."""
        
        rust_code = call_llm(prompt, "", "high")
        print(f"- Generated Cargo.toml ({len(rust_code)} bytes)")
    else:
        print(f"- Building prompt for translating C to Rust")
        prompt = f"""Translate the following C code to idiomatic Rust code.

The Rust file to be created is: {rust_file_path}

Here are the C source files that need to be translated:
{c_code}

{'Here are the Rust dependencies that have already been generated:' if rust_deps else ''}
{rust_deps}

Please follow these guidelines:
1. Use idiomatic Rust patterns (e.g., Option/Result instead of null checks)
2. Use Rust's safety features (proper ownership, borrowing)
3. Replace C-style arrays with Rust arrays or Vec where appropriate
4. Use proper Rust visibility modifiers (pub, etc.)
5. Organize the code into appropriate modules
6. Add necessary attributes and documentation

The output should be only the Rust code for {rust_file_path}, structured according to Rust conventions.
"""
        print(f"- Calling LLM to translate to Rust")
        rust_code = call_llm(prompt, "", "high")
        print(f"- Got translated Rust code ({len(rust_code)} bytes)")
    
    # Create the directory if it doesn't exist
    output_path = os.path.join(output_dir, rust_file_path)
    print(f"- Output path: {output_path}")
    
    # Create directory structure
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    print(f"- Created directory: {os.path.dirname(output_path)}")
    
    # Write the Rust code to file
    with open(output_path, 'w') as f:
        f.write(rust_code)
    print(f"- Successfully wrote {len(rust_code)} bytes to {output_path}")
    
    # Store the generated code for dependencies
    generated_files[rust_file_path] = rust_code
    print(f"- Stored generated code in memory for future dependencies")
    
    # Add raw content to the Rust DAG
    if rust_file_path in rust_dag:
        rust_dag[rust_file_path]["raw_rust"] = rust_code
        print(f"- Updated Rust DAG with generated code")
    else:
        print(f"- WARNING: {rust_file_path} not found in rust_dag")
    
    print(f"=== Completed {rust_file_path} ===\n")
    return rust_code

def analyze_compiler_feedback(compiled_feedback, rust_dag=None, custom_prompt=None):
    """
    Analyze compiler feedback and generate recommendations for changes.
    
    Args:
        compiled_feedback: Output from cargo build with errors/warnings (string or dict)
        rust_dag: The complete Rust DAG with dependency information
        custom_prompt: Optional custom analysis prompt for specific feedback types
        
    Returns:
        List of dictionaries with recommended changes, or empty list if no changes needed
    """
    print(f"\n{'ANALYZING FEEDBACK FOR SUGGESTED CHANGES':}")
    
    # Convert compiled_feedback to string if it's a dictionary
    if isinstance(compiled_feedback, dict):
        # Extract the relevant error information from the dictionary
        if "output" in compiled_feedback:
            compiled_feedback = compiled_feedback["output"]
        else:
            # Convert the entire dict to a string representation
            compiled_feedback = json.dumps(compiled_feedback, indent=2)
    
    # Skip analysis if no issues found
    if compiled_feedback == "no issues found":
        print(f"{'✓ No compiler issues to analyze':^70}")
        return []
    
    # Count errors and warnings
    num_errors = compiled_feedback.lower().count("error")
    num_warnings = compiled_feedback.lower().count("warning")
    print(f"{'FEEDBACK SUMMARY:':^70}")
    print(f"  • Found approximately {num_errors} errors and {num_warnings} warnings")
    
    # Ask LLM to analyze feedback and suggest changes
    print(f"\n{'GENERATING ANALYSIS WITH LLM:':^70}")
    
    # Use custom prompt if provided, otherwise use the default
    if custom_prompt:
        print(f"{'Using specialized analysis prompt':^70}")
        feedback_analysis_prompt = custom_prompt
    else:
        print(f"{'Using default analysis prompt':^70}")
        feedback_analysis_prompt = """Analyze this Rust compiler feedback and suggest specific file changes.
        
        For each file that needs changes, provide:
        1. The file_name that needs to be modified
        2. Detailed edit_info explaining what to change and how
        3. A list of rust_dependencies this file depends on (other Rust files needed for context)
        
        IMPORTANT NOTES:
        - 'rust_dependencies' means the Rust files that THIS file DEPENDS ON (not files that depend on this file)
        - If a file is changed, you MUST also identify any other files that depend on it that might need updates
        - Use the provided Rust DAG to determine correct dependencies
        - Consider both direct dependencies AND transitive dependencies that might be affected
        - If one file changes, ANY files that import or use code from that file may need changes too
        
        If no changes are needed, return an empty list [].
        
        Your response should be a JSON list of objects, each with these fields:
        [
            {
                "file_name": "src/main.rs",
                "edit_info": "Change function signature to include proper error handling...",
                "rust_dependencies": ["src/lib.rs", "src/utils.rs"]
            },
            ...
        ]
        
        Be specific about what needs to change in each file based on the compiler errors.
        """
    
    # Add the Rust DAG to the prompt if available
    if rust_dag:
        print(f"{'Including Rust DAG in analysis for dependency context':^70}")
        feedback_analysis_prompt += """
        
        Here is the complete Rust DAG with dependency information to help you determine affected files:
        """
        # Convert DAG to a serialized JSON string
        rust_dag_str = json.dumps(rust_dag, indent=2)
        feedback_analysis_prompt += f"\n{rust_dag_str}\n"
        
        feedback_analysis_prompt += """
        Use this DAG to:
        1. Identify direct dependencies for files that need changes
        2. Find any files that depend on changed files (these might need updates too)
        3. Understand the complete dependency tree to ensure consistent changes
        """
    
    # Get change recommendations from LLM
    print(f"{'Sending compiler feedback to LLM for analysis...':^70}")
    print(f"{'Please wait, this may take a moment...':^70}")
    change_recommendations_str = call_llm(feedback_analysis_prompt, compiled_feedback, "high")
    
    try:
        change_recommendations = json.loads(change_recommendations_str)
        
        # Print a formatted summary of recommendations
        if change_recommendations:
            print(f"\n{'RECEIVED {len(change_recommendations)} CHANGE RECOMMENDATIONS':^70}")
            
            print(f"\n{'FILES THAT NEED CHANGES:':^70}")
            for i, rec in enumerate(change_recommendations, 1):
                file_name = rec['file_name']
                deps = rec['rust_dependencies']
                deps_str = ", ".join(deps) if deps else "None"
                
                print(f"  {i}. {file_name}")
                print(f"     Dependencies: {deps_str}")
                
                # Print a snippet of the edit info (first line)
                edit_lines = rec['edit_info'].split('\n')
                first_line = edit_lines[0][:60] + ("..." if len(edit_lines[0]) > 60 else "")
                print(f"     Changes: {first_line}")
                if len(edit_lines) > 1:
                    print(f"     + {len(edit_lines)-1} more lines of changes")
                print()
        else:
            print(f"\n{'✓ No changes needed based on feedback analysis':^70}")
        
        return change_recommendations
        
    except json.JSONDecodeError as e:
        print(f"\n{'!'*70}")
        print(f"{'ERROR: FAILED TO PARSE LLM RESPONSE AS JSON':^70}")
        print(f"{'This might indicate an issue with the LLM response format':^70}")
        print(f"{'!'*70}")
        
        # Print the first portion of the problematic response
        print("\nResponse snippet:")
        print("-" * 40)
        preview = change_recommendations_str[:500]
        print(preview + ("..." if len(change_recommendations_str) > 500 else ""))
        print("-" * 40)
        
        return []  # Return empty list in case of error

def apply_feedback_to_rust_project(rust_dag, change_recommendations, output_dir, sorted_files):
    """
    Process change recommendations and update the Rust project files accordingly.
    
    Args:
        rust_dag: The Rust DAG containing file information
        change_recommendations: List of dictionaries with recommended changes
        output_dir: Directory containing the generated Rust project
        sorted_files: List of files in topological order
        
    Returns:
        Updated rust_dag after applying changes
    """
    print(f"\n{'-'*70}")
    print(f"{'APPLYING CODE CHANGES TO FILES':^70}")
    print(f"{'-'*70}")
    
    if not change_recommendations:
        print(f"{'No changes to apply':^70}")
        return rust_dag
        
    # Apply changes to each file in topological order
    files_updated = set()
    print(f"\n{'PROCESSING FILES IN DEPENDENCY ORDER:':^70}")
    
    # Count total files to be processed
    files_to_update = set(rec["file_name"] for rec in change_recommendations)
    print(f"{'Files to update:':^70}")
    for file_name in files_to_update:
        print(f"  • {file_name}")
    
    for file_path in sorted_files:
        # Find if this file has changes
        for recommendation in change_recommendations:
            if recommendation["file_name"] == file_path:
                print(f"\n{'UPDATING FILE: {file_path}':^70}")
                
                # Get the current file content
                current_path = os.path.join(output_dir, file_path)
                try:
                    with open(current_path, 'r') as f:
                        current_content = f.read()
                    print(f"✓ Read {len(current_content)} bytes from {file_path}")
                except FileNotFoundError:
                    print(f"⚠ File not found: {file_path}. Creating new file.")
                    current_content = ""
                    # Create directory structure
                    os.makedirs(os.path.dirname(os.path.join(output_dir, file_path)), exist_ok=True)
                
                # Get dependency content if they've been updated
                dependencies_content = []
                if recommendation["rust_dependencies"]:
                    print(f"\n{'PROCESSING DEPENDENCIES:':^70}")
                for dep in recommendation["rust_dependencies"]:
                    if dep in files_updated:
                        print(f"  ↪ Including updated dependency: {dep}")
                        dep_path = os.path.join(output_dir, dep)
                        with open(dep_path, 'r') as f:
                            dep_content = f.read()
                        dependencies_content.append(f"/* Dependency: {dep} */\n{dep_content}")
                    else:
                        print(f"  ⚠ Dependency not yet updated: {dep}")
                deps_content_str = "\n\n".join(dependencies_content)
                
                # Print edit info summary
                print(f"\n{'CHANGES TO APPLY:':^70}")
                edit_lines = recommendation["edit_info"].split('\n')
                max_preview_lines = 10
                for i, line in enumerate(edit_lines[:max_preview_lines]):
                    print(f"  {i+1}. {line[:80]}" + ("..." if len(line) > 80 else ""))
                if len(edit_lines) > max_preview_lines:
                    print(f"  ... and {len(edit_lines) - max_preview_lines} more lines of changes")
                
                # Create prompt for updating the file
                update_prompt = f"""Update this Rust file based on compiler feedback.
                
                File to update: {file_path}
                
                Current content:
                {current_content}
                
                {'Dependencies that have been updated:' if deps_content_str else ''}
                {deps_content_str}
                
                Requested changes:
                {recommendation["edit_info"]}
                
                IMPORTANT: Return ONLY the complete Rust code. Do not include ANY text before or after the code.
                DO NOT add any introductory text like "Here's the updated code:" or explanations.
                DO NOT wrap the code in ```rust or ``` blocks.
                If you need to explain anything, do so ONLY in code comments.
                Your entire response should be valid Rust code that can be directly written to a file.
                """
                
                # Call LLM to update the file
                print(f"\n{'GENERATING UPDATED CONTENT:':^70}")
                print(f"{'Requesting LLM to fix file based on feedback...':^70}")
                updated_content = call_llm(update_prompt, "", "high")
                print(f"✓ Received updated content ({len(updated_content)} bytes)")
                
                # Show a summary of changes (preview)
                if current_content and updated_content:
                    print(f"\n{'CONTENT CHANGES SUMMARY:':^70}")
                    # Simple diff logic to show approximate changes
                    current_lines = current_content.splitlines()
                    updated_lines = updated_content.splitlines()
                    
                    # Count of lines added/removed/changed
                    added = len(updated_lines) - len(current_lines)
                    if added > 0:
                        print(f"  + Added {added} new lines")
                    elif added < 0:
                        print(f"  - Removed {abs(added)} lines")
                    
                    # Show up to 5 sample changed lines
                    changes_shown = 0
                    max_changes_to_show = 5
                    for i in range(min(len(current_lines), len(updated_lines))):
                        if current_lines[i] != updated_lines[i] and changes_shown < max_changes_to_show:
                            print(f"  • Line {i+1}:")
                            print(f"    - Old: {current_lines[i][:60]}" + ("..." if len(current_lines[i]) > 60 else ""))
                            print(f"    + New: {updated_lines[i][:60]}" + ("..." if len(updated_lines[i]) > 60 else ""))
                            changes_shown += 1
                
                # Write the updated content to file
                with open(current_path, 'w') as f:
                    f.write(updated_content)
                print(f"✓ Saved updated {file_path} to disk")
                
                # Update the DAG
                if file_path in rust_dag:
                    rust_dag[file_path]["raw_rust"] = updated_content
                    print(f"✓ Updated {file_path} in DAG")
                
                # Add to set of updated files
                files_updated.add(file_path)
                break
    
    print(f"\n{'═'*70}")
    if files_updated:
        print(f"{f'UPDATED {len(files_updated)} FILES':^70}")
        for updated_file in sorted(files_updated):
            print(f"  ✓ {updated_file}")
    else:
        print(f"{'NO FILES WERE UPDATED':^70}")
    print(f"{'═'*70}")
    
    return rust_dag

def process_rust_project_feedback(rust_dag, output_dir, sorted_files=None):
    """
    Main feedback function that processes feedback for a Rust project and updates it.
    Runs in a loop up to 5 iterations to fix all compiler issues, applying various
    cargo feedback tools in sequence.
    
    Args:
        rust_dag: The Rust DAG containing file information
        output_dir: Directory containing the generated Rust project
        sorted_files: Optional list of files in topological order, will be calculated if not provided
        
    Returns:
        Updated rust_dag after applying changes
    """
    from utils.ctorust import (
        run_cargo_check, 
        run_cargo_clippy, 
        run_cargo_audit,
        run_cargo_bench,
        run_cargo_test,
        run_cargo_tarpaulin,
        run_cargo_build
    )
    
    # If sorted_files not provided, perform topological sort
    if sorted_files is None:
        sorted_files = topological_sort(rust_dag)
        print(f"Calculated topological sort order with {len(sorted_files)} files")
    
    print(f"\n{'='*70}")
    print(f"{'STARTING RUST FEEDBACK LOOP':^70}")
    print(f"{'='*70}")
    print(f"{'The feedback loop will run up to 5 iterations, checking for issues':^70}")
    print(f"{'and applying fixes after each round':^70}")
    print(f"{'='*70}")
    
    # Initialize variables for the feedback loop
    max_iterations = 3
    current_iteration = 0
    still_has_issues = True
    updated_dag = rust_dag
    
    while still_has_issues and current_iteration < max_iterations:
        current_iteration += 1
        print(f"\n{'='*70}")
        print(f"{f'FEEDBACK ITERATION {current_iteration}/{max_iterations}':^70}")
        print(f"{'='*70}")
        
        # Step 1: Run cargo check (for type and syntax errors) 
        max_check_iterations = 1
        check_iteration = 0
        has_check_issues = True
        
        while has_check_issues and check_iteration < max_check_iterations:
            check_iteration += 1
            print(f"\n{'-'*70}")
            print(f"{'STEP 1: RUNNING CARGO CHECK':^70}")
            print(f"{f'Check iteration {check_iteration}/{max_check_iterations}':^70}")
            print(f"{'Checking for basic compilation errors without building':^70}")
            print(f"{'-'*70}")
            check_feedback = run_cargo_check(output_dir)
            
            if check_feedback != "no issues found":
                print(f"\n{'*'*70}")
                print(f"{'CARGO CHECK FOUND ISSUES:':^70}")
                print(f"{'*'*70}")
                # Print a formatted version of the feedback
                print(check_feedback)
                
                # Analyze check feedback
                print(f"\n{'>'*70}")
                print(f"{'ANALYZING CARGO CHECK FEEDBACK':^70}")
                print(f"{'>'*70}")
                check_prompt = """Analyze this Rust cargo check feedback and suggest specific file changes.
                Cargo check focuses on finding compilation errors without producing binaries.
                
                For each file that needs changes, provide:
                1. The file_name that needs to be modified
                2. Detailed edit_info explaining what to change and how
                3. A list of rust_dependencies this file depends on (other Rust files needed for context)
                
                Focus on addressing type errors, missing imports, syntax errors, and other basic compilation issues.
                
                Your response should be a JSON list of objects with the structure shown below.
                If no changes are needed, return an empty list [].
                
                [
                    {
                        "file_name": "src/main.rs",
                        "edit_info": "Add missing import for std::io",
                        "rust_dependencies": ["src/lib.rs"]
                    },
                    ...
                ]
                """
                check_recommendations = analyze_compiler_feedback(check_feedback, updated_dag, check_prompt)
                
                if check_recommendations:
                    print(f"\n{'+'*70}")
                    print(f"{f'APPLYING {len(check_recommendations)} CHANGES FROM CARGO CHECK':^70}")
                    for i, rec in enumerate(check_recommendations, 1):
                        print(f"  {i}. File: {rec['file_name']}")
                        # Show first 100 chars of edit info
                        edit_info = rec['edit_info']
                        if len(edit_info) > 100:
                            edit_info = edit_info[:97] + "..."
                        print(f"     Changes: {edit_info}")
                    print(f"{'+'*70}")
                    
                    updated_dag = apply_feedback_to_rust_project(updated_dag, check_recommendations, output_dir, sorted_files)
                    continue  # Try another check iteration
                else:
                    print(f"{'No actionable recommendations from cargo check feedback':^70}")
                    has_check_issues = True
                    break  # Exit check loop if we can't make progress
            else:
                print(f"{'✓ No issues found with cargo check':^70}")
                has_check_issues = False
                break  # Exit check loop if no issues found
        

        # Step 2: Run cargo clippy (for code quality and best practices)
        print(f"\n{'-'*70}")
        print(f"{'STEP 2: RUNNING CARGO CLIPPY':^70}")
        print(f"{'Checking for code quality issues and best practices':^70}")
        print(f"{'-'*70}")

        # Run clippy in a loop until no more recommendations or max iterations reached
        max_clippy_iterations = 1
        clippy_iteration = 0
        has_clippy_issues = True

        while clippy_iteration < max_clippy_iterations and has_clippy_issues:
            clippy_iteration += 1
            print(f"\n{'CLIPPY ITERATION {clippy_iteration}/{max_clippy_iterations}':^70}")

            clippy_feedback = run_cargo_clippy(output_dir)
            
            if clippy_feedback != "no issues found":
                print(f"\n{'*'*70}")
                print(f"{'CARGO CLIPPY FOUND ISSUES:':^70}")
                print(f"{'*'*70}")
                # Print a formatted version of the feedback
                print(clippy_feedback)
                
                # Analyze clippy feedback
                print(f"\n{'>'*70}")
                print(f"{'ANALYZING CARGO CLIPPY FEEDBACK':^70}")
                print(f"{'>'*70}")
                clippy_prompt = """Analyze this Rust cargo clippy feedback and suggest specific file changes.
                Clippy focuses on code quality, style, and best practices rather than just compilation.
                
                For each file that needs changes, provide:
                1. The file_name that needs to be modified
                2. Detailed edit_info explaining what to change and how
                3. A list of rust_dependencies this file depends on (other Rust files needed for context)
                
                Focus on improving code style, eliminating redundancies, and following Rust best practices.
                
                Your response should be a JSON list of objects with the structure shown below.
                If no changes are needed, return an empty list [].
                
                [
                    {
                        "file_name": "src/main.rs",
                        "edit_info": "Replace deprecated function with recommended alternative",
                        "rust_dependencies": []
                    },
                    ...
                ]
                """
                clippy_recommendations = analyze_compiler_feedback(clippy_feedback, updated_dag, clippy_prompt)
                
                if clippy_recommendations:
                    print(f"\n{'+'*70}")
                    print(f"{f'APPLYING {len(clippy_recommendations)} CHANGES FROM CARGO CLIPPY':^70}")
                    for i, rec in enumerate(clippy_recommendations, 1):
                        print(f"  {i}. File: {rec['file_name']}")
                        # Show first 100 chars of edit info
                        edit_info = rec['edit_info']
                        if len(edit_info) > 100:
                            edit_info = edit_info[:97] + "..."
                        print(f"     Changes: {edit_info}")
                    print(f"{'+'*70}")
                    
                    updated_dag = apply_feedback_to_rust_project(updated_dag, clippy_recommendations, output_dir, sorted_files)
                    continue  # Try another clippy iteration
                else:
                    print(f"{'No actionable recommendations from cargo clippy feedback':^70}")
                    has_clippy_issues = True
                    break  # Exit clippy loop if we can't make progress
            else:
                print(f"{'✓ No issues found with cargo clippy':^70}")
                has_clippy_issues = False
                break  # Exit clippy loop if no issues found
        
        
        # Step 3: Run cargo test (if tests exist)
        max_test_iterations = 1
        test_iteration = 0
        has_test_issues = True

        while has_test_issues and test_iteration < max_test_iterations:
            test_iteration += 1
            print(f"\n{'-'*70}")
            print(f"{'STEP 3: RUNNING CARGO TEST':^70}")
            print(f"{f'Test iteration {test_iteration}/{max_test_iterations}':^70}")
            print(f"{'Checking if tests pass':^70}")
            print(f"{'-'*70}")
            test_feedback = run_cargo_test(output_dir)
            
            if test_feedback != "no issues found" and "test result: FAILED" in test_feedback:
                print(f"\n{'*'*70}")
                print(f"{'CARGO TEST FOUND FAILURES:':^70}")
                print(f"{'*'*70}")
                # Print a formatted version of the feedback
                print(test_feedback)
                
                # Analyze test feedback
                print(f"\n{'>'*70}")
                print(f"{'ANALYZING CARGO TEST FEEDBACK':^70}")
                print(f"{'>'*70}")
                test_prompt = """Analyze this Rust cargo test feedback and suggest specific file changes.
                Test failures indicate bugs in the implementation or misaligned test expectations.
                
                For each file that needs changes, provide:
                1. The file_name that needs to be modified
                2. Detailed edit_info explaining what to change and how
                3. A list of rust_dependencies this file depends on (other Rust files needed for context)
                
                Focus on fixing implementation bugs or updating tests to match expected behavior.
                
                Your response should be a JSON list of objects with the structure shown below.
                If no changes are needed, return an empty list [].
                
                [
                    {
                        "file_name": "src/lib.rs",
                        "edit_info": "Fix the add() function to handle negative numbers correctly",
                        "rust_dependencies": []
                    },
                    ...
                ]
                """
                test_recommendations = analyze_compiler_feedback(test_feedback, updated_dag, test_prompt)
                
                if test_recommendations:
                    print(f"\n{'+'*70}")
                    print(f"{f'APPLYING {len(test_recommendations)} CHANGES FROM CARGO TEST':^70}")
                    for i, rec in enumerate(test_recommendations, 1):
                        print(f"  {i}. File: {rec['file_name']}")
                        # Show first 100 chars of edit info
                        edit_info = rec['edit_info']
                        if len(edit_info) > 100:
                            edit_info = edit_info[:97] + "..."
                        print(f"     Changes: {edit_info}")
                    print(f"{'+'*70}")
                    
                    updated_dag = apply_feedback_to_rust_project(updated_dag, test_recommendations, output_dir, sorted_files)
                    continue  # Try another test iteration
                else:
                    print(f"{'No actionable recommendations from cargo test feedback':^70}")
                    has_test_issues = True
                    break  # Exit test loop if we can't make progress
            else:
                print(f"{'✓ No test failures found with cargo test':^70}")
        
        
        # Step 4: Run cargo audit (security vulnerabilities)
        max_audit_iterations = 1
        audit_iteration = 0
        has_audit_issues = True

        while audit_iteration < max_audit_iterations and has_audit_issues:
            audit_iteration += 1
            print(f"\n{'-'*70}")
            print(f"{'STEP 4: RUNNING CARGO AUDIT':^70}")
            print(f"{f'Audit iteration {audit_iteration}/{max_audit_iterations}':^70}")
            print(f"{'Checking for security vulnerabilities in dependencies':^70}")
            print(f"{'-'*70}")
            audit_feedback = run_cargo_audit(output_dir)
            
            if audit_feedback != "no issues found":
                print(f"\n{'*'*70}")
                print(f"{'CARGO AUDIT FOUND SECURITY ISSUES:':^70}")
                print(f"{'*'*70}")
                # Print a formatted version of the feedback
                print(audit_feedback)
                
                # Analyze audit feedback
                print(f"\n{'>'*70}")
                print(f"{'ANALYZING CARGO AUDIT FEEDBACK':^70}")
                print(f"{'>'*70}")
                audit_prompt = """Analyze this Rust cargo audit feedback and suggest specific file changes.
                Cargo audit identifies security vulnerabilities in dependencies.
                
                For each file that needs changes, provide:
                1. The file_name that needs to be modified (usually Cargo.toml)
                2. Detailed edit_info explaining what to change and how
                3. A list of rust_dependencies this file depends on (other Rust files needed for context)
                
                Focus on updating vulnerable dependencies to secure versions.
                
                Your response should be a JSON list of objects with the structure shown below.
                If no changes are needed, return an empty list [].
                
                [
                    {
                        "file_name": "Cargo.toml",
                        "edit_info": "Update dependency X from version 0.1.0 to 0.2.0",
                        "rust_dependencies": []
                    },
                    ...
                ]
                """
                audit_recommendations = analyze_compiler_feedback(audit_feedback, updated_dag, audit_prompt)
                
                if audit_recommendations:
                    print(f"\n{'+'*70}")
                    print(f"{f'APPLYING {len(audit_recommendations)} CHANGES FROM CARGO AUDIT':^70}")
                    for i, rec in enumerate(audit_recommendations, 1):
                        print(f"  {i}. File: {rec['file_name']}")
                        # Show first 100 chars of edit info
                        edit_info = rec['edit_info']
                        if len(edit_info) > 100:
                            edit_info = edit_info[:97] + "..."
                        print(f"     Changes: {edit_info}")
                    print(f"{'+'*70}")
                    
                    updated_dag = apply_feedback_to_rust_project(updated_dag, audit_recommendations, output_dir, sorted_files)
                    continue  # Try another audit iteration
                else:
                    print(f"{'No actionable recommendations from cargo audit feedback':^70}")
                    has_audit_issues = True
                    break  # Exit audit loop if we can't make progress
            else:
                print(f"{'✓ No security issues found with cargo audit':^70}")
                has_audit_issues = False
                break  # Exit audit loop if no issues found

        if audit_iteration == max_audit_iterations and has_audit_issues:
            print(f"\n{'!'*70}")
            print(f"{'WARNING: REACHED MAXIMUM AUDIT ITERATIONS':^70}")
            print(f"{'Some security vulnerabilities may remain':^70}")
            print(f"{'!'*70}")
        
        
        # Step 5: Run cargo tarpaulin (code coverage)
        max_coverage_iterations = 1
        coverage_iteration = 0
        has_coverage_issues = True

        while coverage_iteration < max_coverage_iterations and has_coverage_issues:
            coverage_iteration += 1
            print(f"\n{'-'*70}")
            print(f"{'STEP 5: RUNNING CARGO TARPAULIN':^70}")
            print(f"{f'Coverage iteration {coverage_iteration}/{max_coverage_iterations}':^70}")
            print(f"{'Checking test coverage':^70}")
            print(f"{'-'*70}")
            coverage_feedback = run_cargo_tarpaulin(output_dir)
            
            if coverage_feedback != "no issues found" and "Coverage: " in coverage_feedback:
                # Extract coverage percentage for display
                coverage_value = 0
                for line in coverage_feedback.splitlines():
                    if "Coverage: " in line:
                        try:
                            coverage_str = line.split("Coverage: ")[1].strip()
                            coverage_value = float(coverage_str.replace("%", ""))
                            break
                        except:
                            pass
                
                print(f"\n{'*'*70}")
                print(f"{f'CODE COVERAGE: {coverage_value:.2f}%':^70}")
                print(f"{'*'*70}")
                # Print a formatted version of the feedback
                print(coverage_feedback)
                
                # Only analyze if coverage is below a threshold (e.g., 70%)
                if coverage_value < 70:
                    print(f"\n{'>'*70}")
                    print(f"{f'ANALYZING COVERAGE FEEDBACK (BELOW 70%)':^70}")
                    print(f"{'>'*70}")
                    coverage_prompt = """Analyze this Rust code coverage feedback from cargo tarpaulin and suggest improvements.
                    Low coverage indicates code paths that aren't being tested.
                    
                    For each file that needs changes, provide:
                    1. The file_name that needs to be modified (usually test files)
                    2. Detailed edit_info explaining what tests to add
                    3. A list of rust_dependencies this file depends on (other Rust files needed for context)
                    
                    Focus on adding tests for untested code paths to improve coverage.
                    
                    Your response should be a JSON list of objects with the structure shown below.
                    If no changes are needed, return an empty list [].
                    
                    [
                        {
                            "file_name": "src/lib.rs",
                            "edit_info": "Add tests for the error handling path in function X",
                            "rust_dependencies": []
                        },
                        ...
                    ]
                    """
                    coverage_recommendations = analyze_compiler_feedback(coverage_feedback, updated_dag, coverage_prompt)
                    
                    if coverage_recommendations:
                        print(f"\n{'+'*70}")
                        print(f"{f'APPLYING {len(coverage_recommendations)} CHANGES TO IMPROVE COVERAGE':^70}")
                        for i, rec in enumerate(coverage_recommendations, 1):
                            print(f"  {i}. File: {rec['file_name']}")
                            # Show first 100 chars of edit info
                            edit_info = rec['edit_info']
                            if len(edit_info) > 100:
                                edit_info = edit_info[:97] + "..."
                            print(f"     Changes: {edit_info}")
                        print(f"{'+'*70}")
                        
                        updated_dag = apply_feedback_to_rust_project(updated_dag, coverage_recommendations, output_dir, sorted_files)
                        continue  # Try another coverage iteration
                    else:
                        print(f"{'No actionable recommendations to improve coverage':^70}")
                        has_coverage_issues = True
                        break  # Exit coverage loop if we can't make progress
                else:
                    print(f"{f'✓ Coverage is good ({coverage_value:.2f}%)':^70}")
                    has_coverage_issues = False
                    break  # Exit coverage loop if coverage is good
            else:
                print(f"{'✓ No coverage issues found':^70}")
                has_coverage_issues = False
                break  # Exit coverage loop if no issues found

        if coverage_iteration == max_coverage_iterations and has_coverage_issues:
            print(f"\n{'!'*70}")
            print(f"{'WARNING: REACHED MAXIMUM COVERAGE ITERATIONS':^70}")
            print(f"{'Some coverage issues may remain':^70}")
            print(f"{'!'*70}")
            print(f"{'✓ No coverage issues to address':^70}")
        
        
        # Step 5: Run cargo bench (performance benchmarks)
        max_bench_iterations = 1
        bench_iteration = 0
        has_bench_issues = True

        while has_bench_issues and bench_iteration < max_bench_iterations:
            bench_iteration += 1
            print(f"\n{'-'*70}")
            print(f"{'STEP 5: RUNNING CARGO BENCH':^70}")
            print(f"{f'Bench iteration {bench_iteration}/{max_bench_iterations}':^70}")
            print(f"{'Running performance benchmarks':^70}")
            print(f"{'-'*70}")
            bench_feedback = run_cargo_bench(output_dir)
            
            if bench_feedback != "no issues found":
                print(f"\n{'*'*70}")
                print(f"{'CARGO BENCH FOUND ISSUES:':^70}")
                print(f"{'*'*70}")
                # Print a formatted version of the feedback
                print(bench_feedback)
                
                # Analyze bench feedback
                print(f"\n{'>'*70}")
                print(f"{'ANALYZING CARGO BENCH FEEDBACK':^70}")
                print(f"{'>'*70}")
                bench_prompt = """Analyze this Rust cargo bench feedback and suggest specific file changes.
                Focus on improving performance based on benchmark results.
                
                For each file that needs changes, provide:
                1. The file_name that needs to be modified
                2. Detailed edit_info explaining what to change and how
                3. A list of rust_dependencies this file depends on (other Rust files needed for context)
                
                Focus on addressing performance bottlenecks and optimizing critical code paths.
                
                Your response should be a JSON list of objects with the structure shown below.
                If no changes are needed, return an empty list [].
                
                [
                    {
                        "file_name": "src/lib.rs",
                        "edit_info": "Optimize string concatenation in function X by using String::with_capacity",
                        "rust_dependencies": []
                    },
                    ...
                ]
                """
                bench_recommendations = analyze_compiler_feedback(bench_feedback, updated_dag, bench_prompt)
                
                if bench_recommendations:
                    print(f"\n{'+'*70}")
                    print(f"{f'APPLYING {len(bench_recommendations)} CHANGES FROM CARGO BENCH':^70}")
                    for i, rec in enumerate(bench_recommendations, 1):
                        print(f"  {i}. File: {rec['file_name']}")
                        # Show first 100 chars of edit info
                        edit_info = rec['edit_info']
                        if len(edit_info) > 100:
                            edit_info = edit_info[:97] + "..."
                        print(f"     Changes: {edit_info}")
                    print(f"{'+'*70}")
                    
                    updated_dag = apply_feedback_to_rust_project(updated_dag, bench_recommendations, output_dir, sorted_files)
                    continue  # Try another bench iteration
                else:
                    print(f"{'No actionable recommendations from cargo bench feedback':^70}")
                    has_bench_issues = True
                    break  # Exit bench loop if we can't make progress
            else:
                print(f"{'✓ No performance issues found':^70}")
                has_bench_issues = False
                break  # Exit bench loop if no issues found

        if bench_iteration == max_bench_iterations and has_bench_issues:
            print(f"\n{'!'*70}")
            print(f"{'WARNING: REACHED MAXIMUM BENCH ITERATIONS':^70}")
            print(f"{'Some performance issues may remain':^70}")
            print(f"{'!'*70}")

        
        # Step 5: Run rust-analyzer (for static analysis and suggestions)
        max_analyzer_iterations = 1 
        analyzer_iteration = 0
        has_analyzer_issues = True

        while has_analyzer_issues and analyzer_iteration < max_analyzer_iterations:
            analyzer_iteration += 1
            print(f"\n{'-'*70}")
            print(f"{'STEP 5: RUNNING RUST ANALYZER':^70}")
            print(f"{f'Analyzer iteration {analyzer_iteration}/{max_analyzer_iterations}':^70}")
            print(f"{'Static analysis and code suggestions':^70}")
            print(f"{'-'*70}")

            
            analyzer_feedback = []

            print(f"\n{'ANALYZING FILES WITH RUST-ANALYZER:':^70}")
            for file_path in sorted_files:
                full_path = os.path.join(output_dir, file_path)
                analyzer = RustAnalyzer(output_dir, full_path)
                if os.path.exists(full_path):
                    print(f"  • Analyzing {file_path}")
                    analysis = analyzer.analyze_file(full_path)
                    if analysis:
                        analyzer_feedback.append(f"File {file_path}:\n{analysis}")
                analyzer.cleanup()

            if analyzer_feedback:
                combined_feedback = "\n\n".join(analyzer_feedback)
                print(f"\n{'*'*70}")
                print(f"{'RUST ANALYZER FOUND ISSUES:':^70}")
                print(f"{'*'*70}")
                print(combined_feedback)

                # Analyze analyzer feedback
                print(f"\n{'>'*70}")
                print(f"{'ANALYZING RUST ANALYZER FEEDBACK':^70}")
                print(f"{'>'*70}")
                analyzer_prompt = """Analyze this Rust Analyzer feedback and suggest specific file changes.
                Focus on addressing code quality issues, potential bugs, and improvement suggestions.

                For each file that needs changes, provide:
                1. The file_name that needs to be modified
                2. Detailed edit_info explaining what to change and how
                3. A list of rust_dependencies this file depends on (other Rust files needed for context)

                Your response should be a JSON list of objects with the structure shown below.
                If no changes are needed, return an empty list [].

                [
                    {
                        "file_name": "src/main.rs",
                        "edit_info": "Implement suggested fixes for unused imports and variable names",
                        "rust_dependencies": []
                    },
                    ...
                ]
                """
                analyzer_recommendations = analyze_compiler_feedback(combined_feedback, updated_dag, analyzer_prompt)

                if analyzer_recommendations:
                    print(f"\n{'+'*70}")
                    print(f"{f'APPLYING {len(analyzer_recommendations)} CHANGES FROM RUST ANALYZER':^70}")
                    for i, rec in enumerate(analyzer_recommendations, 1):
                        print(f"  {i}. File: {rec['file_name']}")
                        # Show first 100 chars of edit info
                        edit_info = rec['edit_info']
                        if len(edit_info) > 100:
                            edit_info = edit_info[:97] + "..."
                        print(f"     Changes: {edit_info}")
                    print(f"{'+'*70}")

                    updated_dag = apply_feedback_to_rust_project(updated_dag, analyzer_recommendations, output_dir, sorted_files)
                    continue  # Try another analyzer iteration
                else:
                    print(f"{'No actionable recommendations from rust analyzer feedback':^70}")
                    has_analyzer_issues = True
                    break  # Exit analyzer loop if we can't make progress
            else:
                print(f"{'✓ No issues found by rust-analyzer':^70}")
                has_analyzer_issues = False
                break  # Exit analyzer loop if no issues found

        
        # Step 6: Run cargo build (final compilation) 
        max_build_iterations = 5
        build_iteration = 0
        has_build_issues = True

        while has_build_issues and build_iteration < max_build_iterations:
            build_iteration += 1
            print(f"\n{'-'*70}")
            print(f"{'STEP 6: RUNNING CARGO BUILD':^70}")
            print(f"{f'Build iteration {build_iteration}/{max_build_iterations}':^70}")
            print(f"{'Final compilation check':^70}")
            print(f"{'-'*70}")
            build_feedback = run_cargo_build(output_dir)
            
            if build_feedback != "no issues found":
                print(f"\n{'*'*70}")
                print(f"{'CARGO BUILD FOUND ISSUES:':^70}")
                print(f"{'*'*70}")
                # Print a formatted version of the feedback
                print(build_feedback)
                
                # Analyze build feedback
                print(f"\n{'>'*70}")
                print(f"{'ANALYZING CARGO BUILD FEEDBACK':^70}")
                print(f"{'>'*70}")
                build_prompt = """Analyze this Rust cargo build feedback and suggest specific file changes.
                Focus on fixing compilation errors that prevent the project from building.
                
                For each file that needs changes, provide:
                1. The file_name that needs to be modified
                2. Detailed edit_info explaining what to change and how
                3. A list of rust_dependencies this file depends on (other Rust files needed for context)
                
                Pay special attention to:
                - Type errors
                - Missing dependencies
                - Borrow checker violations
                - Lifetime issues
                
                Your response should be a JSON list of objects with the structure shown below.
                If no changes are needed, return an empty list [].
                
                [
                    {
                        "file_name": "src/main.rs",
                        "edit_info": "Fix type mismatch in function call",
                        "rust_dependencies": ["src/lib.rs"]
                    },
                    ...
                ]
                """
                build_recommendations = analyze_compiler_feedback(build_feedback, updated_dag, build_prompt)
                
                if build_recommendations:
                    print(f"\n{'+'*70}")
                    print(f"{f'APPLYING {len(build_recommendations)} CHANGES FROM CARGO BUILD':^70}")
                    for i, rec in enumerate(build_recommendations, 1):
                        print(f"  {i}. File: {rec['file_name']}")
                        # Show first 100 chars of edit info
                        edit_info = rec['edit_info']
                        if len(edit_info) > 100:
                            edit_info = edit_info[:97] + "..."
                        print(f"     Changes: {edit_info}")
                    print(f"{'+'*70}")
                    
                    updated_dag = apply_feedback_to_rust_project(updated_dag, build_recommendations, output_dir, sorted_files)
                    continue  # Try another build iteration
                else:
                    print(f"{'No actionable recommendations from cargo build feedback':^70}")
                    has_build_issues = True
                    break  # Exit build loop if we can't make progress
            else:
                print(f"{'✓ No issues found with cargo build':^70}")
                has_build_issues = False
                break  # Exit build loop if no issues found

        if build_iteration == max_build_iterations and has_build_issues:
            print(f"\n{'!'*70}")
            print(f"{'WARNING: REACHED MAXIMUM BUILD ITERATIONS':^70}")
            print(f"{'Some build issues may remain':^70}")
            print(f"{'!'*70}")
            still_has_issues = True
        else:
            still_has_issues = False
            break  # All checks passed, we can exit the main loop
        # If we reach here, there are no more issues to fix
        still_has_issues = False
        
        # If we've reached the max iterations and still have issues
        if current_iteration == max_iterations:
            print(f"\n{'!'*70}")
            print(f"{'WARNING: REACHED MAXIMUM ITERATIONS':^70}")
            print(f"{'Some issues may remain in the project':^70}")
            print(f"{'!'*70}")
            
            # Run one final cargo build to show remaining issues
            final_feedback = run_cargo_build(output_dir)
            if final_feedback != "no issues found":
                print(f"\n{'-'*70}")
                print(f"{'REMAINING ISSUES:':^70}")
                print(f"{'-'*70}")
                print(final_feedback)
    
    # Summary of feedback process
    print(f"\n{'='*70}")
    print(f"{'FEEDBACK LOOP COMPLETED':^70}")
    print(f"{f'Total iterations: {current_iteration}':^70}")
    status = 'All issues fixed' if not still_has_issues else 'Some issues remain'
    print(f"{f'Status: {status}':^70}")
    print(f"{'='*70}")
    
    return updated_dag
def score_rust_project_errors_and_warnings(output_dir):
    """
    Run cargo checks and score the project based on errors/warnings.
    Returns a tuple of (score from 1-100, compilation_success boolean).
    """
    # Run all cargo checks
    build_output = run_cargo_build(output_dir)
    check_output = run_cargo_check(output_dir) 
    clippy_output = run_cargo_clippy(output_dir)
    audit_output = run_cargo_audit(output_dir)
    bench_output = run_cargo_bench(output_dir)
    test_output = run_cargo_test(output_dir)
    coverage_output = run_cargo_tarpaulin(output_dir)

    # Check compilation success based on build output only
    compilation_prompt = """
    Analyze this cargo build output and determine if compilation was successful.
    Consider it successful if there are NO errors (warnings are ok).
    Return exactly "true" if successful or "false" if there are any errors.
    """
    compilation_result = call_llm(compilation_prompt, str(build_output), "high").strip().lower()
    compilation_success = compilation_result == "true"
    print(f"Compilation success: {compilation_success}")
    # Combine all outputs for scoring
    all_feedback = f"""
    Build Output:
    {build_output}

    Check Output:
    {check_output}

    Clippy Output:
    {clippy_output}

    Audit Output:
    {audit_output}

    Bench Output:
    {bench_output}

    Test Output:
    {test_output}

    Coverage Output:
    {coverage_output}
    """

    # Ask LLM to analyze and score
    scoring_prompt = """
    Analyze this Rust project feedback and provide a score from 1-100 based on:
    - Number and severity of errors (major impact)
    - Number of warnings (moderate impact) 
    - Test coverage and benchmark results (minor impact)
    - Security audit results (moderate impact)

    Where score means:
    75-99 = Minor warnings only
    50-74 = Some errors but mostly working
    25-49 = Major errors affecting functionality
    1-24 = Critical errors, barely compiles

    Return only a number between 1-100.
    """

    result_str = call_llm(scoring_prompt, all_feedback, "high")
    try:
        # Parse the score
        score = int(result_str.strip())
        # Ensure score is between 1-100
        score = min(max(score, 1), 100)
        
        return score, compilation_success
        
    except (ValueError, IndexError):
        return 1, False  # Return minimum score and False if parsing fails

def create_initial_rust_project(repo_path=None, version=None):
    """
    Create an initial Rust project from a C project
    """
    # Import the C repository
    print(f"Importing repository from: {repo_path}")
    c_dag, _ = import_repo(repo_path)
    print(f"Imported DAG with {len(c_dag)} entries")
    
    # Process DAG to remove info key and summarize raw code
    print("Processing DAG to summarize code and prepare for translation...")
    processed_dag_with_rawc = process_dag(c_dag)
    processed_dag_without_rawc = process_dag(c_dag, remove_rawc=True)
    print("DAG processing complete")

    # Convert processed DAG to string directly
    c_dag_str = json.dumps(processed_dag_without_rawc, indent=2)
    print(f"Created DAG string with {len(c_dag_str)} bytes")

    # Prompt to convert C DAG to Rust DAG structure
    print("Converting C DAG to Rust project structure...")
    rust_conversion_prompt = """Analyze this C project DAG and create a corresponding Rust project structure. For each entry:
    1. Convert C file paths to idiomatic Rust file paths (e.g., src/lib.rs, src/main.rs, src/modules/)
    2. Transform C code structure into equivalent Rust module structure
    3. Map C dependencies to Rust dependencies and crates
    4. For each Rust file, provide a comprehensive list of C source files (including headers) that would be needed to generate the Rust implementation
    5. Maintain the same fields as input but adapted for Rust
    6. Ensure proper Rust module hierarchy and visibility

    The output should be a JSON DAG with similar structure but containing:
    - Rust file paths
    - Rust-specific code structure
    - Dependencies between Rust modules
    - c_sources field listing required C source files and headers needed to generate the Rust file
    - Any additional Rust-specific metadata needed

    For the c_sources field per Rust file, include:
    - All .c implementation files needed
    - All .h header files needed
    - Any shared headers that contain needed types/definitions
    - Note any special compilation dependencies

    Keep the existing DAG structure but transform the content for Rust."""

    # Convert to Rust DAG
    print("Calling LLM to create Rust DAG structure...")
    rust_dag_str = call_llm(rust_conversion_prompt, c_dag_str, "high")
    print(f"Received Rust DAG response ({len(rust_dag_str)} bytes)")

    # Parse and save Rust DAG
    print("Parsing Rust DAG...")
    rust_dag = json.loads(rust_dag_str)
    print(f"Parsed Rust DAG with {len(rust_dag)} entries")
    
    
    # Create output directory for generated Rust code
    repo_folder = os.path.basename(repo_path)
    output_dir = os.path.join(os.path.dirname(repo_path), f"{repo_folder}_rust_{version}")
    os.makedirs(output_dir, exist_ok=True)
    
    # Get topological order of Rust files
    print("Performing topological sort of Rust files...")
    sorted_files = topological_sort(rust_dag)
    print(f"Topological sort order: {sorted_files}")
    
    # Generate Rust files in topological order
    print(f"\n{'='*20}\nGenerating Rust files in topological order\n{'='*20}")
    generated_files = {}
    for i, file_path in enumerate(sorted_files):
        print(f"\nProcessing file {i+1}/{len(sorted_files)}: {file_path}")
        generate_rust_file(file_path, rust_dag[file_path], processed_dag_with_rawc, generated_files, output_dir, rust_dag)
    
    print(f"\n{'='*20}")
    print(f"Generated Rust project in {output_dir}/")
    print(f"Generated {len(generated_files)} Rust files")
    
    print("Translation complete!")
    return output_dir, rust_dag, sorted_files
def apply_rust_feedback(output_dir=None, rust_dag=None, sorted_files=None):
    """
    Apply feedback to the Rust project
    """
    # Define output directory (fixed to avoid duplication)
    # Use an absolute path to avoid any confusion
    os.makedirs(output_dir, exist_ok=True)
    print(f"Ensured output directory exists: {output_dir}")
    
    # Process feedback and update the project based on compiler errors
    print("\nTesting the Rust project feedback loop...")
    updated_dag = process_rust_project_feedback(rust_dag, output_dir, sorted_files)
    print("Feedback processing complete!")
    
    return updated_dag
    
def translate_c_to_rust(c_dir_path: str):
    """
    Apply the new approach to C-to-Rust translation
    """
    
    output_dir, rust_dag, sorted_files = create_initial_rust_project(c_dir_path, 1)
    apply_rust_feedback(output_dir, rust_dag, sorted_files)
def translate_c_to_rust_with_passx(c_dir_path: str, x: int):
    # First generate x initial versions
    initial_versions = []
    for version in range(1, x+1):
        output_dir, rust_dag, sorted_files = create_initial_rust_project(c_dir_path, version)
        score, compilation_success = score_rust_project_errors_and_warnings(output_dir)
        initial_versions.append((output_dir, rust_dag, sorted_files, score, compilation_success))
    
    # Find best compiling version
    compiling_versions = [v for v in initial_versions if v[4]]
    if compiling_versions:
        best_version = max(compiling_versions, key=lambda x: x[3])
    else:
        best_version = max(initial_versions, key=lambda x: x[3])
        
    best_output_dir = best_version[0]
    best_rust_dag = best_version[1] 
    best_sorted_files = best_version[2]
    
    # Create x new folders with same content
    new_folders = []
    base_dir = os.path.dirname(best_output_dir)
    base_name = os.path.basename(best_output_dir)
    
    for version in range(1, x+1):
        new_dir = os.path.join(base_dir, f"{base_name}_{version}")
        shutil.copytree(best_output_dir, new_dir)
        new_folders.append(new_dir)
        
    while True:
        # Apply feedback to each folder and score
        folder_scores = []
        for folder in new_folders:
            updated_dag = apply_rust_feedback(folder, best_rust_dag, best_sorted_files)
            score, compilation_success = score_rust_project_errors_and_warnings(folder)
            folder_scores.append((folder, score, compilation_success))
            
        # Check for successful compilation
        compiling_folders = [f for f in folder_scores if f[2]]
        if compiling_folders:
            best_folder = max(compiling_folders, key=lambda x: x[1])
            return best_folder[0]
            
        # No successful compilation, continue with best scoring folder
        best_folder = max(folder_scores, key=lambda x: x[1])
        best_output_dir = best_folder[0]
        
        # Reset folders for next iteration
        new_folders = []
        base_dir = os.path.dirname(best_output_dir)
        base_name = os.path.basename(best_output_dir)
        for version in range(1, x+1):
            new_dir = os.path.join(base_dir, f"{base_name}_{version}")
            shutil.copytree(best_output_dir, new_dir, dirs_exist_ok=True)
            new_folders.append(new_dir)
    

if __name__ == "__main__":
    translate_c_to_rust_with_passx("/Users/uditdasari/projects/codebase-generation/simple_c", 1)