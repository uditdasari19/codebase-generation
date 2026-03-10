import tree_sitter_python as tspython
from tree_sitter import Language, Parser, Tree
import os

# Create a Python language instance
PY_LANGUAGE = Language(tspython.language())

def parse_to_tree(file_path):
    """
    Parse a Python file into a tree-sitter syntax tree.
    
    Args:
        file_path (str): Path to the Python file to parse
    
    Returns:
        tree_sitter.Tree: The parsed syntax tree
    """
    # Create parser with the Python language
    parser = Parser()
    parser.language = PY_LANGUAGE
    
    # Read the file content
    with open(file_path, 'rb') as f:
        source_code = f.read()
    
    # Parse the source code
    tree = parser.parse(source_code)
    
    return tree

def update_tree(file_path: str, old_ast: Tree):
    """
    Update the tree-sitter AST with the new content.

    Args:
        file_path: Path to the Python file to parse
        old_ast: The old tree-sitter AST

    Returns:
        tree_sitter.Tree: The updated syntax tree

    """
    parser = Parser()
    parser.language = PY_LANGUAGE
    
    with open(file_path, 'rb') as f:
        source_code = f.read()
    
    tree = parser.parse(source_code, old_ast)
    
    return tree

if __name__ == "__main__":
    tree = parse_to_tree("/Users/uditdasari/projects/codebase-generation/ast_hopping_impl/parser_utils/test_data/hello_world.py")
    print(tree.root_node)