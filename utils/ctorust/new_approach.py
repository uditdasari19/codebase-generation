import json
import os
from models import call_llm
from utils.cbimport.import_content import import_repo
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


def generate_rust_file(rust_file_info, c_dag, generated_files, output_dir, rust_dag):
    """
    Generate a Rust file based on the C code and dependencies.
    
    Args:
        rust_file_info: Information about the Rust file to generate
        c_dag: The C code DAG with raw code
        generated_files: Dict of already generated Rust files
        output_dir: Root directory for output
        rust_dag: The Rust DAG to update with generated code
    """
    rust_file_path = rust_file_info.get('rust_file_path')
    if not rust_file_path:
        print(f"Warning: Missing rust_file_path in {rust_file_info}")
        return
    
    # Skip if the file is not a Rust source file (like README.md or Cargo.toml)
    if not rust_file_path.endswith('.rs') and not rust_file_path == 'Cargo.toml':
        if rust_file_path == 'README.md':
            # Just copy the README
            src_content = None
            for c_file in rust_file_info.get('required_c_files', []):
                if c_file == 'README.md':
                    src_content = get_c_file_content(c_dag, c_file)
                    break
            
            if src_content:
                # Create README.md in the output directory
                output_path = os.path.join(output_dir, rust_file_path)
                os.makedirs(os.path.dirname(output_path), exist_ok=True)
                with open(output_path, 'w') as f:
                    f.write(src_content)
                print(f"Copied {rust_file_path}")
                
                # Add raw content to the Rust DAG
                if rust_file_path in rust_dag:
                    rust_dag[rust_file_path]["raw_rust"] = src_content
        return
    
    # Collect C code from required files
    c_code_sections = []
    for c_file in rust_file_info.get('required_c_files', []):
        content = get_c_file_content(c_dag, c_file)
        if content:
            c_code_sections.append(f"/* {c_file} */\n{content}")
        else:
            print(f"Warning: Could not find content for C file {c_file}")
    
    c_code = "\n\n".join(c_code_sections)
    
    # Collect Rust code from dependencies
    rust_deps_code = []
    for dep in rust_file_info.get('dependencies', []):
        if dep in generated_files:
            rust_deps_code.append(f"/* Dependency: {dep} */\n{generated_files[dep]}")
    
    rust_deps = "\n\n".join(rust_deps_code)
    
    # Build the prompt for O3 Mini
    if rust_file_path == 'Cargo.toml':
        prompt = """Create a very basic Cargo.toml file without any dependencies.
        It should have a name, version, and edition."""
        
        rust_code = call_llm(prompt, "", "high")
    else:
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
        
        rust_code = call_llm(prompt, "", "high")
    
    # Create the directory if it doesn't exist
    output_path = os.path.join(output_dir, rust_file_path)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    # Write the Rust code to file
    with open(output_path, 'w') as f:
        f.write(rust_code)
    
    print(f"Generated {rust_file_path}")
    
    # Store the generated code for dependencies
    generated_files[rust_file_path] = rust_code
    
    # Add raw content to the Rust DAG
    if rust_file_path in rust_dag:
        rust_dag[rust_file_path]["raw_rust"] = rust_code
    
    return rust_code


def main_new_approach():
    # Import the C repository
    repo_path = input("Enter the path to the C repository: ")
    c_dag, _ = import_repo(repo_path)
    
    # Process DAG to remove info key and summarize raw code
    processed_dag_with_rawc = process_dag(c_dag)
    processed_dag_without_rawc = process_dag(c_dag, remove_rawc=True)

    # Write processed DAG to JSON file
    with open("dag.json", "w") as f:
        json.dump(processed_dag_without_rawc, f, indent=2)
    print("Wrote processed DAG to dag.json")
    
    # Read the processed DAG back
    with open("dag.json", "r") as f:
        c_dag_str = f.read()

    # Prompt to convert C DAG to Rust DAG structure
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
    - Complete list of required C source files and headers needed to generate each Rust file
    - Any additional Rust-specific metadata needed

    For the C files list per Rust file, include:
    - All .c implementation files needed
    - All .h header files needed
    - Any shared headers that contain needed types/definitions
    - Note any special compilation dependencies

    Keep the existing DAG structure but transform the content for Rust."""

    # Convert to Rust DAG
    rust_dag_str = call_llm(rust_conversion_prompt, c_dag_str, "high")

    # Parse and save Rust DAG
    rust_dag = json.loads(rust_dag_str)
    with open("rust_dag.json", "w") as f:
        json.dump(rust_dag, f, indent=2)
    print("Wrote Rust DAG structure to rust_dag.json")
    
    # Create output directory for generated Rust code
    output_dir = "generated_rust"
    os.makedirs(output_dir, exist_ok=True)
    
    # Get topological order of Rust files
    sorted_files = topological_sort(rust_dag)
    print(f"Topological sort order: {sorted_files}")
    
    # Generate Rust files in topological order
    generated_files = {}
    for file_path in sorted_files:
        generate_rust_file(rust_dag[file_path], processed_dag_with_rawc, generated_files, output_dir, rust_dag)
    
    print(f"Generated Rust project in {output_dir}/")
    
    # Write the complete DAG with raw Rust code
    with open("complete_dag.json", "w") as f:
        json.dump(rust_dag, f, indent=2)
    print("Wrote complete DAG with raw Rust code to complete_dag.json")
