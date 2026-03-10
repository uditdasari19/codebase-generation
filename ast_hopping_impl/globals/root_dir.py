_global_root_dir: str = None

def get_root_dir() -> str:
    """
    Get the global root directory.

    Returns:
        str: Root directory in globals
    """
    if _global_root_dir is None:
        raise ValueError("Root directory not set")
    return _global_root_dir

def set_root_dir(root_dir: str) -> None:
    """
    Set the global root directory.
    """
    global _global_root_dir
    _global_root_dir = root_dir