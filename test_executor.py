import os
import sys
import asyncio
from ast_hopping_impl.workflow.addition_companion import process_task_with_dag, test_merge_capability
from dotenv import load_dotenv
from cb_agent import initialize_codebase_dir
from cbimport import importcb
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ast_hopping_impl.hoptree_utils.build_hoptree import build_hoptree_from_directory
from ast_hopping_impl.executor.agent.plan_and_execute_agent import execute_with_planning
from ast_hopping_impl.executor.agent.executor_agent import execute_instruction
import ast_hopping_impl.globals.hoptree as hoptree_globals
from ast_hopping_impl.globals.context import set_current_repo_id
from ast_hopping_impl.semantic.ingest_handles import ingest_all_handles
from ast_hopping_impl.semantic.index_utils import clear_index
from ast_hopping_impl.globals.dag import get_dag, set_dag
from ast_hopping_impl.globals.root_dir import set_root_dir

current_repo_id = "test_codebase"
set_current_repo_id(current_repo_id) 
import time
import subprocess

def get_flag_file(repo_path: str) -> str:
    repo_name = os.path.basename(os.path.normpath(repo_path))
    return f".ingestion_done_{repo_name}"

def should_skip_ingestion(repo_path: str) -> bool:
    return os.path.exists(get_flag_file(repo_path))

def mark_ingestion_complete(repo_path: str):
    with open(get_flag_file(repo_path), "w") as f:
        f.write("done")

def test_executor():

    import_path = "/Users/uditdasari/Desktop/test-codebase"
    initialize_codebase_dir(import_path)
    repo_path = "/home/pushkar/Krazimo/codebase-generation/ast_hopping_impl/testing/test_data_pushkar"
    current_repo_id = os.path.basename(os.path.normpath(repo_path))
    set_current_repo_id(current_repo_id)

    set_root_dir(repo_path)
    
    initialize_codebase_dir(repo_path)

    # Import the codebase
    result = importcb(repo_path)
    dag = result['dag']
    # # Transform dag to only keep dependencies and update keys
    # transformed_dag = {}
    # for filepath, node in dag.items():
    #     transformed_dag[f"module:{filepath}"] = {
    #         "dependencies": node.get("dependencies", [])
    #     }
    # dag = transformed_dag
    print("DAG: ", dag)
    set_dag(dag)
    
    # 1. Build HopTree and set in globals
    print("Building HopTree...")
    hoptree = build_hoptree_from_directory(repo_path)  # Assuming we're in the project root
    print("hoptree", hoptree)
    hoptree_globals.set_hoptree(hoptree)
    print("HopTree built and set in globals")

    # load_dotenv()
    # assert os.getenv("OPENAI_API_KEY"), "Missing OPENAI_API_KEY"
    # assert os.getenv("PINECONE_API_KEY"), "Missing PINECONE_API_KEY"

    process_task_with_dag("perform the following subtasks independently and separately: 1. add a new function in bird.py called 'fly' that prints 'bird is flying' 2. add a new funciton in bird.py called 'sing' that prints 'bird is singing'", import_path, dag)

    #Ingest all handles into Pinecone
    if should_skip_ingestion(""):  # NEW: Use repo-aware check
        print(f"[INFO] Skipping ingestion (already done for {repo_path}).")
    else:
        print(f"[INFO] Ingesting handles into Pinecone for {repo_path}...")
        # Clear (reset) the index
        # clear_index(current_repo_id)
        asyncio.run(ingest_all_handles(current_repo_id = current_repo_id))
        mark_ingestion_complete(repo_path)
        print("Semantic vector ingestion completed.")

    # 2. Execute instruction to create a new file called 'hello_ai_world.py' and add the code 'print(\"hello ai world\")' to it
    print("\nExecuting instruction to create a new file called 'hello_ai_world.py' and add the code 'print(\"hello ai world\")' to it")    
    instruction = f"Create a new file called '{repo_path}/hello_ai_world.py' and add the code 'print(\"hello ai world\")' to it"
    result = execute_instruction(instruction)
    print("DAG: ", get_dag())

    # 3. Execute instruction to delete the file 'hello_ai_world.py'
    print("\nExecuting instruction to delete the file 'hello_ai_world.py'")
    instruction = f"Delete the file '{repo_path}/hello_ai_world.py'"
    result = execute_instruction(instruction)
    print("DAG: ", get_dag())

    # 4. Execute instruction to update the add function to add three numbers
    print("\nExecuting instruction to update the add function to add three numbers")
    instruction = "Update the add function to add three numbers"
    result = execute_instruction(instruction)
    print("DAG: ", get_dag())

    # Print results
    print("\nExecution Result:")
    print(f"Success: {result['success']}")
    if result['success']:
        print(f"Output: {result['result']}")
        print("\nIntermediate Steps:")
        for step in result['intermediate_steps']:
            print(f"- {step}")
    else:
        print(f"Error: {result['error']}")

if __name__ == "__main__":
    # test_executor() 
    test_merge_capability()
     # Test just the create_worktree_for_subtask function
    # test_repo_path = "/Users/uditdasari/projects/codebase-generation/ast_hopping_impl/testing/test_codebase"
    # test_subtask_id = "subtask-1"
    
    # print("Testing create_worktree_for_subtask function...")
    # print(f"Repo path: {test_repo_path}")
    # print(f"Subtask ID: {test_subtask_id}")
    # print("-" * 50)
    
    # try:
    #     worktree_path, branch_name = create_worktree_for_subtask(test_repo_path, test_subtask_id)
    #     print(f"✓ Success! Created worktree at: {worktree_path}")
    #     print(f"✓ Branch name: {branch_name}")
    # except Exception as e:
    #     print(f"✗ Failed: {e}")
    #     import traceback
    #     traceback.print_exc()

