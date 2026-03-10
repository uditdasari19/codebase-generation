from typing import Dict, List
import subprocess
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from ast_hopping_impl.executor.agent.executor_agent import execute_instruction
from ast_hopping_impl.globals.hoptree import set_hoptree
from ast_hopping_impl.hoptree_utils.build_hoptree import build_hoptree_from_directory
from models import call_llm
import ast_hopping_impl.globals.hoptree as hoptree_globals

def create_worktrees_for_subtasks(import_path: str, subtasks: List[str]) -> List[str]:
    """
    Create git worktrees for each subtask.
    
    Args:
        import_path: The path to the main repository
        subtasks: List of subtasks to create worktrees for
        
    Returns:
        List of worktree paths created
    """
    worktree_paths = []
    
    # Ensure we're in the main repository directory
    if not os.path.exists(os.path.join(import_path, '.git')):
        raise ValueError(f"Not a git repository: {import_path}")
    
    # Create worktrees for each subtask
    for i, subtask in enumerate(subtasks):
        # Create a descriptive worktree name based on the subtask
        # Clean the subtask description to make it suitable for a directory name
        worktree_name = f"subtask-{i+1}"
        
        # Create the worktree path at the same level as the main repo
        main_repo_dir = os.path.dirname(import_path)
        worktree_path = os.path.join(main_repo_dir, f"worktree-{worktree_name}")
        
        try:
            # Create a branch name for this worktree
            branch_name = f"subtask-{i+1}-branch"
            
            # Create the worktree with a new branch
            result = subprocess.run(
                ['git', 'worktree', 'add', '-b', branch_name, worktree_path, 'HEAD'],
                cwd=import_path,
                capture_output=True,
                text=True,
                check=True
            )
            
            print(f"Created worktree for subtask {i+1}: {worktree_path}")
            print(f"Subtask: {subtask}")
            worktree_paths.append(worktree_path)
            
        except subprocess.CalledProcessError as e:
            print(f"Error creating worktree for subtask {i+1}: {e}")
            print(f"stdout: {e.stdout}")
            print(f"stderr: {e.stderr}")
            raise
    
    return worktree_paths

def execute_subtask_in_worktree(subtask: str, worktree_path: str, subtask_id: int) -> None:
    """
    Execute a subtask in a specific worktree.
    
    Args:
        subtask: The subtask description to execute
        worktree_path: The path to the worktree
        subtask_id: The ID of the subtask for logging
    """
    print(f"Executing subtask {subtask_id} in worktree: {worktree_path}")
    
    # Method 1: Execute git commands in the worktree
    try:
        # Check the current branch in the worktree
        result = subprocess.run(
            ['git', 'branch', '--show-current'],
            cwd=worktree_path,
            capture_output=True,
            text=True,
            check=True
        )
        current_branch = result.stdout.strip()
        print(f"Current branch in worktree: {current_branch}")
        
        # Method 2: Execute the instruction using the worktree path
        # You can modify execute_instruction to accept a worktree_path parameter
        # execute_instruction(subtask, worktree_path=worktree_path)
        
        # Method 3: Run any command in the worktree context
        # For example, you could run file operations, build commands, etc.
        print(f"Ready to execute: {subtask}")

        # 1. Build HopTree and set in globals
        print("Building HopTree...")
        hoptree = build_hoptree_from_directory(worktree_path)  # Assuming we're in the project root
        hoptree_globals.set_hoptree(hoptree, worktree_path)
        print("HopTree built and set in globals")
        
        execute_instruction(subtask, worktree_path=worktree_path)
        
        # Commit all changes in the worktree
        commit_changes_in_worktree(worktree_path, subtask_id)
        
    except subprocess.CalledProcessError as e:
        print(f"Error executing subtask {subtask_id}: {e}")
        print(f"stdout: {e.stdout}")
        print(f"stderr: {e.stderr}")

def commit_changes_in_worktree(worktree_path: str, subtask_id: int) -> None:
    """
    Commit all changes in the worktree.
    
    Args:
        worktree_path: The path to the worktree
        subtask_id: The ID of the subtask for logging
    """
    try:
        # Check if there are any changes to commit
        result = subprocess.run(
            ['git', 'status', '--porcelain'],
            cwd=worktree_path,
            capture_output=True,
            text=True
        )
        
        if result.stdout.strip():
            # There are changes to commit
            print(f"Committing changes in worktree for subtask {subtask_id}...")
            
            # Add all changes
            subprocess.run(
                ['git', 'add', '.'],
                cwd=worktree_path,
                check=True
            )
            
            # Commit with descriptive message
            commit_message = f"Complete subtask {subtask_id} changes"
            subprocess.run(
                ['git', 'commit', '-m', commit_message],
                cwd=worktree_path,
                check=True
            )
            
            print(f"✓ Committed changes for subtask {subtask_id}")
        else:
            print(f"No changes to commit for subtask {subtask_id}")
            
    except subprocess.CalledProcessError as e:
        print(f"Error committing changes for subtask {subtask_id}: {e}")
        print(f"stdout: {e.stdout}")
        print(f"stderr: {e.stderr}")

