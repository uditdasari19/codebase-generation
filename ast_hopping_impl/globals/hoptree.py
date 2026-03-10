from typing import Optional, Dict
from ast_hopping_impl.models.hoptree import HopTree

# Global HopTree instances dictionary
_global_hoptrees: Dict[str, HopTree] = {}

def get_hoptree(worktree_id: str) -> Optional[HopTree]:
    """Get the HopTree instance for the given worktree.
    
    Args:
        worktree_id: ID of the worktree to get HopTree for
        
    Returns:
        The HopTree instance for the worktree, or None if not initialized
    """
    return _global_hoptrees.get(worktree_id)

def set_hoptree(hoptree: HopTree, worktree_id: str) -> None:
    """Set the HopTree instance for the given worktree.
    
    Args:
        hoptree: HopTree instance to set
        worktree_id: ID of the worktree to set HopTree for
    """
    global _global_hoptrees
    _global_hoptrees[worktree_id] = hoptree
