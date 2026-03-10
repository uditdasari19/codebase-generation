from typing import Dict, Optional
from tree_sitter import Tree

_global_ast: Dict[str, Tree] = {}

def get_ast(file_path: str) -> Optional[Tree]:
    """Get the global ast for a given file path.

    Args:
        file_path: The path to the file.

    Returns:
        The global ast for the given file path.
    """
    return _global_ast.get(file_path)

def set_ast(file_path: str, tree: Tree) -> None:
    """Set the global ast for a given file path.

    Args:
        file_path: The path to the file.
        tree: The ast to set for the given file path.
    """
    global _global_ast
    _global_ast[file_path] = tree