from utils.cbimport.filetyping import should_ignore_file, is_binary_or_media_file
from utils.cbimport.get_content import analyze_file
from utils.cdbgen.filenode import FileNode
from typing import Dict, Any, List, Tuple, Set, Optional
import os
import concurrent.futures
import re

def build_codebase_structure(
    dag: Dict[str, Any], 
    empty_folders: Optional[Dict[str, str]] = None, 
    folder_only_folders: Optional[Dict[str, str]] = None
) -> Dict[str, Any]:
    """
    Build the codebase structure from the DAG and folder information.
    
    Args:
        dag: The directed acyclic graph representing the codebase
        empty_folders: Dictionary mapping empty folder paths to their descriptions
        folder_only_folders: Dictionary mapping folder-only paths to their descriptions
        
    Returns:
        A nested dictionary representing the folder structure
    """
    structure = {}
    
    # First, add all files from the DAG
    for filepath, file_info in dag.items():
        parts = filepath.split('/')
        current = structure
        
        # Navigate through the path
        for i, part in enumerate(parts):
            if i == len(parts) - 1:  # Last part (file)
                current[part] = {
                    'filename': part,
                    'filepath': filepath,
                    'description': file_info['info'].file_description,
                    'programming_language': file_info['info'].programming_language
                }
                if 'analysis' in file_info:
                    if 'overall_summary' in file_info['analysis']:
                        current[part]['summary'] = file_info['analysis']['overall_summary']
                    if 'description' in file_info['analysis']:
                        current[part]['detailed_description'] = file_info['analysis']['description']
                    if 'rawc_lines' in file_info['analysis']:
                        current[part]['rawc_lines'] = file_info['analysis']['rawc_lines']
                    # For multimodal files, we store the rawc directly instead of as lines
                    if is_binary_or_media_file(filepath) and 'rawc' in file_info:
                        current[part]['rawc'] = file_info['rawc']
            else:  # Directory
                if part not in current:
                    current[part] = {}
                current = current[part]
    
    # Add empty folders with descriptions
    if empty_folders:
        for folder_path, description in empty_folders.items():
            parts = folder_path.split('/')
            current = structure
            
            # Create the folder path
            for i, part in enumerate(parts):
                if part not in current:
                    current[part] = {}
                
                if i == len(parts) - 1:  # Last part (the empty folder)
                    # Add a marker to indicate this is intentionally an empty folder
                    current[part]["__empty_folder_info__"] = {
                        "description": description,
                        "is_empty": True
                    }
                else:
                    current = current[part]
    
    # Add folders that contain only other folders
    if folder_only_folders:
        for folder_path, description in folder_only_folders.items():
            parts = folder_path.split('/')
            current = structure
            
            # Create the folder path
            for i, part in enumerate(parts):
                if part not in current:
                    current[part] = {}
                
                if i == len(parts) - 1:  # Last part (the folder containing only folders)
                    # Only add the marker if the folder exists and doesn't already have the marker
                    if "__empty_folder_info__" not in current[part]:
                        current[part]["__folder_only_info__"] = {
                            "description": description,
                            "contains_only_folders": True
                        }
                else:
                    current = current[part]
    
    return structure

def validate_import_path(import_name: str, base_path: str, all_files: Set[str]) -> str:
    """
    Validate and resolve an import path to an actual file path.
    
    Args:
        import_name: The import name/path to validate
        base_path: The base directory path
        all_files: Set of all files in the repository
        
    Returns:
        Resolved filepath if found, empty string if not found
    """
    try:
        # Check if this is a C/C++ include with path already
        if import_name.endswith(('.h', '.hpp', '.c', '.cpp')):
            # Direct match check for C/C++ files
            if import_name in all_files:
                return import_name
                
            # Try in the same directory (for C/C++ relative includes)
            for filepath in all_files:
                if filepath.endswith('/' + import_name) or filepath == import_name:
                    return filepath
                    
            # Try common include directories
            common_include_dirs = ['include/', 'headers/', 'inc/']
            for include_dir in common_include_dirs:
                potential_path = os.path.normpath(f"{include_dir}{import_name}")
                if potential_path in all_files:
                    return potential_path
        
        # Common file extensions to try for other languages
        extensions = ['', '.py', '.js', '.ts', '.jsx', '.tsx', '.h', '.hpp', '.c', '.cpp']
        
        # Convert import to path format
        import_path = import_name.replace('.', '/')
        
        # Try different possible paths
        possible_paths = []
        
        # Try with different extensions
        for ext in extensions:
            # Direct path
            possible_paths.append(f"{import_path}{ext}")
            # With index file
            possible_paths.append(f"{import_path}/index{ext}")
            # As directory with __init__.py (Python)
            if ext == '.py':
                possible_paths.append(f"{import_path}/__init__.py")
        
        # Check each possible path
        for path in possible_paths:
            normalized_path = os.path.normpath(path)
            if normalized_path in all_files:
                return normalized_path
            
            # Try with base_path prefixed
            normalized_with_base = os.path.normpath(os.path.join(base_path, normalized_path))
            if normalized_with_base in all_files:
                return normalized_with_base
        
        return ""
    except Exception as e:
        print(f"Error validating import path for {import_name}: {str(e)}")
        return ""

