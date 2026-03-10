from typing import Dict, List, Set, Optional
import json
from ast_hopping_impl.models.handle import Handle

class HopTree:
    """A hierarchical tree of code handles representing the navigable codebase structure."""
    
    def __init__(self):
        self.handles: Dict[str, Handle] = {}
        self.root_handles: List[str] = []
        
    def add_handle(self, handle: Handle) -> None:
        """Add a handle to the tree.
        
        Args:
            handle: The handle to add
        """
        self.handles[handle.id] = handle
        
        # If this handle has no parent, it's a root
        if not handle.parent_id:
            self.root_handles.append(handle.id)
    
    def get_subtree(self, handle_id: str) -> Optional[dict]:
        """Get the subtree rooted at the given handle.
        
        Args:
            handle_id: The ID of the handle to get the subtree for
            
        Returns:
            A dictionary representing the subtree or None if handle not found
        """
        if handle_id not in self.handles:
            return None
            
        handle = self.handles[handle_id]
        # Don't include raw_content in the subtree
        subtree = {
            "id": handle.id,
            "type": handle.element_type,
            "name": handle.qualified_name,
            "signature": handle.signature,
            "docstring": handle.docstring_summary,
            "parent_id": handle.parent_id,
            "byte_span": {
                "start": handle.byte_span[0],
                "end": handle.byte_span[1]
            },
            "start_point": handle.start_point,
            "end_point": handle.end_point,
            "identifier_prefix": handle.identifier_prefix,
            "token_fingerprint": handle.token_fingerprint.hex() if handle.token_fingerprint else None
        }
        
        if handle.child_ids:
            subtree["children"] = []
            for child_id in handle.child_ids:
                child_tree = self.get_subtree(child_id)
                if child_tree:
                    subtree["children"].append(child_tree)
                    
        return subtree
    
    def to_json(self) -> str:
        """Convert the entire tree to a JSON string.
        
        Returns:
            JSON string representing the tree structure
        """
        tree = []
        for root_id in self.root_handles:
            subtree = self.get_subtree(root_id)
            if subtree:
                tree.append(subtree)
                
        return json.dumps(tree, indent=2)
