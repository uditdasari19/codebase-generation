#!/usr/bin/env python3
"""
Codebase Data Loader - Loads codebase structure and dag.json data for the wireframe visualization
"""

import os
import json

def load_codebase_data():
    """Load the codebase structure and dependency graph data from JSON files"""
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    output_dir = os.path.join(base_dir, "codebase_output")
    
    structure_file = os.path.join(output_dir, "folder_structure.json")
    dag_file = os.path.join(output_dir, "dag.json")
    
    structure_data = {}
    dag_data = {}
    
    # Load the folder structure
    if os.path.exists(structure_file):
        try:
            with open(structure_file, 'r') as f:
                structure_data = json.load(f)
        except Exception as e:
            print(f"Error loading folder structure: {e}")
    
    # Load the dependency graph
    if os.path.exists(dag_file):
        try:
            with open(dag_file, 'r') as f:
                dag_data = json.load(f)
        except Exception as e:
            print(f"Error loading dependency graph: {e}")
    
    # Create output directory if it doesn't exist
    output_file = os.path.join(output_dir, "processed_data.json")
    
    # Process the data for the front-end visualization
    processed_data = process_data_for_visualization(structure_data, dag_data)
    
    # Save the processed data
    try:
        with open(output_file, 'w') as f:
            json.dump(processed_data, f, indent=2)
    except Exception as e:
        print(f"Error saving processed data: {e}")
    
    print(f"Data processed and saved to {output_file}")
    return output_file

def process_data_for_visualization(structure_data, dag_data):
    """Convert the codebase structure and DAG into a format suitable for the visualization"""
    
    # Create a map of file system data
    file_system = {}
    
    # Start with a root node if structure data exists
    if structure_data:
        file_system = convert_to_file_system_data(structure_data)
    
    # Process connections from the DAG data
    connections = []
    if dag_data and 'nodes' in dag_data and 'edges' in dag_data:
        # Create a mapping of file paths to node IDs
        path_to_id = {}
        for i, node in enumerate(dag_data['nodes']):
            if 'path' in node:
                path_to_id[node['path']] = i + 1  # Start from 1 for the visualization
        
        # Convert edges to connections
        for edge in dag_data['edges']:
            if 'source' in edge and 'target' in edge:
                source_path = edge['source']
                target_path = edge['target']
                
                if source_path in path_to_id and target_path in path_to_id:
                    connections.append({
                        'from': path_to_id[source_path],
                        'to': path_to_id[target_path]
                    })
    
    return {
        'fileSystem': file_system,
        'connections': connections
    }

def convert_to_file_system_data(structure_data, node_id=1):
    """Recursively convert the folder structure to a format suitable for the visualization"""
    if not structure_data or not isinstance(structure_data, dict):
        return None
    
    result = {
        'name': os.path.basename(structure_data.get('path', 'unknown')),
        'type': 'folder' if structure_data.get('type') == 'directory' else 'file',
        'id': node_id,
        'path': structure_data.get('path', '')
    }
    
    # Process programming language for files
    if result['type'] == 'file' and 'extension' in structure_data:
        ext = structure_data['extension'].lower().lstrip('.')
        result['programming_language'] = get_language_from_extension(ext)
    
    # Process children for directories
    if result['type'] == 'folder' and 'children' in structure_data:
        result['children'] = []
        next_id = node_id + 1
        
        for child in structure_data['children']:
            child_data = convert_to_file_system_data(child, next_id)
            if child_data:
                result['children'].append(child_data)
                next_id = get_max_id(child_data) + 1
    
    return result

def get_max_id(node):
    """Get the maximum ID in a node and its children"""
    max_id = node.get('id', 0)
    
    if 'children' in node:
        for child in node['children']:
            child_max_id = get_max_id(child)
            max_id = max(max_id, child_max_id)
    
    return max_id

def get_language_from_extension(ext):
    """Map file extensions to programming languages"""
    extension_map = {
        # Document files
        'md': 'markdown',
        'txt': 'text',
        'pdf': 'pdf',
        'doc': 'word',
        'docx': 'word',
        
        # Source code
        'py': 'python',
        'js': 'javascript',
        'jsx': 'react',
        'ts': 'typescript',
        'tsx': 'typescript',
        'html': 'html',
        'css': 'css',
        'java': 'java',
        'c': 'c',
        'cpp': 'c++',
        'h': 'c',
        'hpp': 'c++',
        'rs': 'rust',
        'go': 'golang',
        'rb': 'ruby',
        'php': 'php',
        'swift': 'swift',
        'kt': 'kotlin',
        
        # Configuration files
        'json': 'json',
        'yaml': 'yaml',
        'yml': 'yaml',
        'toml': 'toml',
        'ini': 'ini',
        'cfg': 'config',
        'conf': 'config',
        
        # Shell scripts
        'sh': 'bash',
        'bash': 'bash',
        'zsh': 'bash',
        'bat': 'batch',
        'ps1': 'powershell',
        
        # Data files
        'csv': 'csv',
        'tsv': 'tsv',
        'xml': 'xml',
        
        # Web assets
        'svg': 'svg',
        'png': 'image',
        'jpg': 'image',
        'jpeg': 'image',
        'gif': 'image',
        'webp': 'image',
        'ico': 'image',
    }
    
    return extension_map.get(ext, 'unknown')

if __name__ == "__main__":
    load_codebase_data()