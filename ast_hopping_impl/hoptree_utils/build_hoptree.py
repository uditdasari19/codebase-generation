from typing import Dict, List, Optional
import os
import re
from ast_hopping_impl.globals.hoptree import get_hoptree, set_hoptree
from ast_hopping_impl.models.handle import Handle
from ast_hopping_impl.models.hoptree import HopTree
from ast_hopping_impl.globals.ast import get_ast, set_ast
from ast_hopping_impl.parser_utils.parse_tree import parse_to_tree

def build_hoptree_from_file(file_path: str) -> HopTree:
    """
    Build a HopTree from a Python source file.
    
    Args:
        file_path: Path to the Python source file
        
    Returns:
        HopTree containing the code structure
    """
    # Check if the ast is already built
    tree = get_ast(file_path)
    if not tree:
        # Parse the file into a tree-sitter tree
        tree = parse_to_tree(file_path)

        # Update the global ast
        set_ast(file_path, tree)

    # Create a new HopTree
    hoptree = HopTree()
    
    # Read the source code for extracting node text
    with open(file_path, 'rb') as f:
        source_code = f.read()
    
    # Process the tree to build handles

    process_tree(tree.root_node, file_path, source_code, hoptree, level=0)

    return hoptree

def tokenize_code(code_text: str) -> List[str]:
    """
    Simple tokenizer for Python code that extracts identifiers and keywords.
    
    Args:
        code_text: Python source code as string
        
    Returns:
        List of tokens (identifiers, keywords)
    """
    # Remove comments and string literals
    code_without_comments = re.sub(r'#.*$', '', code_text, flags=re.MULTILINE)
    code_without_strings = re.sub(r'[\'"].*?[\'"]', '""', code_without_comments)
    
    # Extract identifiers and keywords
    tokens = re.findall(r'[a-zA-Z_][a-zA-Z0-9_]*', code_without_strings)
    
    return tokens

def process_tree(node, file_path: str, source_code: bytes, hoptree: HopTree, parent_id: Optional[str] = None, level: int = 0) -> Optional[str]: 
    """
    Recursively process nodes in the tree-sitter tree to build a HopTree.
    
    Args:
        node: Tree-sitter node
        file_path: Source file path
        source_code: Source code bytes
        hoptree: HopTree to populate
        parent_id: ID of the parent node, if any
        
    Returns:
        ID of the created handle, or None if no handle was created
    """
    # Skip anonymous nodes (non-semantic)
    if not node.is_named:
        # Process children instead
        for child in node.children:
            process_tree(child, file_path, source_code, hoptree, parent_id, level)
        return None

    # Create a unique ID for this node
    node_type = node.type
    start, end = node.start_byte, node.end_byte
    node_id = f"{node_type}:{file_path}:{start}-{end}"

    # Extract the node text
    node_text = source_code[start:end].decode('utf8')

    # Extract a simplified qualified name
    qualified_name = node_text.split('\n')[0][:30]  # First line, truncated
    if len(qualified_name) < len(node_text.split('\n')[0]):
        qualified_name += "..."

    # Create a handle for this node
    handle = Handle(
        id=node_id,
        element_type=node_type,
        qualified_name=qualified_name,
        parent_id=parent_id,
        child_ids=[],
        byte_span=(start, end),
        start_point=node.start_point,
        end_point=node.end_point,
        signature=node_text.split('\n')[0] if node_type in ["function_definition", "class_definition"] else None,
        docstring_summary=extract_docstring(node, source_code) if node_type in ["function_definition", "class_definition"] else None,
        raw_content=node_text
    )

    # Generate token sketch (identifier prefix and fingerprint)
    tokens = tokenize_code(node_text)
    handle.fingerprint_tokens(tokens, k=5)

    # Set level attribute dynamically
    handle.level = level

    hoptree.add_handle(handle)

    # Process children
    for child in node.children:
        child_id = process_tree(child, file_path, source_code, hoptree, node_id, level + 1)
        if child_id and child_id not in handle.child_ids:
            handle.child_ids.append(child_id)

    return node_id

def extract_docstring(node, source_code: bytes) -> Optional[str]:
    """
    Extract docstring from a function or class node if present.
    
    Args:
        node: Tree-sitter node for a function or class
        source_code: Source code bytes
        
    Returns:
        First few lines of docstring if present, None otherwise
    """
    # Try to find docstring node (typically in the function/class body)
    for child in node.children:
        if child.type == "block":
            for body_item in child.children:
                if body_item.type == "expression_statement" and body_item.children:
                    for expr_child in body_item.children:
                        if expr_child.type == "string" or expr_child.type == "string_content":
                            # Extract docstring text
                            docstring = source_code[expr_child.start_byte:expr_child.end_byte].decode('utf8')
                            # Clean up and truncate
                            docstring = docstring.strip('"""\'\'\'').strip()
                            lines = docstring.split('\n')
                            return '\n'.join(lines[:3]) + ('...' if len(lines) > 3 else '')
    return None

def build_hoptree_from_directory(directory_path: str, extensions: List[str] = ['.py']) -> HopTree:
    """
    Build a HopTree from all matching files in a directory.
    
    Args:
        directory_path: Path to the directory
        extensions: List of file extensions to process
        
    Returns:
        HopTree containing the code structure
    """
    combined_hoptree = HopTree()
    
    for root, _, files in os.walk(directory_path):
        for file in files:
            if any(file.endswith(ext) for ext in extensions):
                file_path = os.path.join(root, file)
                file_hoptree = build_hoptree_from_file(file_path)
                
                # Merge the file's hoptree into the combined one
                for handle_id, handle in file_hoptree.handles.items():
                    combined_hoptree.add_handle(handle)
    
    return combined_hoptree
