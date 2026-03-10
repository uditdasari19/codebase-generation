from typing import List

##################
# Data structure representing a file in the codebase
##################
class FileNode:
    def __init__(
        self,
        filename: str,
        filepath: str,
        file_description: str,
        programming_language: str,
        dependencies: List[str]
    ):
        self.filename = filename
        self.filepath = filepath
        self.file_description = file_description
        self.programming_language = programming_language
        self.dependencies = dependencies