from ast_hopping_impl.models.hoptree import HopTree
import json
from typing import Optional, Dict, Any, List, Union
from langchain.tools import tool
import ast_hopping_impl.globals.hoptree as hoptree_globals

def get_handle(hoptree: HopTree, handle_id: str, return_raw_content: bool = False) -> Optional[Dict[str, Any]]:
    """Get a handle by ID and return as a JSON-serializable dictionary.
    
    Args:
        hoptree: The HopTree containing all handles
        handle_id: The ID of the handle to retrieve
        return_raw_content: Whether to include raw content in the response
        
    Returns:
        Dictionary representation of the handle or None if not found
    """
    if handle_id not in hoptree.handles:
        return None
        
    handle = hoptree.handles[handle_id]
    
    # Convert handle to dictionary
    handle_dict = {
        "id": handle.id,
        "type": handle.element_type,
        "name": handle.qualified_name,
        "signature": handle.signature,
        "docstring": handle.docstring_summary,
        "parent_id": handle.parent_id,
        "byte_span": {
            "start": handle.byte_span[0] if handle.byte_span else None,
            "end": handle.byte_span[1] if handle.byte_span else None
        },
        "identifier_prefix": handle.identifier_prefix,
        "token_fingerprint": handle.token_fingerprint.hex() if handle.token_fingerprint else None,
        "child_ids": handle.child_ids
    }
    
    # Include raw content only if requested
    if return_raw_content and handle.raw_content is not None:
        handle_dict["raw_content"] = handle.raw_content
    
    return handle_dict

def get_handles_batch(hoptree: HopTree, handle_ids: List[str], return_raw_content: bool = False) -> Dict[str, Any]:
    """Get multiple handles by their IDs in a single batch operation.
    
    Args:
        hoptree: The HopTree containing all handles
        handle_ids: List of handle IDs to retrieve
        return_raw_content: Whether to include raw content in the responses
        
    Returns:
        Dictionary with results and metadata:
        - found: Dict mapping handle_id -> handle_data for successfully found handles
        - not_found: List of handle IDs that were not found
        - total_requested: Total number of handles requested
        - total_found: Number of handles successfully found
    """
    found = {}
    not_found = []
    
    for handle_id in handle_ids:
        handle_data = get_handle(hoptree, handle_id, return_raw_content)
        if handle_data is not None:
            found[handle_id] = handle_data
        else:
            not_found.append(handle_id)
    
    return {
        "found": found,
        "not_found": not_found,
        "total_requested": len(handle_ids),
        "total_found": len(found)
    }

@tool
def get_handle_tool(handle_id: Union[str, List[str]], return_raw_content: bool = False) -> Dict[str, Any]:
    """Retrieves information about one or more code elements (handles) from the current codebase.
    
    This tool fetches metadata about code elements identified by their handle_id(s).
    The code elements could be functions, classes, methods, modules, or any other source code
    entities tracked in the system. It returns structured representations of the handles
    with their properties.
    
    🚀 PERFORMANCE BOOST: This tool now accepts BOTH single handle IDs and lists of handle IDs!
    When you need multiple handles, pass them all at once for dramatically faster execution.
    
    Args:
        handle_id: Either:
                  - A single handle ID string (e.g., "F:path/to/file.py:42")
                  - A list of handle IDs for batch retrieval (e.g., ["F:file1.py:42", "C:file2.py:10"])
                  Format typically follows pattern: "<type>:<file_path>:<location>"
        return_raw_content: When True, includes the actual source code of the element(s) in the response.
                           Default is False to keep responses concise.
        worktree_path: The path of the worktree to use for the operation.
    Returns:
        For single handle_id (string):
        - A dictionary containing handle metadata (same as before for backward compatibility)
        - Returns error dict if handle not found
        
        For multiple handle_ids (list):
        - A dictionary with batch results:
          * found: Dict mapping handle_id -> handle_data for successfully found handles
          * not_found: List of handle IDs that were not found
          * total_requested: Total number of handles requested
          * total_found: Number of handles successfully found
          * batch_mode: True (indicates this was a batch operation)
        
        Handle metadata includes:
        - id: The unique handle identifier
        - type: The element type (function, class, etc.)
        - name: The fully qualified name of the element
        - signature: Function/method signature if applicable
        - docstring: Summary of the element's documentation
        - parent_id: ID of the parent element
        - byte_span: Source location as byte offsets
        - child_ids: List of child element IDs
        - raw_content: Source code (only if return_raw_content=True)
    
    Examples:
        # Single handle (backward compatible)
        get_handle_tool("F:src/utils.py:42", return_raw_content=True)
        
        # Multiple handles (NEW FEATURE - much faster!)
        get_handle_tool([
            "F:src/utils.py:42", 
            "C:src/models.py:100", 
            "M:src/main.py:0"
        ], return_raw_content=False)
    """
    # Get the global HopTree instance
    hoptree = hoptree_globals.get_hoptree(worktree_path)
    if not hoptree:
        return {"error": "No HopTree available"}
    
    # Determine if this is a batch operation or single handle
    if isinstance(handle_id, list):
        # Batch mode - handle list of IDs
        result = get_handles_batch(hoptree, handle_id, return_raw_content)
        result["batch_mode"] = True
        return result
    else:
        # Single mode - backward compatible behavior
        result = get_handle(hoptree, handle_id, return_raw_content)
        if result is None:
            return {"error": f"Handle '{handle_id}' not found"}
        return result

