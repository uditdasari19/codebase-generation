from langchain.tools import tool
import os
import asyncio
from ast_hopping_impl.hoptree_utils.build_hoptree import build_hoptree_from_file
from ast_hopping_impl.globals.hoptree import get_hoptree
from ast_hopping_impl.executor.tools.execute_patch_request import update_hoptree_for_file
from ast_hopping_impl.semantic.embedding_utils import ingest_single_file
from ast_hopping_impl.globals.context import get_current_repo_id
from langchain_core.tools import StructuredTool
from utils.cbimport.import_content import import_repo
import ast_hopping_impl.globals.root_dir as root_dir_globals
import ast_hopping_impl.globals.dag as dag_globals
from ast_hopping_impl.executor.tools.execute_patch_request import update_dag_for_file

async def create_file_tool_impl(file_path: str, new_code: str) -> dict:
    """
    Creates a new file, updates HopTree, and indexes it for semantic search.

    Args:
    - file_path: Full relative path to the new file to be created.
    - new_code: Full source code content to write in the file.

    Returns:
    - success: True/False depending on success.
    - message: Status message about file creation.
    """
    print(f"[CREATE] Creating file: {file_path}")
    try:
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(new_code)
        print(f"[CREATE] File created: {file_path}")

        hoptree = get_hoptree()
        file_hoptree = build_hoptree_from_file(file_path)
        update_hoptree_for_file(hoptree, file_hoptree, file_path)
        print("[INFO] HopTree updated")
        
        # CRITICAL: Await ingestion completion before returning success
        current_repo_id = get_current_repo_id()
        if current_repo_id:
            print(f"[INFO] Starting ingestion for {file_path} with repo_id: {current_repo_id}")
            await ingest_single_file(file_hoptree, current_repo_id=current_repo_id)
            print("[INFO] File ingested to Pinecone - INGESTION COMPLETE")
        else:
            print("[WARNING] No repo_id found, skipping ingestion")

        # After creating the file, update the DAG
        update_dag_for_file(file_path)

        return {"success": True, "message": f"Created file: {file_path}"}
    except Exception as e:
        print(f"[ERROR] File creation failed: {str(e)}")
        return {"success": False, "error": str(e)}

# Register tool using StructuredTool with coroutine
create_file_tool = StructuredTool.from_function(
    coroutine=create_file_tool_impl,
    name="create_file_tool",
    description="""Creates a new file, updates HopTree, and indexes it for semantic search.

CRITICAL: This tool will WAIT for ingestion to complete before returning success.
This ensures that handles are immediately available for use after file creation.

Args:
- file_path: Full relative path to the new file to be created
- new_code: Full source code content to write in the file

Returns:
- success: True/False depending on success
- message: Status message about file creation"""
)
