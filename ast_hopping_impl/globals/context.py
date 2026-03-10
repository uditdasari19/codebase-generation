current_repo_id = None

def set_current_repo_id(repo_id: str):
    global current_repo_id
    current_repo_id = repo_id

def get_current_repo_id() -> str:
    return current_repo_id