import re
import os
from typing import List, Set, Optional

def detect_dependencies(filepath: str, content: str, base_path: str, all_files: Set[str]) -> List[str]:
    """
    Detect file dependencies by analyzing imports.
    
    Args:
        filepath: Path to the file being analyzed
        content: Content of the file
        base_path: Base directory path
        all_files: Set of all files in the repository
        
    Returns:
        List of resolved dependency file paths
    """
    try:
        dependencies = set()
        file_dir = os.path.dirname(filepath)
        
        # Get file extension to determine language-specific patterns
        _, ext = os.path.splitext(filepath)
        ext = ext.lower()
        
        # Cross-platform path normalization - create a mapping of normalized paths to original
        # Convert all paths to forward slashes for consistency between Windows and Linux
        normalized_all_files = {}
        for file_path in all_files:
            norm_path = file_path.replace('\\', '/')
            normalized_all_files[norm_path] = file_path
        
        # Normalize filepath and file_dir for consistency
        norm_filepath = filepath.replace('\\', '/')
        norm_file_dir = file_dir.replace('\\', '/')
        norm_base_path = base_path.replace('\\', '/')
        
        # Add trailing slash to directories if missing
        if norm_file_dir and not norm_file_dir.endswith('/'):
            norm_file_dir += '/'
        if norm_base_path and not norm_base_path.endswith('/'):
            norm_base_path += '/'
        
        # C/C++ specific dependency detection
        if ext in ['.c', '.cpp', '.h', '.hpp']:
            # Look for "quoted" includes (local files)
            include_pattern = r'#include\s+"([^"]+)"'
            for match in re.finditer(include_pattern, content):
                include_file = match.group(1)
                
                # Normalize the include path (use forward slashes)
                include_file = include_file.replace('\\', '/')
                
                # Debug output
                print(f"Found include in {norm_filepath}: {include_file}")
                
                # Try multiple resolution strategies
                resolved = False
                
                # Strategy 1: Direct path relative to file directory
                rel_path = norm_file_dir + include_file
                print(f"Trying path relative to file: {rel_path}")
                if rel_path in normalized_all_files:
                    dependencies.add(normalized_all_files[rel_path])
                    print(f"Found dependency via direct relative path: {normalized_all_files[rel_path]}")
                    resolved = True
                
                # Strategy 2: Path relative to base directory
                if not resolved:
                    base_rel_path = norm_base_path + include_file
                    print(f"Trying path relative to base: {base_rel_path}")
                    if base_rel_path in normalized_all_files:
                        dependencies.add(normalized_all_files[base_rel_path])
                        print(f"Found dependency via base relative path: {normalized_all_files[base_rel_path]}")
                        resolved = True
                
                # Strategy 3: Check if path exists directly in all_files
                if not resolved and include_file in normalized_all_files:
                    dependencies.add(normalized_all_files[include_file])
                    print(f"Found dependency via direct match: {normalized_all_files[include_file]}")
                    resolved = True
                
                # Strategy 4: Check if any path ends with the include path
                if not resolved:
                    for path in normalized_all_files:
                        if path.endswith('/' + include_file):
                            dependencies.add(normalized_all_files[path])
                            print(f"Found dependency via suffix match: {normalized_all_files[path]}")
                            resolved = True
                            break
                
                # Strategy 5: For includes with subdirectories, try searching in standard include directories
                if not resolved and '/' in include_file:
                    include_parts = include_file.split('/')
                    for path in normalized_all_files:
                        if path.endswith(include_file):
                            dependencies.add(normalized_all_files[path])
                            print(f"Found dependency via partial path match: {normalized_all_files[path]}")
                            resolved = True
                            break
                
                # Strategy 6: Last resort - try just matching the basename
                if not resolved:
                    basename = os.path.basename(include_file)
                    for path in normalized_all_files:
                        if os.path.basename(path) == basename:
                            dependencies.add(normalized_all_files[path])
                            print(f"Found dependency via basename match: {normalized_all_files[path]}")
                            resolved = True
                            break
                
                if not resolved:
                    print(f"WARNING: Could not resolve include: {include_file}")
        
        # Python dependency detection (keep your existing code)
        if ext == '.py':
            python_patterns = [
                r'from\s+([\w.]+)\s+import',
                r'import\s+([\w.]+)'
            ]
            
            for pattern in python_patterns:
                for match in re.finditer(pattern, content):
                    import_name = match.group(1)
                    
                    # Skip standard libraries
                    if '.' not in import_name or import_name.split('.')[0] in ['os', 'sys', 're', 'math', 'datetime']:
                        continue
                    
                    resolved_path = validate_import_path(import_name, base_path, all_files)
                    if resolved_path:
                        dependencies.add(resolved_path)
        
        # JavaScript/TypeScript dependency detection (keep your existing code)
        if ext in ['.js', '.jsx', '.ts', '.tsx']:
            js_patterns = [
                r'import.*from\s+[\'"]([^\'"]+)[\'"]',
                r'require\s*\(\s*[\'"]([^\'"]+)[\'"]\s*\)'
            ]
            
            for pattern in js_patterns:
                for match in re.finditer(pattern, content):
                    import_name = match.group(1)
                    
                    # Skip external packages
                    if import_name.startswith(('./', '../')) or not (import_name.startswith('@') or '/' not in import_name):
                        resolved_path = validate_import_path(import_name, file_dir, all_files)
                        if resolved_path:
                            dependencies.add(resolved_path)
        if ext == '.rs':
            # === 1. Handle `use crate::...` imports ===
            rust_crate_pattern = r'use\s+(crate(?:::[a-zA-Z0-9_]+)+)(?:::\{[^}]*\})?;'
            for match in re.finditer(rust_crate_pattern, content):
                import_path = match.group(1)
                print(f"Found Rust import in {filepath}: {import_path}")

                module_path = import_path[len("crate::"):]  # remove 'crate::'
                if '{' in module_path:
                    module_path = module_path.split('{')[0].rstrip('::')
                path_components = module_path.split('::')
                file_path = '/'.join(path_components)

                possible_paths = [
                    f"src/{file_path}.rs",
                    f"src/{file_path}/mod.rs"
                ]

                for path in possible_paths:
                    if path in normalized_all_files:
                        dependencies.add(normalized_all_files[path])
                        print(f"Resolved crate import: {normalized_all_files[path]}")
                        break

            # === 2. Handle `mod xyz;` declarations ===
            mod_pattern = r'^\s*mod\s+([a-zA-Z0-9_]+)\s*;'
            for match in re.finditer(mod_pattern, content, re.MULTILINE):
                mod_name = match.group(1)
                possible_paths = [
                    f"src/{mod_name}.rs",
                    f"src/{mod_name}/mod.rs"
                ]
                print(f"Found Rust `mod {mod_name};` in {filepath}")
                for path in possible_paths:
                    if path in normalized_all_files:
                        dependencies.add(normalized_all_files[path])
                        print(f"Resolved mod declaration: {normalized_all_files[path]}")
                        break

            # === 3. Handle `use xyz::...` (non-crate, non-std) ===
            local_use_pattern = r'^\s*use\s+([a-zA-Z_][a-zA-Z0-9_]*)::'
            for match in re.finditer(local_use_pattern, content, re.MULTILINE):
                root_module = match.group(1)
                if root_module in ['std', 'core', 'alloc', 'crate', 'super', 'self']:
                    continue

                possible_paths = [
                    f"src/{root_module}.rs",
                    f"src/{root_module}/mod.rs"
                ]
                print(f"Found local Rust use: use {root_module}::...")
                for path in possible_paths:
                    if path in normalized_all_files:
                        dependencies.add(normalized_all_files[path])
                        print(f"Resolved local use: {normalized_all_files[path]}")
                        break

       
        # Debug output
        dependency_list = list(dependencies)
        print(f"Final dependencies for {filepath}: {dependency_list}")
        return dependency_list
    except Exception as e:
        print(f"Error detecting dependencies for {filepath}: {str(e)}")
        return []