def handle_merge_conflict(main_repo_path: str, branch_name: str, worktree_num: int, subtasks: List[str]) -> None:
    """
    Handle merge conflicts by using LLM to resolve them based on subtask information.
    
    Args:
        main_repo_path: Path to main repository
        branch_name: Name of the branch being merged
        worktree_num: Number of the worktree for logging
        subtasks: List of subtasks for context
    """
    print(f"⚠ Conflict detected in {branch_name}")
    
    # Get conflicted files
    result = subprocess.run(
        ['git', 'status', '--porcelain'],
        cwd=main_repo_path,
        capture_output=True,
        text=True
    )
    
    conflicted_files = []
    for line in result.stdout.split('\n'):
        if line.startswith('UU'):  # Both modified
            file_path = line[3:]
            conflicted_files.append(file_path)
    
    print(f"Conflicted files: {conflicted_files}")
    
    # Resolve each conflicted file using LLM
    for file_path in conflicted_files:
        full_path = os.path.join(main_repo_path, file_path)
        if os.path.exists(full_path):
            print(f"\n=== RESOLVING CONFLICT IN FILE: {file_path} ===")
            
            try:
                with open(full_path, 'r') as f:
                    conflicted_content = f.read()
                
                # Use LLM to resolve the conflict
                resolved_content = resolve_conflict_with_llm(
                    file_path, 
                    conflicted_content, 
                    subtasks[worktree_num-1]
                )
                
                # Write the resolved content back to the file
                with open(full_path, 'w') as f:
                    f.write(resolved_content)
                
                # Stage the resolved file
                subprocess.run(
                    ['git', 'add', file_path],
                    cwd=main_repo_path,
                    check=True
                )
                
                print(f"✓ Resolved conflict in {file_path}")
                
            except Exception as e:
                print(f"Error resolving conflict in {file_path}: {e}")
    
    # Complete the merge
    try:
        subprocess.run(
            ['git', 'commit', '-m', f'Resolve merge conflicts for {branch_name}'],
            cwd=main_repo_path,
            check=True
        )
        print(f"✓ Completed merge for {branch_name}")
    except subprocess.CalledProcessError as e:
        print(f"Error completing merge for {branch_name}: {e}")

def resolve_conflict_with_llm(file_path: str, conflicted_content: str, subtask: str) -> str:
    """
    Use LLM to resolve merge conflicts based on subtask information.
    
    Args:
        file_path: Path to the conflicted file
        conflicted_content: Content with conflict markers
        subtask: The subtask that was performed
        
    Returns:
        Resolved file content without conflict markers
    """
    dev_prompt = """
    You are an expert at resolving Git merge conflicts. You will be given a file with merge conflict markers and information about what changes were made in a separate branch.
    
    Your task is to resolve the merge conflicts by combining the changes in a reasonable way. Here's how to handle the conflict markers:
    
    - <<<<<<< HEAD: marks the beginning of the main branch content
    - =======: marks the separator between main branch and the other branch
    - >>>>>>> branch-name: marks the end of the other branch content
    
    Instructions:
    1. Look at the subtask description to understand what changes were intended
    2. Combine the changes from both branches in a logical way
    3. Remove all conflict markers (<<<<<<< HEAD, =======, >>>>>>> branch-name)
    4. Return the complete resolved file content
    5. Do NOT add any explanations or comments - just return the clean file content
    
    Important: The subtask was performed in a separate branch and now we're merging it back. Make sure to preserve the intended changes from the subtask while resolving any conflicts with the main branch.
    """
    
    user_prompt = f"""
    File: {file_path}
    Subtask performed: {subtask}
    
    Conflicted file content:
    {conflicted_content}
    
    Please resolve the merge conflicts and return the complete resolved file content:
    """
    
    resolved_content = call_llm(dev_prompt, user_prompt, "high", "o3")
    return resolved_content.strip()

