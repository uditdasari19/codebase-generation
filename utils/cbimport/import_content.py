from utils.cbimport.filetyping import should_ignore_file
from utils.cbimport.structuring import build_codebase_structure
from typing import Dict, Any, List
import os
import tempfile
import shutil
import git
from models import call_llm
from utils.cbimport.get_content import read_file_content
from utils.cbimport.structuring import analyze_files_concurrently

def import_repo(repo_url: str, local_path: str = None, file_path: str = None, decisive_mode: bool = False) -> tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Import a repository from a URL or local path and analyze it.
    
    Args:
        repo_url: URL of the repository or path to local repository
        local_path: Optional local path to clone the repository to
        file_path: Optional file path to analyze
        decisive_mode: If True, automatically generates descriptions for all empty folders without prompting
    Returns:
        tuple: (DAG dictionary, Codebase structure dictionary)
    """
    # Create temporary directory if local_path not provided
    if local_path is None:
        temp_dir = tempfile.mkdtemp()
        local_path = temp_dir
    else:
        temp_dir = None
    
    try:
        # Clone repository if it's a URL
        if repo_url.startswith(('http://', 'https://', 'git://')):
            git.Repo.clone_from(repo_url, local_path)
        else:
            # If it's a local path, verify it exists
            if not os.path.exists(repo_url):
                raise ValueError(f"Local repository path {repo_url} does not exist")
            local_path = repo_url
        
        # Collect all files and track all directories
        all_files = set()
        all_directories = set()
        files_to_analyze = []

        # If file_path is provided, analyze the file and return the DAG and codebase structure
        if file_path:
            # Get the relative file path
            relative_file_path = os.path.relpath(file_path, local_path)

            # Skip ignored files before attempting to read them
            if not should_ignore_file(relative_file_path):
                all_files.add(relative_file_path)
                files_to_analyze.append((relative_file_path, read_file_content(file_path), local_path))

            # Analyze the file
            dag = analyze_files_concurrently(files_to_analyze, all_files)
            
            # Build the codebase structure
            codebase_structure = build_codebase_structure(
                dag, 
                empty_folders={}, 
                folder_only_folders={}
            )

            return dag, codebase_structure
        
        
        # If file_path is not provided, analyze all files
        
        # First pass: collect all files and directories
        for root, dirs, files in os.walk(local_path):
            # Skip .git directory and other hidden directories
            if '.git' in root or any(part.startswith('.') for part in root.split(os.sep)):
                continue
            
            # Add non-hidden directories to our tracking
            for dir_name in dirs:
                if not dir_name.startswith('.'):
                    dir_path = os.path.join(root, dir_name)
                    relative_dir_path = os.path.relpath(dir_path, local_path)
                    all_directories.add(relative_dir_path)
                    
            for file in files:
                # Skip hidden files
                if file.startswith('.'):
                    continue
                    
                full_path = os.path.join(root, file)
                relative_path = os.path.relpath(full_path, local_path)
                
                # Skip ignored files before attempting to read them
                if should_ignore_file(relative_path):
                    continue
                
                all_files.add(relative_path)
                
                # Read file content only for non-ignored files
                content = read_file_content(full_path)
                files_to_analyze.append((relative_path, content, local_path))
        
        # Identify directories containing files
        dirs_with_files = set()
        for file_path in all_files:
            dir_path = os.path.dirname(file_path)
            while dir_path:
                dirs_with_files.add(dir_path)
                dir_path = os.path.dirname(dir_path)
        
        # Identify completely empty directories (no files or subdirectories)
        empty_directories = set()
        for dir_path in all_directories:
            # Check if this directory contains any files
            has_files = any(file_path.startswith(dir_path + os.sep) for file_path in all_files)
            # Check if this directory contains any subdirectories
            has_subdirs = any(subdir_path != dir_path and subdir_path.startswith(dir_path + os.sep) for subdir_path in all_directories)
            
            if not has_files and not has_subdirs:
                empty_directories.add(dir_path)
        
        # Identify directories that contain only other directories (no files directly)
        dirs_with_only_dirs = set()
        for dir_path in all_directories - empty_directories:
            # Check if this directory doesn't contain any files directly but has subdirectories
            has_files = any(os.path.dirname(file_path) == dir_path for file_path in all_files)
            has_subdirs = any(subdir_path != dir_path and os.path.dirname(subdir_path) == dir_path for subdir_path in all_directories)
            
            if not has_files and has_subdirs:
                dirs_with_only_dirs.add(dir_path)
        
        # Generate folder structure summary for context
        folder_structure_summary = f"Files found: {len(all_files)}\nDirectories found: {len(all_directories)}\n"
        folder_structure_summary += f"Empty folders: {', '.join(empty_directories) if empty_directories else 'None'}\n"
        folder_structure_summary += f"Folders containing only other folders: {', '.join(dirs_with_only_dirs) if dirs_with_only_dirs else 'None'}\n"
        
        # Add more details about directory hierarchy for better context
        if all_directories:
            folder_structure_summary += "\nDirectory structure:\n"
            # Sort directories by depth (shortest paths first)
            sorted_dirs = sorted(all_directories, key=lambda x: len(x.split('/')))
            for dir_path in sorted_dirs[:20]:  # Limit to 20 directories to avoid overwhelming output
                level = dir_path.count('/') + 1
                indent = '  ' * level
                folder_structure_summary += f"{indent}- {dir_path}\n"
            if len(sorted_dirs) > 20:
                folder_structure_summary += "  ... and more directories\n"
                
        
        
        # Ask the user for descriptions of empty folders and folders with only other folders
        empty_folder_descriptions = gather_empty_folder_descriptions(list(empty_directories), folder_structure_summary, decisive_mode=decisive_mode)
        
        folder_only_descriptions = gather_folder_only_descriptions(list(dirs_with_only_dirs), folder_structure_summary)
        
        # Analyze all files concurrently
        dag = analyze_files_concurrently(files_to_analyze, all_files)
        
        # Build codebase structure
        codebase_structure = build_codebase_structure(
            dag, 
            empty_folders=empty_folder_descriptions, 
            folder_only_folders=folder_only_descriptions
        )

        
        
        return dag, codebase_structure
        
    finally:
        # Clean up temporary directory if we created one
        if temp_dir:
            shutil.rmtree(temp_dir)

def generate_folder_description(folder_path: str, folder_type: str, folder_structure_summary: str) -> str:
    """
    Uses the model to generate a description for a folder based on its context in the codebase.
    
    Args:
        folder_path: Path to the folder
        folder_type: Type of the folder ("empty" or "folder_only")
        folder_structure_summary: Summary of the folder structure for context
        
    Returns:
        Generated description for the folder
    """
    developer_prompt = f"""
    You are a senior software architect tasked with inferring the purpose of a {folder_type} folder in a codebase.
    
    TASK CONTEXT:
    You need to generate a clear, accurate description of the purpose of a {folder_type} folder in a software project.
    The user who is analyzing this codebase has indicated they are uncertain about the folder's purpose,
    so you must use your expertise to provide the most likely explanation based on available evidence.
    
    INPUT INFORMATION:
    1. Folder path: The relative path of the folder within the codebase
    2. Folder type: Whether it's an "empty" folder or a "folder_only" folder (containing only other folders)
    3. Codebase structure summary: A high-level overview of the project's directory structure
    
    ANALYSIS APPROACH:
    
    1. Primary indicators:
       - Folder name: Look for standard naming conventions (e.g., "dist", "public", "logs", "data")
       - Path location: Consider the folder's position in the hierarchy
       - Adjacent folders: Examine relationship with sibling directories
       - Parent/child relationships: Consider what containing/contained folders suggest
       
    2. Pattern recognition:
       - Match against common software architecture patterns
       - Consider standard practices in modern development
       - Look for language/framework-specific conventions
       - Identify domain-specific organizational structures
    
    3. Contextual clues:
       - File types and purpose indicators in nearby directories
       - Overall codebase organization style (modular, monolithic, etc.)
       - Potential relationship to any identified frameworks or libraries
    
    RESPONSE GUIDELINES:
    
    For {folder_type == "empty" and "EMPTY FOLDERS" or "FOLDERS CONTAINING ONLY OTHER FOLDERS"}:
    
    {folder_type == "empty" and '''
    - Be specific about what content would likely be stored here during operation
    - Explain if the folder is required by frameworks/tools at runtime
    - Consider if it's for user-generated content, logs, or cache
    - Note if the folder follows conventions for specific frameworks/languages
    ''' or '''
    - Identify if it represents a logical grouping of functionality
    - Consider if it follows modular architecture patterns
    - Assess if it's related to separation of concerns or domain grouping
    - Determine if it's a standard organizational pattern in the tech stack
    '''}
    
    Your description must:
    1. Be concise yet informative (1-3 sentences)
    2. State the purpose with reasonable confidence but avoid absolute certainty
    3. Be technically precise using appropriate terminology
    4. Focus on what the folder is FOR, not just what it contains
    5. Avoid being overly generic - provide specific insights
    
    DESCRIPTION FORMAT:
    - Start with "This folder..." or similar direct phrasing
    - Use present tense to describe the folder's purpose
    - Include technical specifics when evident
    - Mention both functional purpose AND organizational role when possible
    """
    
    user_prompt = f"""
    Folder path: {folder_path}
    Folder type: {folder_type}
    
    Codebase folder structure summary:
    {folder_structure_summary}
    """
    
    description = call_llm(
        developer_prompt=developer_prompt,
        user_prompt=user_prompt,
        reasoning_effort="medium"
    ).strip()
    
    return description

def detect_uncertainty(response: str) -> bool:
    """
    Uses the model to detect if a user's response indicates uncertainty or lack of knowledge.
    
    Args:
        response: The user's response to analyze
        
    Returns:
        True if the response indicates uncertainty, False otherwise
    """
    developer_prompt = """
    You are an expert linguistic analyst tasked with identifying expressions of uncertainty or lack of knowledge in user responses.
    
    CONTEXT:
    The user has been asked about the purpose of a folder in a software codebase. Your job is to determine if their response
    indicates uncertainty, lack of knowledge, or a tentative guess rather than a confident assertion.
    
    INDICATORS OF UNCERTAINTY (should result in "Y"):
    
    1. Direct expressions of not knowing:
       - "I don't know", "No idea", "Not sure", "Don't have a clue"
       - "I'm unfamiliar with this", "Can't tell", "Hard to say"
       
    2. Hedging language:
       - "Maybe", "Perhaps", "Possibly", "Probably", "Likely", "I think", "I guess"
       - "It seems like", "It could be", "It might be", "It appears to be"
       - Use of qualifiers: "somewhat", "kind of", "sort of"
       
    3. Speculative questions:
       - "Would this be for X?", "Is this where Y happens?"
       - "Could it be for storing Z?", "What would this typically contain?"
       
    4. Expressions of low confidence:
       - "I'm not confident, but..."
       - "Just guessing, but..."
       - "Taking a wild guess..."
       - "I'm not 100% certain..."
       
    5. Admissions of confusion:
       - "I'm confused about this one"
       - "It's not clear to me"
       - "I'm not familiar with this pattern"
       
    6. Deferring to others:
       - "You might know better than me"
       - "The developers would know"
       
    7. Multiple competing hypotheses:
       - "It could be for X or maybe for Y"
       - "Either it's for A or perhaps B"
    
    INDICATORS OF CERTAINTY (should result in "N"):
    
    1. Direct, unqualified statements:
       - "This folder is for X"
       - "It stores Y"
       - "The purpose is to Z"
       
    2. Detailed technical explanations without hedging:
       - Specific explanations of functionality without uncertainty markers
       - References to software patterns with confidence
       
    3. Authoritative language:
       - "This is definitely for..."
       - "The folder serves as..."
       - "It's used to..."
    
    EXAMPLES:
    
    Uncertain (should output "Y"):
    - "I'm not entirely sure, but it might be for storing temporary files."
    - "Perhaps this is where cache files go? Not 100% certain though."
    - "I don't really know what this folder would be used for."
    - "It's hard to say without more context, but maybe it's for configuration?"
    
    Certain (should output "N"):
    - "This folder stores log files generated during application runtime."
    - "The uploads folder is designated for user-uploaded content."
    - "This directory contains environment-specific configuration settings."
    - "The dist folder holds compiled assets ready for deployment."
    
    OUTPUT FORMAT:
    Respond ONLY with:
    - "Y" if the response indicates uncertainty or lack of knowledge
    - "N" if the response expresses a definite purpose with apparent confidence
    """
    
    uncertainty_check = call_llm(
        developer_prompt=developer_prompt,
        user_prompt=response,
        reasoning_effort="low"
    ).strip()
    
    return uncertainty_check == "Y"

def gather_empty_folder_descriptions(empty_folders: List[str], folder_structure_summary: str = "", decisive_mode: bool = False) -> Dict[str, str]:
    """
    Interacts with the user to gather descriptions for empty folders.
    
    Args:
        empty_folders: List of empty folder paths
        folder_structure_summary: Summary of the folder structure for context
        decisive_mode: If True, automatically generates descriptions for all folders without prompting
        
    Returns:
        Dictionary mapping folder paths to their descriptions
    """
    if not empty_folders:
        return {}
    descriptions = {}
    # If in decisive mode, automatically generate descriptions for all folders
    if decisive_mode:
        print(f"\nAutomatically generating descriptions for {len(empty_folders)} empty folder(s)...")
        
        for folder in empty_folders:
            descriptions[folder] = generate_folder_description(folder, "empty", folder_structure_summary)
            print(f"Empty folder '{folder}' will be described as: {descriptions[folder]}")
            
        return descriptions    
        
    default_empty_folder_to_description_map = {
        "wireframe_output": "This folder appears to be a placeholder for runtime-generated wireframe artifacts (such as rendered diagrams or layout exports) that are produced by the system during execution or documentation processes. Its existence aligns with the common practice of pre-creating output directories to ensure that tools or scripts can reliably write files without having to create the directory on the fly.I'll describe this folder as: This folder appears to be a placeholder for runtime-generated wireframe artifacts (such as rendered diagrams or layout exports) that are produced by the system during execution or documentation processes. Its existence aligns with the common practice of pre-creating output directories to ensure that tools or scripts can reliably write files without having to create the directory on the fly.",
        "embeddings": "This folder is designated to store embedding data—typically, vector representations generated through natural language processing or machine learning workflows. Although it is currently empty, it likely serves as a persistent storage location for embedding outputs that can be loaded and reused during runtime or subsequent processing, aligning with common data management practices in similar projects.I'll describe this folder as: This folder is designated to store embedding data—typically, vector representations generated through natural language processing or machine learning workflows. Although it is currently empty, it likely serves as a persistent storage location for embedding outputs that can be loaded and reused during runtime or subsequent processing, aligning with common data management practices in similar projects.",
        "timemachine_logs": "This folder is intended to serve as the repository for runtime log files generated by the timemachine component, likely capturing events, state changes, or errors during its operation. Its current emptiness suggests that either the logging functionality has not yet been activated or no events have necessitated log generation, but its presence indicates that the developers planned for this component to maintain a historical record of its activities.I'll describe this folder as: This folder is intended to serve as the repository for runtime log files generated by the timemachine component, likely capturing events, state changes, or errors during its operation. Its current emptiness suggests that either the logging functionality has not yet been activated or no events have necessitated log generation, but its presence indicates that the developers planned for this component to maintain a historical record of its activities.",
        "watcher_logs": "This folder is designated for storing runtime logs generated by a watcher component—likely a file monitor or background process that tracks changes or events within the application environment. Although currently empty, it serves as the intended repository for diagnostic log files, ensuring that any events or errors captured during operation have a dedicated location.I'll describe this folder as: This folder is designated for storing runtime logs generated by a watcher component—likely a file monitor or background process that tracks changes or events within the application environment. Although currently empty, it serves as the intended repository for diagnostic log files, ensuring that any events or errors captured during operation have a dedicated location.",
        "src/__pycache__": "This folder is designed to store Python bytecode files (*.pyc) generated by the interpreter for optimized module loading. Although it is currently empty, it typically receives compiled files at runtime, serving as an internal cache for speeding up subsequent executions of the Python modules in the src directory.I'll describe this folder as: This folder is designed to store Python bytecode files (*.pyc) generated by the interpreter for optimized module loading. Although it is currently empty, it typically receives compiled files at runtime, serving as an internal cache for speeding up subsequent executions of the Python modules in the src directory.",
    }
        
    

    
    # First, check if any folders are in the default map
    folders_to_ask_about = []
    for folder in empty_folders:
        if folder in default_empty_folder_to_description_map:
            descriptions[folder] = default_empty_folder_to_description_map[folder]
        else:
            folders_to_ask_about.append(folder)
    
    # If all folders were in the default map, return early
    if not folders_to_ask_about:
        return descriptions
    
    # Create a prompt for the user
    if len(folders_to_ask_about) == 1:
        intro_text = "I found an empty folder in the codebase that requires a description to properly document its purpose."
    else:
        intro_text = f"I found {len(folders_to_ask_about)} empty folders in the codebase that require descriptions to properly document their purposes."
    
    print(f"\n{intro_text}")
    
    # Ask about each empty folder that's not in the default map
    for folder in folders_to_ask_about:
        answered = False
        attempt_count = 0
        
        while not answered:
            # After first attempt, give the option to figure it out
            if attempt_count > 0:
                print(f"\nDo you want to provide another description for the empty folder '{folder}' or let me figure it out?")
                print("Type 'F' for me to figure it out or 'R' to reanswer: ", end="")
                decision = input().strip().upper()
                
                if decision == "F":
                    # Have the model generate a description
                    descriptions[folder] = generate_folder_description(folder, "empty", folder_structure_summary)
                    print(f"I'll describe this folder as: {descriptions[folder]}")
                    answered = True
                    continue
                elif decision != "R":
                    print("Invalid option. Please type 'F' or 'R'.")
                    continue
            
            # Ask for description
            prompt = f"\nWhat is the purpose of the empty folder '{folder}'?"
            print(f"{prompt} (or type 'IDK' if you don't know and want me to figure it out): ", end="")
            response = input().strip()
            attempt_count += 1
            
            # Check if user wants model to figure it out
            if response.upper() == "IDK":
                descriptions[folder] = generate_folder_description(folder, "empty", folder_structure_summary)
                print(f"I'll describe this folder as: {descriptions[folder]}")
                answered = True
                continue
            
            # Check if the response is sufficient
            if response:
                developer_prompt = """
                    You are an evaluator analyzing whether a user's response adequately describes an empty folder's purpose in a software codebase.

                    CONTEXT:
                    The user has been asked to explain the purpose of an empty folder (containing no files or subfolders).
                    Empty folders in codebases typically serve specific purposes that should be documented.

                    EVALUATION CRITERIA:
                    A good empty folder description should try to:
                    1. Suggest a possible reason why the empty folder exists
                    2. Mention what might go in this folder
                    3. Consider when the folder might get populated
                    4. Note if the folder seems important to the application

                    RESPONSE CATEGORIES:

                    VALID RESPONSES (Output "Y"):
                    - Any reasonable technical explanation
                    - Brief but sensible guesses about the folder's purpose
                    - Simple descriptions that show basic understanding
                    - Any response showing uncertainty or asking questions
                    - Responses that offer multiple possibilities
                    - Brief answers that still provide some insight

                    INVALID RESPONSES (Output "N"):
                    - Responses that simply state "it's empty" without any attempt at explanation
                    - Responses that immediately suggest deleting the folder without consideration
                    - Single-word responses that provide no value

                    EXAMPLES:

                    For an empty folder "logs/":
                    - VALID: "For storing logs"
                    - VALID: "Not sure exactly"
                    - VALID: "Maybe for application logs?"

                    For an empty folder "uploads/":
                    - VALID: "Probably for uploads"
                    - VALID: "For files that users upload"
                    - INVALID: "Delete it"

                    Output only "Y" or "N" with no additional text.
                """
                
                validation = call_llm(
                    developer_prompt=developer_prompt,
                    user_prompt=response,
                    reasoning_effort="medium"
                ).strip()
                
                if validation == "Y":
                    # Check if the response indicates uncertainty using the model
                    if detect_uncertainty(response):
                        # User is uncertain, have the model generate a description
                        descriptions[folder] = generate_folder_description(folder, "empty", folder_structure_summary)
                        print(f"I'll describe this folder as: {descriptions[folder]}")
                    else:
                        # User provided a clear description
                        descriptions[folder] = response
                    
                    answered = True
                else:
                    print("Could you provide a more detailed explanation of what this folder is used for?")
            else:
                print("A description is required to properly document the purpose of this empty folder.")
    
    return descriptions

def gather_folder_only_descriptions(folder_only_paths: List[str], folder_structure_summary: str) -> Dict[str, str]:
    """
    Interacts with the user to gather descriptions for folders that only contain other folders.
    
    Args:
        folder_only_paths: List of paths to folders that only contain other folders
        folder_structure_summary: Summary of the folder structure for context
        
    Returns:
        Dictionary mapping folder paths to their descriptions
    """
    if not folder_only_paths:
        return {}
        
    descriptions = {}
    
    # Create a prompt for the user
    if len(folder_only_paths) == 1:
        intro_text = "I found a folder in the codebase that contains only other folders (no files directly). It would be helpful to document its purpose."
    else:
        intro_text = f"I found {len(folder_only_paths)} folders in the codebase that contain only other folders. It would be helpful to document their purposes."
    
    print(f"\n{intro_text}")
    print("Here's the folder structure for context:")
    print(folder_structure_summary)
    
    # Ask about each folder
    for folder in folder_only_paths:
        answered = False
        attempt_count = 0
        
        while not answered:
            # After first attempt, give the option to figure it out
            if attempt_count > 0:
                print(f"\nDo you want to provide another description for the folder '{folder}' or let me figure it out?")
                print("Type 'F' for me to figure it out or 'R' to reanswer: ", end="")
                decision = input().strip().upper()
                
                if decision == "F":
                    # Have the model generate a description
                    descriptions[folder] = generate_folder_description(folder, "folder_only", folder_structure_summary)
                    print(f"I'll describe this folder as: {descriptions[folder]}")
                    answered = True
                    continue
                elif decision != "R":
                    print("Invalid option. Please type 'F' or 'R'.")
                    continue
            
            # Ask for description
            prompt = f"\nWhat is the purpose of the folder '{folder}' that contains only other folders?"
            print(f"{prompt} (or type 'IDK' if you don't know and want me to figure it out): ", end="")
            response = input().strip()
            attempt_count += 1
            
            # Check if user wants model to figure it out
            if response.upper() == "IDK":
                descriptions[folder] = generate_folder_description(folder, "folder_only", folder_structure_summary)
                print(f"I'll describe this folder as: {descriptions[folder]}")
                answered = True
                continue
            
            # Check if the response is sufficient
            if response:
                developer_prompt = """
                You are an expert evaluator analyzing whether a user's response adequately describes a folder's purpose in a software codebase.
                
                CONTEXT:
                The user has been asked to explain the purpose of a folder that contains only other folders (no direct files).
                This information will be used to document the codebase structure for better understanding and maintenance.
                
                EVALUATION CRITERIA:
                A high-quality folder description should:
                1. Clearly explain the organizational role or purpose of the folder in the codebase architecture
                2. Indicate what kind of content/functionality the subfolders likely contain or represent
                3. Provide context on why this folder exists as a separate organizational unit
                4. Be specific enough to distinguish this folder's purpose from other folders
                
                RESPONSE CATEGORIES:
                
                VALID RESPONSES (Output "Y"):
                - Informative descriptions that clearly explain the folder's organizational purpose
                - Responses that identify specific technical roles (e.g., "Contains different environment configurations")
                - Responses that explain the folder's relationship to software architecture (e.g., "Groups related feature modules")
                - Responses that show understanding of common software patterns (e.g., "Separates business logic from presentation layer")
                - ANY indication that the user doesn't know or is uncertain (e.g., "I'm not sure", "Could be for X?", "Not familiar with this")
                
                INVALID RESPONSES (Output "N"):
                - Extremely vague descriptions that could apply to any folder (e.g., "It's for organization")
                - Responses that only restate that it contains folders without explaining why
                - Clearly incorrect assessments based on standard software practices
                - Single word or extremely short responses that lack explanation
                - Responses that contradict the folder's structure (e.g., claiming it stores data files when it only contains folders)
                
                EXAMPLES:
                
                For a folder "src/components/":
                - VALID: "Contains reusable UI components organized by functionality"
                - VALID: "I think it might be for React components but I'm not certain"
                - INVALID: "It's a folder for components"
                
                For a folder "config/environments/":
                - VALID: "Stores configuration files for different deployment environments like production, staging, development"
                - VALID: "Not sure exactly, but probably contains different environment settings"
                - INVALID: "It's for configuration"
                
                IMPORTANT: If the user indicates ANY uncertainty or lack of knowledge, this is considered VALID (Y).
                The system will automatically generate an appropriate description in this case.
                
                Output only "Y" or "N" with no additional text.
                """
                
                validation = call_llm(
                    developer_prompt=developer_prompt,
                    user_prompt=response,
                    reasoning_effort="low"
                ).strip()
                
                if validation == "Y":
                    # Check if the response indicates uncertainty using the model
                    if detect_uncertainty(response):
                        # User is uncertain, have the model generate a description
                        descriptions[folder] = generate_folder_description(folder, "folder_only", folder_structure_summary)
                        print(f"I'll describe this folder as: {descriptions[folder]}")
                    else:
                        # User provided a clear description
                        descriptions[folder] = response
                    
                    answered = True
                else:
                    print("Could you provide a more detailed explanation of what this folder is used for?")
            else:
                print("A description is helpful to properly document the purpose of this folder.")
    
    return descriptions