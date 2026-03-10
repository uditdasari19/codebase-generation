from langchain.tools import tool
import os
from ast_hopping_impl.globals.hoptree import get_hoptree
from ast_hopping_impl.executor.tools.execute_patch_request import delete_hoptree_for_file
from ast_hopping_impl.semantic.embedding_utils import remove_indexes_for_file
import ast_hopping_impl.globals.dag as dag_globals
import ast_hopping_impl.globals.root_dir as root_dir_globals

def delete_dag_for_file(file_path: str) -> None:
    """Delete the DAG for the file"""
    try:
        # Get the root directory
        root_dir = root_dir_globals.get_root_dir()

        # Delete the DAG for the file
        dag_globals.delete_dag(os.path.relpath(file_path, root_dir))
        
        print(f"Successfully deleted DAG for file: {file_path}")
    except Exception as e:
        print(f"Error deleting DAG for file {file_path}: {str(e)}")

@tool
def delete_file_tool(file_path: str) -> dict:
    """
    Deletes a specified file, removes it from HopTree, and deletes associated semantic chunks from Pinecone.

    Args:
    - file_path: Full relative path to the file to delete.

    Returns:
    - success: Boolean indicating if the deletion was successful.
    - message: Status message about the operation.
    """
    try:
        os.remove(file_path)
        print(f"[DELETE] File removed: {file_path}")

        hoptree = get_hoptree()
        delete_hoptree_for_file(hoptree, file_path)
        print("[INFO] HopTree handles deleted")

        remove_indexes_for_file(file_path)
        print("[INFO] Pinecone chunks deleted")

        # After deleting the file, delete the DAG
        delete_dag_for_file(file_path)

        return {"success": True, "message": f"Deleted file: {file_path}"}
    except Exception as e:
        return {"success": False, "error": str(e)}