def analyze_files_concurrently(files_to_analyze: List[Tuple[str, str, str]], all_files: Set[str]) -> Dict[str, Dict]:
    """
    Analyze multiple files concurrently.
    
    Args:
        files_to_analyze: List of tuples (filepath, content, base_path)
        all_files: Set of all files in the repository
        
    Returns:
        Dictionary of analysis results
    """
    results = {}
    
    def process_file(filepath: str, content: str, base_path: str) -> Dict[str, Any]:
        try:
            # Skip files that match ignore patterns
            if should_ignore_file(filepath):
                return None
                
            # Ensure we have content
            if not content:
                print(f"Warning: Empty content for file {filepath}")
                
            # Analyze file content
            analysis_result = analyze_file(filepath, content)
            # print("Analysis result:", analysis_result)
            # Make sure programming_language is always present
            if "programming_language" not in analysis_result:
                ext = os.path.splitext(filepath)[1].lower()
                basename = os.path.basename(filepath).lower()
                
                if ext == '.md' or basename.startswith('readme'):
                    analysis_result["programming_language"] = "Markdown"
                elif ext == '.txt':
                    analysis_result["programming_language"] = "Text"
                else:
                    analysis_result["programming_language"] = "Unknown"
                
                print(f"Added missing programming_language '{analysis_result['programming_language']}' for {filepath}")
            
            # Detect dependencies
            dependencies = detect_dependencies(filepath, content, base_path, all_files)
            # print("Dependencies:", dependencies)
            # Determine the appropriate file description
            file_description = analysis_result.get('description', analysis_result.get('overall_summary', ''))
            
            # Create FileNode
            file_node = FileNode(
                filename=os.path.basename(filepath),
                filepath=filepath,
                file_description=file_description,
                programming_language=analysis_result['programming_language'],
                dependencies=dependencies
            )
            
            return {
                'info': file_node,
                'dependencies': dependencies,
                'rawc': analysis_result.get('rawc', content),  # Use extracted content for multimodal files
                'analysis': analysis_result
            }
        except Exception as e:
            print(f"Error processing {filepath}: {str(e)}")
            # Add a minimal entry for failed files
            return {
                'info': FileNode(
                    filename=os.path.basename(filepath),
                    filepath=filepath,
                    file_description=f"Error during analysis: {str(e)}",
                    programming_language="Unknown",
                    dependencies=[]
                ),
                'dependencies': [],
                'rawc': content or '',  # Keep the content even if analysis failed
                'analysis': {
                    'programming_language': 'Unknown',
                    'overall_summary': f"Error during analysis: {str(e)}",
                    'description': f"Error during analysis: {str(e)}"
                }
            }
    
    with concurrent.futures.ThreadPoolExecutor() as executor:
        future_to_file = {
            executor.submit(process_file, filepath, content, base_path): filepath
            for filepath, content, base_path in files_to_analyze
        }
        
        for future in concurrent.futures.as_completed(future_to_file):
            filepath = future_to_file[future]
            try:
                result = future.result()
                if result is not None:  # Only add non-ignored files
                    results[filepath] = result
            except Exception as e:
                print(f"Error in future completion for {filepath}: {str(e)}")
                # Add a minimal entry for failed files
                results[filepath] = {
                    'info': FileNode(
                        filename=os.path.basename(filepath),
                        filepath=filepath,
                        file_description=f"Error during future completion: {str(e)}",
                        programming_language="Unknown",
                        dependencies=[]
                    ),
                    'dependencies': [],
                    'rawc': '',
                    'analysis': {
                        'programming_language': 'Unknown',
                        'overall_summary': f"Error during future completion: {str(e)}",
                        'description': f"Error during future completion: {str(e)}"
                    }
                }
    
    return results