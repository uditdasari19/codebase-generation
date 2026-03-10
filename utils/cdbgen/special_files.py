##################
# Implementation of special files
##################
import copy
from models import call_llm

def implement_special_file(file_node, dag, user_prompt, folder_structure):
    fn_lower = file_node.filename.lower()
    if fn_lower in ["readme.md"]:
        implement_readme(file_node, dag, user_prompt, folder_structure)
    elif fn_lower == ".env":
        implement_env(file_node, dag, user_prompt)
    else:
        implement_install_file(file_node, dag, user_prompt)

##################
# Generate README
##################
def implement_readme(file_node, dag, user_prompt, folder_structure):
    # Create a copy of folder structure without README.md
    filtered_structure = copy.deepcopy(folder_structure)
    
    def remove_readme(structure):
        for key in list(structure.keys()):
            if isinstance(structure[key], dict):
                if "filename" in structure[key] and structure[key]["filename"].lower() == "readme.md":
                    del structure[key]
                else:
                    remove_readme(structure[key])
    
    remove_readme(filtered_structure)
    
    # Collect environment variables
    env_vars = {}
    for p, data in dag.items():
        if "analysis" in data and "env_keys" in data["analysis"]:
            env_vars.update(data["analysis"]["env_keys"])
    
    dev_prompt = f"""You are to write a README markdown file for a codebase.
    
Below is context given by the request that the codebase is filling:
{user_prompt}

This request should serve as a context-setter for the overall purpose of this codebase, 
which should be included in the README, along with run instructions and a high-level overview of the codebase
structure, key files, and how to run/use the codebase. Your README should be written
procedurally and robotically, without any use of creative or unnecessary language, 
emojis, or other non-standard content unless absolutely necessary or relevant (e.g., the
code is an emoji puzzle game). Sections in your README should also be written largely 
paragraphically, unless enumeration or bullets are needed and appropriate (they should NOT
be overused).

To write your README you will be given a "Folder structure" which shows the overall structure
of the codebase in a JSON object containing the structure and hierarchy of the codebase, as well
as file names, descriptions, summaries, and filepaths for each file in the codebase.

You will also receive a list of environment variables used by the codebase. Be sure to document
these in an appropriate section of the README, documenting the environment variables
needed for the code and what each one is for.

Be sure to find the appropriate file that enables the codebase to run and be used as intended
when writing your README.

Output your README in markdown code and nothing else.
    """
    user_text = f"""Folder structure:
{filtered_structure}

Environment Variables:
{env_vars if env_vars else 'No environment variables required.'}"""

    content = call_llm(
        developer_prompt=dev_prompt,
        user_prompt=user_text,
        reasoning_effort="high"
    )
    dag[file_node.filepath]["rawc"] = content
    dag[file_node.filepath]["analysis"] = {"rawc_lines": content.splitlines()}

##################
# Generate .env
##################
def implement_env(file_node, dag, user_prompt):
    env_keys = set()
    for p, data in dag.items():
        if "analysis" in data:
            env_analysis = data["analysis"].get("env_keys", {})
            
            # Handle env_analysis as a dictionary
            if isinstance(env_analysis, dict):
                for key in env_analysis.keys():
                    env_keys.add(key)
            # Fallback if it's unexpectedly a string
            elif isinstance(env_analysis, str):
                for line in env_analysis.split("\n"):
                    line = line.strip()
                    if line:
                        env_keys.add(line)

    dev_prompt = f"""You are to write a .env file for a codebase.
    
Below is context given by the request that the codebase is filling:
{user_prompt}

You will be given a list of environment variables that need to be defined in the .env file. If the context contains
the values for any of the actual environment keys, please use them. If not, provide placeholders in the .env file.

Output only the full contents of the .env file and nothing else. If you receive no environment variables, output
an empty string "" and nothing else.
"""

    user_text = f"Environment variables:\n{list(env_keys)}"
    content = call_llm(
        developer_prompt=dev_prompt,
        user_prompt=user_text,
        reasoning_effort="low"
    )
    dag[file_node.filepath]["rawc"] = content
    dag[file_node.filepath]["analysis"] = {"rawc_lines": content.splitlines()}

##################
# Generate install file
##################
def implement_install_file(file_node, dag, user_prompt):
    all_libraries = set()
    for p, data in dag.items():
        if "analysis" in data:
            libs_text = data["analysis"].get("general_imports","")
            for line in libs_text.split("\n"):
                line = line.strip()
                if line:
                    all_libraries.add(line)
    dev_prompt = f"""You are to write an install/dependency file for a codebase called {file_node.filename} in {file_node.programming_language}.

    You will be given a list of libraries ("Libraries needed: ...") that need to be installed in the codebase, which you should use to write your dependency file. Be sure
    to write and format it appropriately for the type of install/dependency file you are writing (and in what language).

    Output only the full contents of the install/dependency file and nothing else. If you receive no libraries, output
    an empty string "" and nothing else.
    """
    user_text = f"Libraries needed:\n{list(all_libraries)}"
    content = call_llm(
        developer_prompt=dev_prompt,
        user_prompt=user_text,
        reasoning_effort="low"
    )
    dag[file_node.filepath]["rawc"] = content
    dag[file_node.filepath]["analysis"] = {"rawc_lines": content.splitlines()}