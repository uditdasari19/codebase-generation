from utils.cbdbg.prompt_utils import assess_prompt_specificity
from utils.cbdbg.editing import f_flow
from utils.cbdbg.qna import gather_user_followup_responses, check_followup_responses, user_decides_figure_out_or_reanswer
from utils.cdbgen.download_code import create_codebase_locally
from utils.cdbgen.structuring import update_folder_structure_with_implementations
import logging

##################
# Main Implementation
##################

def editcb(dag, codebase_structure, user_edit_prompt, output_dir: str = "./codebase_output", base_dir: str = None):
    """
    High-level function that orchestrates the entire debug/edit flow.
    Updates the dag and codebase_structure in place, and also updates the files in the output directory.
    
    Args:
        dag: The directed acyclic graph representing the codebase
        codebase_structure: The structure of the codebase
        user_edit_prompt: The user's edit/debug request
        output_dir: Directory where the edited codebase will be saved (default: ./codebase_output)
    
    Returns:
        dict: A summary of the edits made to the codebase
    """
    # Start the terminal watcher if it's available
    # try:
    #     from utils.watcher import start_watcher, stop_watcher
    #     logging.info("[DBG DEBUG] Starting terminal watcher for edit process")
    #     start_watcher()
    # except ImportError:
    #     logging.info("[DBG DEBUG] Terminal watcher module not available")
    #     stop_watcher = lambda: None  # Dummy function if not available
    # Step 1: Assess specificity
    initial_assessment = assess_prompt_specificity(codebase_structure, user_edit_prompt)
    logging.info(f"[DBG DEBUG] Initial assessment: {initial_assessment}")

    # Step 2: If the assessment is not "Y", handle follow-up questions
    if initial_assessment.strip() != "Y":
        follow_up_questions = initial_assessment.strip().splitlines()
        # logging.info(f"[DBG DEBUG] Follow-up questions: {follow_up_questions}")
        answered_all = False
        user_responses = [None] * len(follow_up_questions)
        while not answered_all:
            gather_user_followup_responses(follow_up_questions, user_responses)
            response_check = check_followup_responses(follow_up_questions, user_responses)
            if response_check.startswith("Y"):
                answered_all = True
            else:
                missing_info = response_check.split()
                # Format: ["N", "<idx>", "<idx2>", ...] or ["N", "0-2", "4-5", ...]
                missing_info = missing_info[1:]
                if len(missing_info) == 0:
                    answered_all = True
                    break
                else:
                    if user_decides_figure_out_or_reanswer(missing_info, follow_up_questions, user_responses):
                        answered_all = True
        logging.info("ask finished")
        # Step 3: Once the follow-up is fully answered or user picks figure-out, proceed to F-FLOW
        edit_summary, dag, codebase_structure = f_flow(dag = dag, codebase_structure = codebase_structure, user_edit_prompt = user_edit_prompt, follow_up_questions = follow_up_questions, user_responses = user_responses, base_dir = base_dir)
        print(f"[DBG DEBUG] FLOW COMPLETE")

    # If "Y", proceed directly to F-FLOW
    else:
        edit_summary, dag, codebase_structure = f_flow(dag = dag, codebase_structure = codebase_structure, user_edit_prompt = user_edit_prompt, base_dir = base_dir)
    
    # Step 4: Save the updated dag and structure to the output directory
    import json
    import os
    from cdbgen import serialize_for_json, save_encrypted_metadata
    from datetime import datetime
    
    # Ensure output directory exists
    os.makedirs(output_dir, exist_ok=True)
    
    # For backward compatibility, save unencrypted copies
    with open(os.path.join(output_dir, "dag_updated.json"), "w") as f:
        json.dump(serialize_for_json(dag), f, indent=2)
    
    with open(os.path.join(output_dir, "structure_updated.json"), "w") as f:
        json.dump(serialize_for_json(codebase_structure), f, indent=2)

    # Update folder structure with implementations from DAG
    updated_structure = update_folder_structure_with_implementations(codebase_structure, dag)
    
    # Create/update the physical files in the output directory
    codebase_path = create_codebase_locally(updated_structure, root_dir=output_dir)
    print(f"[DBG DEBUG] CODEBASE UPDATED AT {codebase_path}")

    
    
    
    # Save unencrypted summary of the edits
    with open(os.path.join(output_dir, "edit_summary.json"), "w") as f:
        json.dump(edit_summary, f, indent=2)
    
    # Save encrypted versions of the DAG and structure in the repository
    save_encrypted_metadata(dag, "dag.enc", output_dir)
    save_encrypted_metadata(updated_structure, "structure.enc", output_dir)
    
    # Save encrypted version of the edit summary
    edit_metadata = {
        "edit_summary": edit_summary,
        "timestamp": datetime.now().isoformat(),
        "user_prompt": user_edit_prompt,
        "version": "1.0"
    }
    save_encrypted_metadata(edit_metadata, "edit_meta.enc", output_dir)
    


    
    # Stop the terminal watcher if it was started
    # try:
    #     stop_watcher()
    #     print("[DBG DEBUG] Terminal watcher stopped")
    # except Exception as e:
    #     print(f"[DBG DEBUG] Error stopping terminal watcher: {e}")

    return edit_summary, dag, updated_structure