def merge_worktrees_sequentially(worktree_paths: List[str], main_repo_path: str, subtasks: List[str]) -> None:
    """
    Merge worktrees one by one into main repository.
    
    Args:
        worktree_paths: List of worktree paths
        main_repo_path: Path to main repository
    """
    print(f"\nMerging {len(worktree_paths)} worktrees back to main...")
    
    for i, worktree_path in enumerate(worktree_paths):
        branch_name = f"subtask-{i+1}-branch"
        print(f"\nMerging worktree {i+1}: {branch_name}")
        
        try:
            # Attempt to merge the branch
            result = subprocess.run(
                ['git', 'merge', branch_name],
                cwd=main_repo_path,
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                print(f"✓ Successfully merged {branch_name}")
            else:
                # Conflict detected
                handle_merge_conflict(main_repo_path, branch_name, i+1, subtasks)
                
        except subprocess.CalledProcessError as e:
            print(f"✗ Error merging {branch_name}: {e}")

def process_task_with_dag(task: str, import_path: str, dag) -> None:
    """
    Process a high level task by potentially breaking it down into subtasks using DAG information.
    
    Args:
        task: The task description to process
        import_path: The path to the codebase
        dag: The DAG to use for the task
    """
    # First check if this is a high level task
    dev_prompt = """
    You are an expert software architect analyzing a task to determine if it requires breaking down into subtasks.
    
    Analyze if the given task is a high-level general task that could be broken down into smaller subtasks,
    or if it's already a specific implementation task.
    
    Return only 'high-level' or 'specific' as the answer.
    """
    
    user_prompt = f"Task: {task}"
    
    task_type = call_llm(dev_prompt, user_prompt, "high", "o3").strip().lower()
    
    if task_type == 'high-level':
        # Get subtasks using DAG info
        dev_prompt = """
        You are an expert software architect breaking down a high-level task into concrete implementation steps.
        
        Break down the given task into specific file edits that will accomplish the overall goal.
        Use the provided codebase structure to identify which files need to be modified.
        
        Important: Only provide tasks that modify existing files. Do NOT include any tasks that:
        - Create new files or folders
        - Delete existing files or folders
        - Rename or move files
        
        Focus on identifying up to 2 distinct file modifications by considering:
        - Which existing files need to be modified
        - What specific changes are needed in each file
        - How the changes relate to the dependencies shown in the DAG
        
        Return only the list of file edit tasks, one per line, with no additional text.
        Each task should specify which file to edit and what changes to make.
        """
        
        user_prompt = f"""
        Task: {task}
        DAG: {dag}
        """
        
        subtasks_response = call_llm(dev_prompt, user_prompt, "high", "o3")
        print(f"Subtasks response: {subtasks_response}")
        subtasks = [task.strip() for task in subtasks_response.split('\n') if task.strip()]

        print(f"Subtasks: {subtasks}")
        
        # Create worktrees for each subtask
        if subtasks:
            print(f"Creating {len(subtasks)} worktrees for subtasks...")
            worktree_paths = create_worktrees_for_subtasks(import_path, subtasks)
            
            # Process subtasks in parallel using ThreadPoolExecutor
            print(f"\nExecuting {len(subtasks)} subtasks in parallel...")
            
            with ThreadPoolExecutor(max_workers=len(subtasks)) as executor:
                # Submit all subtasks for parallel execution
                future_to_subtask = {
                    executor.submit(execute_subtask_in_worktree, subtask, worktree_path, i+1): (i+1, subtask, worktree_path)
                    for i, (subtask, worktree_path) in enumerate(zip(subtasks, worktree_paths))
                }
                
                # Wait for all subtasks to complete
                for future in as_completed(future_to_subtask):
                    subtask_id, subtask, worktree_path = future_to_subtask[future]
                    try:
                        future.result()  # This will raise any exceptions that occurred
                        print(f"✓ Subtask {subtask_id} completed successfully")
                    except Exception as e:
                        print(f"✗ Subtask {subtask_id} failed: {e}")
            
            # Merge all worktrees back to main
            merge_worktrees_sequentially(worktree_paths, import_path)
                
    else:
        # If it's already a specific task, execute it directly 
        print(f"Executing task: {task}")
        execute_instruction(task, worktree_id=subtask_id)

def test_merge_capability():
    subtasks = [
        "add a new function in cat.py called 'hunt_mice' that prints 'cat is hunting mice' and add a new function in dog.py called 'fetch' that prints 'dog is fetching the ball'",
        "add a new function in animal.py called 'drink_water' that prints 'animal is drinking water' and add a new function in bird.py called 'build_nest' that prints 'bird is building a nest'",
        "add a new function in cat.py called 'purr' that prints 'cat is purring happily' and add a new function in bird.py called 'peck' that prints 'bird is pecking at seeds'",
        "add a new function in dog.py called 'guard' that prints 'dog is guarding the house' and add a new function in animal.py called 'breathe' that prints 'animal is breathing'",
        "add a new function in bird.py called 'migrate' that prints 'bird is migrating south' and add a new function in dog.py called 'play' that prints 'dog is playing with toys'"
    ]
    import_path = "/Users/uditdasari/Desktop/test-codebase"
    
    # Create worktrees for each subtask
    if subtasks:
        print(f"Creating {len(subtasks)} worktrees for subtasks...")
        worktree_paths = create_worktrees_for_subtasks(import_path, subtasks)
        
        # Process subtasks in parallel using ThreadPoolExecutor
        print(f"\nExecuting {len(subtasks)} subtasks in parallel...")
        
        with ThreadPoolExecutor(max_workers=len(subtasks)) as executor:
            # Submit all subtasks for parallel execution
            future_to_subtask = {
                executor.submit(execute_subtask_in_worktree, subtask, worktree_path, i+1): (i+1, subtask, worktree_path)
                for i, (subtask, worktree_path) in enumerate(zip(subtasks, worktree_paths))
            }
            
            # Wait for all subtasks to complete
            for future in as_completed(future_to_subtask):
                subtask_id, subtask, worktree_path = future_to_subtask[future]
                try:
                    future.result()  # This will raise any exceptions that occurred
                    print(f"✓ Subtask {subtask_id} completed successfully")
                except Exception as e:
                    print(f"✗ Subtask {subtask_id} failed: {e}")
        
        # Merge all worktrees back to main
        merge_worktrees_sequentially(worktree_paths, import_path, subtasks)