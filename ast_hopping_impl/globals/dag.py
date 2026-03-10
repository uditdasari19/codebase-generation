from typing import Dict, Any

_global_dag: Dict[str, Any] = {}

def get_dag() -> Dict[str, Any]: 
    """
    Get the global DAG.

from typing import Optional, Dict

# Global DAG instances dictionary
_global_dags: Dict[str, Dict] = {}

def get_dag(worktree_id: str) -> Optional[Dict]:
    """Get the DAG instance for the given worktree.
    
    Args:
        worktree_id: ID of the worktree to get DAG for
        
    Returns:
        Dict[str, Any]: DAG in globals
        The DAG instance for the worktree, or None if not initialized
    """
    return _global_dags.get(worktree_id)

def set_dag(dag: Dict[str, Any]) -> None:
    """
    Set the global DAG.

def set_dag(dag: Dict, worktree_id: str) -> None:
    """Set the DAG instance for the given worktree.
    
    Args:
        dag: DAG to set in globals
        dag: DAG instance to set
        worktree_id: ID of the worktree to set DAG for
    """
    global _global_dags
    _global_dags[worktree_id] = dag

def update_dag(file_path: str, dag: Dict[str, Any]) -> None:
    """
    Update the global DAG with the new DAG.

    Args:
        file_path: File path to update the DAG for
        dag: updated DAG for the file path
    """
    global _global_dag
    _global_dag = dag

def update_dag(file_path: str, dag: Dict[str, Any]) -> None:
    """
    Update the global DAG with the new DAG.

    Args:
        file_path: File path to update the DAG for
        dag: updated DAG for the file path
    """
    global _global_dag
    _global_dag[file_path] = dag[file_path]

def delete_dag(file_path: str) -> None:
    """
    Delete the DAG for the file.

    Args:
        file_path: File path to delete the DAG for
    """
    global _global_dag
    del _global_dag[file_path]