##################
# Helper Functions
##################

def update_structure_with_rawc(codebase_structure, dag):
    """
    Updates the codebase structure with raw code from dag before creating locally.
    
    Args:
        codebase_structure: The structure of the codebase
        dag: The directed acyclic graph representing the codebase
        
    Returns:
        dict: Updated codebase structure with raw code
    """
    def update_recursively(structure):
        for name, data in list(structure.items()):
            if isinstance(data, dict):
                if "filepath" in data:
                    # This is a file node
                    filepath = data["filepath"]
                    if filepath in dag and "rawc" in dag[filepath]:
                        # Update raw code
                        data["rawc"] = dag[filepath]["rawc"]
                else:
                    # This is a directory node
                    update_recursively(data)
    
    # Make a deep copy to avoid modifying the original
    import copy
    updated_structure = copy.deepcopy(codebase_structure)
    
    # Update raw code in structure
    update_recursively(updated_structure)
    
    return updated_structure

# initial_assessment = """What do you mean by "order main.py"? Are you referring to reordering its functions and statements, or something else?  
# Which specific parts of main.py do you consider "haphazard" and need reorganization?
# Would you like the top-level print statement to be moved, modified, or removed?
# Are there any particular coding style or organizational standards you want to follow for main.py?
# Could you specify the desired outcome or functionality after reordering main.py?"""

# if initial_assessment.strip() != "Y":
#     follow_up_questions = initial_assessment.strip().splitlines()
#     logging.info(f"[DBG DEBUG] Follow-up questions: {follow_up_questions}")
#     answered_all = False
#     user_responses = [None] * len(follow_up_questions)
#     while not answered_all:
#         gather_user_followup_responses(follow_up_questions, user_responses)
#         response_check = check_followup_responses(follow_up_questions, user_responses)
#         if response_check.startswith("Y"):
#             answered_all = True
#         else:
#             missing_info = response_check.split()
#             # Format: ["N", "<idx>", "<idx2>", ...] or ["N", "0-2", "4-5", ...]
#             missing_info = missing_info[1:]
#             if len(missing_info) == 0:
#                 answered_all = True
#                 break
#             else:
#                 if user_decides_figure_out_or_reanswer(missing_info, follow_up_questions, user_responses):
#                     answered_all = True


# from cbimport import importcb
# base_dir = "/mnt/c/codebase-generation/tests/test_codebase"
# result = importcb(source = base_dir, decisive_mode=True)
# dag = result.get("dag")

# structure = result.get("structure")
# from utils.timemachine.snapshot import create_snapshot

# snapshot_id = create_snapshot(base_dir, force=True)
# edit_summary = editcb(dag, structure, "Increase the range of random number generated in random.py under utilities from 2000 to 10000", output_dir=base_dir, base_dir=base_dir)