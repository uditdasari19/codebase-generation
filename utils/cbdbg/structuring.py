##################
# Generate File Structure Brief
##################

def generate_codebase_structure_brief(codebase_structure, indent_level=0):
    """
    Helper function to recursively generate a textual representation
    of the file structure, excluding rawc and rawc_lines.
    """
    lines = []
    indent = "  " * indent_level
    for name, data in codebase_structure.items():
        if isinstance(data, dict):
            if name == "__empty_folder_info__" or name == "__folder_only_info__":
                # These are markers for empty folders or folders with only subfolders
                # Don't display these markers, the folder has already been displayed
                continue
            elif "filename" in data and "filepath" in data:
                # This is a file
                lines.append(f"{indent}- File: {data.get('filename')} ({data.get('filepath')}) Description: {data.get('description','')}")
            else:
                # This is a folder
                # Check if it's empty, has only an empty folder marker, or has only a folder-only marker
                is_empty = len(data) == 0 or (len(data) == 1 and "__empty_folder_info__" in data)
                is_folder_only = len(data) > 0 and "__folder_only_info__" in data
                
                if is_empty:
                    desc = ""
                    if "__empty_folder_info__" in data:
                        desc = f" - {data['__empty_folder_info__'].get('description', '')}"
                    lines.append(f"{indent}+ Empty Folder: {name}{desc}")
                elif is_folder_only:
                    desc = f" - {data['__folder_only_info__'].get('description', '')}"
                    lines.append(f"{indent}+ Folder (contains only subfolders): {name}{desc}")
                else:
                    lines.append(f"{indent}+ Folder: {name}")
                    subfolder_content = generate_codebase_structure_brief(data, indent_level+1)
                    if subfolder_content:
                        lines.append(subfolder_content)
    return "\n".join(lines)