from typing import List, Any

def flatten_tree(tree) -> List[Any]:
    """
    Flattens a tree-sitter tree by removing non-semantic nodes and collapsing unary chains.
    
    Args:
        tree: A tree-sitter Tree object
        
    Returns:
        List[Any]: A flattened list of semantic nodes
    """
    root_node = tree.root_node
    flattened_nodes = []
    
    def traverse(node):
        # Skip anonymous nodes (those without a type name or with type surrounded by parentheses)
        if not node.type or node.type.startswith('(') and node.type.endswith(')'):
            # Instead of including this node, directly process its children
            for child in node.children:
                traverse(child)
            return
        
        # Check if this is a unary chain (node with a single child and no siblings)
        if len(node.children) == 1 and not node.is_named:
            # Skip this node and directly process its child
            traverse(node.children[0])
            return
            
        # Only include named nodes (those with semantic meaning)
        if node.is_named:
            flattened_nodes.append(node)
        
        # Process all children
        for child in node.children:
            traverse(child)
    
    # Start traversal from the root
    traverse(root_node)
    
    return flattened_nodes

