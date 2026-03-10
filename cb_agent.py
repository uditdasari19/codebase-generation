#!/usr/bin/env python3


import os
import sys
import logging
from rich.logging import RichHandler
import copy

from utils.ctorust.translator import translate_c_to_rust_with_passx
from utils.timemachine.compare_codebase import compare_codebase
from wireframe_utils import start_wireframe

VALID_KEYS = {"ABCD-1234-EF", "WXYZ-9999-QW"}  # You can later encrypt this

# Configure logging to show INFO level messages and above
logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    datefmt="[%X]",
    handlers=[RichHandler(rich_tracebacks=True)]
)

def is_first_run():
    return not os.path.exists(".license")

def validate_license(key):
    return key in VALID_KEYS

def store_license(key):
    with open(".license", "w") as f:
        f.write(key)

def read_stored_license():
    try:
        with open(".license") as f:
            return f.read().strip()
    except:
        return None

def check_license():
    if is_first_run():
        key = input("Enter your license key: ").strip()
        if validate_license(key):
            store_license(key)
        else:
            print("Invalid license key. Exiting.")
            sys.exit(1)
    else:
        stored_key = read_stored_license()
        if not validate_license(stored_key):
            print("Stored license is invalid. Exiting.")
            sys.exit(1)

check_license()




"""
MODEL PLACEHOLDER - An advanced AI-powered CLI for codebase operations

This tool provides a unified interface to various codebase management tools:
- Codebase generation (@cbg)
- Codebase debugging (@cbd)
- Codebase import (@cbi)
- Quick edit (@qe)
- Web testing (@web)
- Mac automation (@mac)
- Terminal operations (@term)
- Testing (@test)
- Semantic search (@ss)
- Question answering (@qa)
- C to Rust translation (@ctorust)
- Intelligent linting (@lint)

It can run these tools through a simple @ command syntax or via an automated agent.
"""

import os
import sys
import json
import time
import asyncio
import argparse
import tempfile
import readline
import shutil
from typing import Dict, List, Optional, Any, Union
import traceback
from pyfiglet import Figlet
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.syntax import Syntax
from rich.table import Table
from rich.text import Text
from rich.box import ROUNDED
from pydantic import BaseModel, Field
from datetime import datetime

# Import LLM models
from models import call_37_sonnet, call_llm

# Import tool modules
from cdbgen import cbgen
from cdbdbg import editcb
from cbimport import importcb as cbimport  # Corrected import name
from codebase_search import semantic_codebase_search
from quick_edit import (
    process_quick_edit as quick_edit_workflow,
)  # Corrected function name
from utils.cb_security_analyzer.helper import ensure_analyzer_running, run_dynamic_analysis
from web_agent import validate_website
# from mac_agent import run_mac_automation  # Commented out mac-specific import
from utils.terminal_tool import (
    terminal_tool as run_terminal_commands,
)  # Corrected function name
# Import terminal use agent for natural language command execution
from utils.terminal_use.terminal_use_agent import execute_nl_command
from cbtester import CBTester as CodebaseTester  # Corrected class name
from search import search_answer_with_refinement as search_codebase
from search import search_answer_with_refinement as search_and_answer
from utils.timemachine.snapshot import create_snapshot
from utils.wireframe import create_wireframe
from utils.cbac import get_completion
from utils.cbdbg.intelligent_lint import intelligent_lint_file, intelligent_lint_file_from_dag  # Import intelligent linting

# Import utility modules
from utils.watcher import start_watcher, stop_watcher, update_config, is_watcher_running

import subprocess

async def handle_mcp_server(server_name):
    try:
        cmd = [
            "python",
            "utils/cbmcp/mcp_client.py",
            "--servers",
            server_name,
            "--debug",
            "--config",
            "utils/cbmcp/config.json"
        ]
        process = await asyncio.create_subprocess_exec(*cmd)
        await process.wait()
    except Exception as e:
        print(f"Failed to run MCP server {server_name}: {e}")



def write_to_file(message):
    with open("logs.txt", "a") as log_file:
        log_file.write(f"{message}\n")


# Define a function that replicates the expected behavior of ensure_embeddings
def ensure_embeddings(directory):
    """
    Ensure that embeddings are up to date for the given directory.
    This is a stub function that replaces the missing function from auto_index.
    """
    print(f"Ensuring embeddings are up to date for {directory}...")
    # In a real implementation, this would call semantic search indexing
    # but we'll just log for now since the actual implementation is missing
    return


def perform_undo(multiplier=1):
    """
    Undo the last action by restoring to a previous snapshot.

    Args:
        multiplier: Number of undo steps to perform (default 1)

    Returns:
        A message indicating the result of the undo operation
    """
    if not session_state["current_codebase_dir"]:
        return "Error: No codebase directory set. Import or generate a codebase first."

    if not session_state["undo_stack"]:
        return "Error: No snapshots available to undo to."
        
    # Import required modules
    try:
        from utils.timemachine import create_snapshot
        import copy
        import shutil
        import os
    except ImportError as e:
        return f"Error: Could not import required modules: {str(e)}"

    # Limit multiplier to available snapshots
    actual_multiplier = min(multiplier, len(session_state["undo_stack"]))

    if actual_multiplier < multiplier:
        warning = f"\nWarning: Only {actual_multiplier} snapshots available, limited undo to that number."
    else:
        warning = ""

    # Create a snapshot of the current state for the redo stack
    current_snapshot_id = create_snapshot(session_state["current_codebase_dir"], force=True)
    current_snapshot_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 
                                       "timemachine_logs", f"{current_snapshot_id}")
    
    current_state = {
        "codebase_dag": copy.deepcopy(session_state["codebase_dag"]),
        "codebase_structure": copy.deepcopy(session_state["codebase_structure"]),
        "snapshot_dir": current_snapshot_dir
    }
    session_state["redo_stack"].append(current_state)

    # Get the snapshots to pop based on multiplier
    snapshots_to_pop = []
    for _ in range(actual_multiplier - 1):
        if session_state["undo_stack"]:
            snapshots_to_pop.append(session_state["undo_stack"].pop())
    
    # This is the snapshot we'll actually restore to
    if session_state["undo_stack"]:
        snapshot_to_restore = session_state["undo_stack"].pop()
    else:
        return "Error: No more snapshots available to undo to."
    
    # Add the intermediate snapshots to the redo stack (in reverse order)
    for snapshot in reversed(snapshots_to_pop):
        session_state["redo_stack"].append(snapshot)

    try:
        # Custom implementation to copy files from snapshot directory to current directory
        source_dir = snapshot_to_restore["snapshot_dir"]
        target_dir = session_state["current_codebase_dir"]
        
        # First, remove all contents from the target directory except hidden files/folders
        for item in os.listdir(target_dir):
            if not item.startswith('.'):  # Skip hidden files/folders
                item_path = os.path.join(target_dir, item)
                if os.path.isdir(item_path):
                    shutil.rmtree(item_path)
                else:
                    os.remove(item_path)
        
        # Now copy all contents from source to target
        for item in os.listdir(source_dir):
            source_item = os.path.join(source_dir, item)
            target_item = os.path.join(target_dir, item)
            
            if os.path.isdir(source_item):
                shutil.copytree(source_item, target_item, dirs_exist_ok=True)
            else:
                shutil.copy2(source_item, target_item)
        
        # Restore the DAG and structure from our snapshot
        session_state["codebase_dag"] = snapshot_to_restore["codebase_dag"]
        session_state["codebase_structure"] = snapshot_to_restore["codebase_structure"]
        
        # Get timestamp for the message
        try:
            timestamp = datetime.datetime.fromtimestamp(
                os.path.getmtime(source_dir)
            ).strftime("%Y-%m-%d %H:%M:%S")
        except:
            timestamp = "unknown time"
        
        return f"Successfully undid {actual_multiplier} action(s). Restored to snapshot from {timestamp}.{warning}"
    except Exception as e:
        return f"Error performing undo operation: {str(e)}{warning}"


def perform_redo(multiplier=1):
    """
    Redo previously undone actions.

    Args:
        multiplier: Number of redo steps to perform (default 1)

    Returns:
        A message indicating the result of the redo operation
    """
    if not session_state["current_codebase_dir"]:
        return "Error: No codebase directory set. Import or generate a codebase first."

    if not session_state["redo_stack"]:
        return "Error: No actions to redo."

    # Import required modules
    try:
        from utils.timemachine import create_snapshot
        import copy
        import shutil
        import os
    except ImportError as e:
        return f"Error: Could not import required modules: {str(e)}"

    # Limit multiplier to available redo actions
    actual_multiplier = min(multiplier, len(session_state["redo_stack"]))

    if actual_multiplier < multiplier:
        warning = f"\nWarning: Only {actual_multiplier} redo actions available, limited to that number."
    else:
        warning = ""

    # Create a snapshot of the current state for the undo stack
    current_snapshot_id = create_snapshot(session_state["current_codebase_dir"], force=True)
    current_snapshot_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 
                                       "timemachine_logs", f"{current_snapshot_id}")
    
    current_state = {
        "codebase_dag": copy.deepcopy(session_state["codebase_dag"]),
        "codebase_structure": copy.deepcopy(session_state["codebase_structure"]),
        "snapshot_dir": current_snapshot_dir
    }
    session_state["undo_stack"].append(current_state)

    # Get the snapshots to pop from redo stack based on multiplier
    redo_snapshots = []
    for _ in range(actual_multiplier - 1):
        if session_state["redo_stack"]:
            redo_snapshots.append(session_state["redo_stack"].pop())
    
    # This is the snapshot we'll actually restore to
    if session_state["redo_stack"]:
        snapshot_to_restore = session_state["redo_stack"].pop()
    else:
        return "Error: No more actions to redo."
    
    # Add the intermediate snapshots to the undo stack (in reverse order)
    for snapshot in reversed(redo_snapshots):
        session_state["undo_stack"].append(snapshot)

    try:
        # Custom implementation to copy files from snapshot directory to current directory
        source_dir = snapshot_to_restore["snapshot_dir"]
        target_dir = session_state["current_codebase_dir"]
        
        # First, remove all contents from the target directory except hidden files/folders
        for item in os.listdir(target_dir):
            if not item.startswith('.'):  # Skip hidden files/folders
                item_path = os.path.join(target_dir, item)
                if os.path.isdir(item_path):
                    shutil.rmtree(item_path)
                else:
                    os.remove(item_path)
        
        # Now copy all contents from source to target
        for item in os.listdir(source_dir):
            source_item = os.path.join(source_dir, item)
            target_item = os.path.join(target_dir, item)
            
            if os.path.isdir(source_item):
                shutil.copytree(source_item, target_item, dirs_exist_ok=True)
            else:
                shutil.copy2(source_item, target_item)
        
        # Restore the DAG and structure from our snapshot
        session_state["codebase_dag"] = snapshot_to_restore["codebase_dag"]
        session_state["codebase_structure"] = snapshot_to_restore["codebase_structure"]
        
        return f"Successfully redid {actual_multiplier} action(s).{warning}"
    except Exception as e:
        # Put the snapshots back on the redo stack if restore failed
        session_state["redo_stack"].append(snapshot_to_restore)
        for snapshot in redo_snapshots:
            session_state["redo_stack"].append(snapshot)
        # Remove the current state we just added to the undo stack
        if session_state["undo_stack"]:
            session_state["undo_stack"].pop()
        return f"Error performing redo operation: {str(e)}{warning}"


# Constants
DEFAULT_CODEBASE_DIR = os.path.join(os.getcwd(), "codebase")
CONFIG_FILE = os.path.join(os.path.expanduser("~"), ".go1_einstein_config.json")
VERSION = "1.0.0"

# Global state
session_state = {
    "current_codebase_dir": None,
    "codebase_structure": None,
    "codebase_dag": None,
    "initialized": False,
    "history": [],
    "agent_mode": False,  # Default to agent mode
    "theme": "dark",  # Default theme
    "undo_stack": [],  # Stack of snapshot IDs for undo
    "redo_stack": [],  # Stack of snapshot IDs for redo
    "uploaded_files": [],
    "uploaded_context_map": {}
}


# Models for tools
class ToolCall(BaseModel):
    """Model representing a tool call by the agent."""

    tool: str
    params: List[str]


class SessionHistory(BaseModel):
    """Model representing a user interaction and its outcome."""

    timestamp: float
    user_input: str
    tool_calls: List[ToolCall] = Field(default_factory=list)
    output: str


def save_config():
    """Save the current configuration to disk."""
    config = {
        "current_codebase_dir": session_state["current_codebase_dir"],
        "initialized": session_state["initialized"],
        "theme": session_state["theme"],
        "agent_mode": session_state["agent_mode"],
    }
    with open(CONFIG_FILE, "w") as f:
        json.dump(config, f)


def load_config():
    """Load the configuration from disk."""
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                config = json.load(f)
                session_state["current_codebase_dir"] = config.get(
                    "current_codebase_dir"
                )
                session_state["initialized"] = config.get("initialized", False)
                session_state["theme"] = config.get("theme", "dark")
                session_state["agent_mode"] = config.get("agent_mode", True)
        except Exception as e:
            print(f"Error loading config: {e}")


def initialize_codebase_dir(directory: str, auto_import=True):
    """Initialize or switch to a codebase directory."""
    # Create directory if it doesn't exist
    if not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)

    # Clear the session state
    session_state["current_codebase_dir"] = directory
    session_state["codebase_structure"] = None
    session_state["codebase_dag"] = None
    session_state["initialized"] = True

    # Create subdirectories for project artifacts
    os.makedirs(os.path.join(directory, "timemachine_logs"), exist_ok=True)
    os.makedirs(os.path.join(directory, "watcher_logs"), exist_ok=True)
    os.makedirs(os.path.join(directory, "embeddings"), exist_ok=True)

    # Update and save config
    save_config()

    console.print(f"[green]Initialized codebase directory:[/green] {directory}")

    # Automatically import the codebase if requested
    if auto_import and os.path.exists(directory):
        # Check if directory has files (not just our artifact directories)
        has_existing_files = False
        for item in os.listdir(directory):
            item_path = os.path.join(directory, item)
            if os.path.isfile(item_path) or (
                os.path.isdir(item_path)
                and item not in ["timemachine_logs", "watcher_logs", "embeddings"]
            ):
                has_existing_files = True
                break

        if has_existing_files:
            console.print(f"[yellow]Auto-importing existing codebase from {directory}...[/yellow]")
            try:
                result = cbimport(directory)
                session_state["codebase_structure"] = result.get("structure")
                session_state["codebase_dag"] = result.get("dag")
                
                console.print("[green]✅ Import completed successfully[/green]")
            except Exception as e:
                console.print(f"[red]⚠️ Auto-import failed: {str(e)}[/red]")

    return directory


# Function to parse agent output for tool calls
def parse_tool_calls(text: str) -> List[ToolCall]:
    """
    Parse tool calls from agent output, supporting both single-line and multiline formats.

    Formats supported:
    1. Single line: @tool param1 param2 param3
    2. Multiline: @tool\nparam1\nparam2\nparam3

    Returns a list of ToolCall objects.
    """
    write_to_file("parse_tool_calls called with text: " + text)
    logging.info("logging info parse_tool_calls called with text: " + text)
    console.print("console print parse_tool_calls called with text: " + text)
    tool_calls = []
    lines = text.split("\n")
    write_to_file("lines: " + str(lines))
    write_to_file("lines[0]: " + lines[0])
    current_tool = None
    current_params = []

    i = 0
    while i < len(lines):
        line = lines[i]

        # Start of a new tool call
        if line.startswith("@"):
            # If we were already processing a tool, add it to our results
            if current_tool is not None:
                # Process @up parameter that includes the user's original prompt
                for j, param in enumerate(current_params):
                    if param == "@up" and len(session_state["history"]) > 0:
                        current_params[j] = session_state["history"][-1].user_input

                tool_calls.append(ToolCall(tool=current_tool, params=current_params))
                current_params = []

            # Extract the tool name
            parts = line.split()
            current_tool = parts[0][1:]  # Remove the @ symbol

            # Single-line format: @tool param1 param2
            if len(parts) > 1:
                current_params = parts[1:]
                # We've completed this tool call
                tool_calls.append(ToolCall(tool=current_tool, params=current_params))
                current_tool = None
                current_params = []
            # Otherwise, we're in multiline mode and will process parameters in subsequent lines

        # If we're in multiline mode and this isn't a tool start, it's a parameter
        elif current_tool is not None and line:
            current_params.append(line)

        i += 1

    # Handle the case where the last tool call doesn't have a following tool
    if current_tool is not None:
        # Process @up parameter for the last tool
        for j, param in enumerate(current_params):
            if param == "@up" and len(session_state["history"]) > 0:
                current_params[j] = session_state["history"][-1].user_input

        tool_calls.append(ToolCall(tool=current_tool, params=current_params))

    return tool_calls

def write_auto_documentation(changes: str, tool_name: str, tool_inputs: list, tool_output: str) -> None:
    """
    Write auto-documentation for tool execution and changes.
    
    Args:
        changes: String containing structured format of changes made
        tool_name: Name of the tool that was executed
        tool_inputs: List of input parameters passed to the tool
        tool_output: Output returned by the tool execution
    """
    import os
    import uuid
    
    # Create .auto_documentation directory if it doesn't exist
    auto_doc_dir = os.path.join(session_state["current_codebase_dir"], ".auto_documentation")
    os.makedirs(auto_doc_dir, exist_ok=True)
    
    # Generate unique filename
    doc_file = os.path.join(auto_doc_dir, f"{tool_name}_{str(uuid.uuid4())}.txt")
    
    # Generate report using O3 mini model
    prompt = f"""Please generate a clear and readable report about the changes made by this tool execution.
    Include the following information in a well-structured format:
    
    Tool: {tool_name}
    Inputs: {' '.join(tool_inputs)}
    Output: {tool_output}
    
    Changes detected in codebase:
    {changes}
    
    Please analyze these changes and provide:
    1. A summary of what the tool did
    2. The specific modifications made
    3. Any potential impact on the codebase
    """
    
    report = call_llm(prompt, "", "low")
    
    # Format the documentation content
    doc_content = f"""
    {report}
    """

    # Write documentation to file
    with open(doc_file, "w") as f:
        f.write(doc_content)
    
    logging.info(f"Auto-documentation written to {doc_file}")

# Function to execute a tool call
async def execute_tool_call(tool_call: ToolCall) -> str:
    """Execute a specified tool call and return the output."""
    logging.info(f"Executing tool call: {tool_call}")
    tool = tool_call.tool
    params = tool_call.params
    params_str = " ".join(params)

    try:
        # Check if a codebase directory is set (required for most operations)
        if not session_state["current_codebase_dir"] and tool not in [
            "cbi",
            "help",
            "exit",
            "ctorust",
            "toggle"
        ]:
            logging.error(
                f"No codebase directory set. Use @cbi <path> to import or initialize a codebase."
            )
            return "Error: No codebase directory set. Use @cbi <path> to import or initialize a codebase."

        # Execute the appropriate tool based on the tag
        if tool == "cbg":
            # Codebase generation
            if not params:
                return "Error: Missing prompt parameter for @cbg"

            # Create snapshot before generation if we have an existing codebase
            if session_state["codebase_structure"]:
                import copy
                snapshot_id = create_snapshot(session_state["current_codebase_dir"], force=True)
                snapshot_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "timemachine_logs", f"{snapshot_id}")    
                snapshot_entry = {
                    "codebase_dag": copy.deepcopy(session_state["codebase_dag"]),
                    "codebase_structure": copy.deepcopy(session_state["codebase_structure"]),
                    "snapshot_dir": snapshot_dir
                } 
                session_state["undo_stack"].append(snapshot_entry)  
                session_state["redo_stack"].clear()
            
            result = cbgen(
                user_prompt=params_str, output_dir=session_state["current_codebase_dir"]
            )

            # Update session state with new codebase structure
            session_state["codebase_structure"] = result.get("structure")
            session_state["codebase_dag"] = result.get("dag")

            changes = compare_codebase(session_state["current_codebase_dir"], snapshot_dir)
            write_auto_documentation(changes, tool, params, None)

            # Create embeddings for search
            ensure_embeddings(session_state["current_codebase_dir"])

            # Auto-create a wireframe visualization
            try:
                url = create_wireframe(
                    codebase_dir=session_state["current_codebase_dir"],
                    auto_open=True,
                    watch=True,
                )
                wireframe_msg = f"\nWireframe visualization created and opened in your browser at {url}"
            except Exception as e:
                wireframe_msg = (
                    f"\nNote: Could not create wireframe visualization: {str(e)}"
                )

            return (
                f"Generated codebase saved to {session_state['current_codebase_dir']}\n"
                + json.dumps(
                    result.get("stats", {"message": "Stats not available"}), indent=2
                )
                + wireframe_msg
            )
        elif tool == "cbra":
            status = ensure_analyzer_running()
            logging.info(status['message'])

            # Run analysis
            result = run_dynamic_analysis(params_str)
            if result['status'] == 'pending':
                logging.info(f"Analysis started! Report will be saved to: {result['report_path']}")
                write_auto_documentation(None, tool, params, f"Analysis started! Report will be saved to: {result['report_path']}")
                logging.info("Analysis is running in the background.")
                logging.info(f"You can check the status using:")
                logging.info(f"  - Report file: {result['report_path']}")
                logging.info(f"  - Error file: {result['report_path']}.error")
            else:
                logging.info(f"Analysis failed: {result['message']}") 
        elif tool == "cbdag":
            # Create a deep copy of the DAG to avoid modifying the original
            import copy
            dag_copy = copy.deepcopy(session_state["codebase_dag"])
            # Remove rawc and rawc_lines from each file entry
            for file_path in dag_copy:
                if "rawc" in dag_copy[file_path]:
                    del dag_copy[file_path]["rawc"]
                if "analysis" in dag_copy[file_path] and "rawc_lines" in dag_copy[file_path]["analysis"]:
                    del dag_copy[file_path]["analysis"]["rawc_lines"]
            write_to_file(f"DAG copy: {dag_copy}")
            write_auto_documentation(None, tool, params, f"DAG copy: {dag_copy}")
            return str(dag_copy)
        elif tool == "cbd":
            logging.info("cbd tool called")
            # Codebase debugging/editing
            if not params:
                logging.info("No params for cbd tool")
                return "Error: Missing prompt parameter for @cbd"

            if (
                not session_state["codebase_structure"]
                or not session_state["codebase_dag"]
            ):
                logging.info("No codebase structure available. Generate or import a codebase first.")
                return "Error: No codebase structure available. Generate or import a codebase first."
            

            # Create snapshot before editing
            import copy
            snapshot_id = create_snapshot(session_state["current_codebase_dir"], force=True)
            snapshot_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "timemachine_logs", f"{snapshot_id}") 
            snapshot_entry = {
                "codebase_dag": copy.deepcopy(session_state["codebase_dag"]),
                "codebase_structure": copy.deepcopy(session_state["codebase_structure"]),
                "snapshot_dir": snapshot_dir
            } 
            session_state["undo_stack"].append(snapshot_entry) 
            session_state["redo_stack"].clear()        
            logging.info("Coding Directory = " + session_state["current_codebase_dir"])
            
            # Edit the codebase
            result, final_dag, final_structure = editcb(
                dag=session_state["codebase_dag"],
                codebase_structure=session_state["codebase_structure"],
                user_edit_prompt=params_str,
                output_dir=session_state["current_codebase_dir"],
                base_dir=session_state["current_codebase_dir"]
            )
            # Update session state with new codebase structure
            session_state["codebase_structure"] = final_structure
            session_state["codebase_dag"] = final_dag
            # Compare codebase and execute changes
            if session_state["enable_timemachine_undo"]:
                from utils.timemachine.compare_codebase import compare_codebase_and_execute_changes
                
                all_changes_accepted = compare_codebase_and_execute_changes(session_state["current_codebase_dir"], snapshot_dir)
                
                if not all_changes_accepted:
                    from cbimport import importcb
                    result = importcb(session_state["current_codebase_dir"], decisive_mode=True)
                    session_state["codebase_structure"] = result.get("structure")
                    session_state["codebase_dag"] = result.get("dag")            

            # Update session state with modified codebase
            # Note: The structure and dag are updated in-place by editcb

            # Update embeddings for search
            ensure_embeddings(session_state["current_codebase_dir"])
            changes = compare_codebase(session_state["current_codebase_dir"], snapshot_dir)
            write_auto_documentation(changes, tool, params, None)
            # Auto-create or update wireframe visualization
            wireframe_msg = ""
            try:
                url = create_wireframe(
                    codebase_dir=session_state["current_codebase_dir"],
                    auto_open=True,
                    watch=True,
                )
                wireframe_msg = f"\nWireframe visualization created and opened in your browser at {url}"
            except Exception as e:
                wireframe_msg = (
                    f"\nNote: Could not create wireframe visualization: {str(e)}"
                )

            return (
                f"Edited codebase in {session_state['current_codebase_dir']}\n"
                + str(result)
                + wireframe_msg
            )

        elif tool == "mcp":
            if not params:
                return("[ERROR] Please provide an MCP server name. Example: @mcp brave-search")
            server_name = params[0]
            print(f"[AGENT] Connecting to MCP server: {server_name}")
            await handle_mcp_server(server_name)
            return "Started MCP server '{server_name}'"

        elif tool == "ssa":
            # Static Security Analysis
            if not params:
                return "Error: Missing file parameter for @ssa. Usage: @ssa <file_path>"
            file_path = params[0]
            logging.info(f"Running security analysis on {file_path}")
            # Combine with current codebase directory
            if not os.path.isabs(file_path):
                file_path = os.path.join(session_state["current_codebase_dir"], file_path)
            

            
            # Check if file exists
            if not os.path.exists(file_path):
                return f"Error: File not found: {file_path}"
            
            try:
                # Import the SemgrepClaudeAnalyzer
                from utils.cb_security_analyzer.static_analyzer_util import SemgrepClaudeAnalyzer
                
                # Get API key from environment or config
                api_key = os.getenv("ANTHROPIC_API_KEY")
                if not api_key:
                    return "Error: ANTHROPIC_API_KEY not found in environment variables"
                
                # Create analyzer with default config
                analyzer = SemgrepClaudeAnalyzer(api_key=api_key)
                logging.info(f"Running security analysis on {file_path}")
                # Run analysis
                analysis = analyzer.analyze_file(file_path)
                logging.info(f"Security analysis completed for {file_path}\n\n{analysis}")
                write_auto_documentation(None, tool, params, f"Security analysis completed for {file_path}\n\n{analysis}")
                return f"Security analysis completed for {file_path}\n\n{analysis}"
                
            except Exception as e:
                import traceback
                return f"Error executing static security analysis: {str(e)}\n{traceback.format_exc()}"
        

        elif tool == "cbi":
            # Codebase import
            if not params:
                # If no params, use current directory
                import_path = os.getcwd()
            else:
                import_path = params[0]

                # Expand ~ if present
                if import_path.startswith("~"):
                    import_path = os.path.expanduser(import_path)

                # Make absolute if relative
                if not os.path.isabs(import_path):
                    import_path = os.path.abspath(import_path)

            # Initialize or switch to the codebase directory
            initialize_codebase_dir(import_path)

            # Import the codebase
            result = cbimport(import_path)

            
            # Also update session state
            session_state["codebase_structure"] = result.get("structure") 
            session_state["codebase_dag"] = result.get("dag")

            # Create embeddings for search
            ensure_embeddings(session_state["current_codebase_dir"])
            write_auto_documentation(None, tool, params, f"Imported codebase from {import_path}")

            # Auto-create a wireframe visualization
            wireframe_msg = ""
            try:
                url = create_wireframe(
                    codebase_dir=session_state["current_codebase_dir"],
                    auto_open=True,
                    watch=True,
                )
                wireframe_msg = f"\nWireframe visualization created and opened in your browser at {url}"
            except Exception as e:
                wireframe_msg = (
                    f"\nNote: Could not create wireframe visualization: {str(e)}"
                )

            return (
                f"Imported codebase from {import_path}\n"
                + json.dumps(
                    result.get("stats", {"message": "Stats not available"}), indent=2
                )
                + wireframe_msg
            )

        elif tool == "qe":
            # Quick edit
            if not params:
                return "Error: Missing prompt parameter for @qe"

            if (
                not session_state["codebase_structure"]
                or not session_state["codebase_dag"]
            ):
                return "Error: No codebase structure available. Generate or import a codebase first."

            # Create snapshot before quick edit
            import copy
            snapshot_id = create_snapshot(session_state["current_codebase_dir"], force=True)
            snapshot_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "timemachine_logs", f"{snapshot_id}")
            snapshot_entry = {
                "codebase_dag": copy.deepcopy(session_state["codebase_dag"]),
                "codebase_structure": copy.deepcopy(session_state["codebase_structure"]),
                "snapshot_dir": snapshot_dir
            } 
            session_state["undo_stack"].append(snapshot_entry)  
            session_state["redo_stack"].clear() 

            # Perform quick edit
            logging.info(snapshot_id)
            
            result, final_dag, final_structure = quick_edit_workflow(
                edit_prompt=params_str,
                codebase_structure=session_state["codebase_structure"],
                dag=session_state["codebase_dag"],
                base_dir=session_state["current_codebase_dir"],
            )

            # Update session state with new codebase structure
            session_state["codebase_structure"] = final_structure
            session_state["codebase_dag"] = final_dag
            
            # Compare codebase and execute changes
            if session_state["enable_timemachine_undo"]:
                from utils.timemachine.compare_codebase import compare_codebase_and_execute_changes
                
                all_changes_accepted = compare_codebase_and_execute_changes(session_state["current_codebase_dir"], snapshot_dir)
                
                if not all_changes_accepted:
                    from cbimport import importcb
                    result = importcb(session_state["current_codebase_dir"], decisive_mode=True)
                    session_state["codebase_structure"] = result.get("structure")
                    session_state["codebase_dag"] = result.get("dag")
                
            

            # Update embeddings for search
            ensure_embeddings(session_state["current_codebase_dir"])
            changes = compare_codebase(session_state["current_codebase_dir"], snapshot_dir)
            write_auto_documentation(changes, tool, params, None)
            # Auto-create or update wireframe visualization
            wireframe_msg = ""
            try:
                url = create_wireframe(
                    codebase_dir=session_state["current_codebase_dir"],
                    auto_open=True,
                    watch=True,
                )
                wireframe_msg = f"\nWireframe visualization created and opened in your browser at {url}"
            except Exception as e:
                wireframe_msg = (
                    f"\nNote: Could not create wireframe visualization: {str(e)}"
                )

            return (
                f"Quick edit completed in {session_state['current_codebase_dir']}\n"
                + str(result)
                + wireframe_msg
            )

        elif tool == "up":
            if not params:
                return "Error: Please provide at least one file path to upload."

            from models import extract_text_with_mistral_ocr, call_pixtral

            uploaded_files = []
            for file_path in params:
                if not os.path.exists(file_path):
                    uploaded_files.append(f"[red]File not found:[/red] {file_path}")
                    continue

                try:
                    ext = os.path.splitext(file_path)[1].lower()
                    if ext in [".pdf", ".docx", ".txt"]:
                        text = extract_text_with_mistral_ocr(file_path)

                    elif ext in [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"]:
                        text = call_pixtral("Describe the image and extract useful content.", image_paths=[file_path])

                    elif ext in [".mp4", ".avi", ".mov", ".wmv", ".flv", ".mkv"]:
                        text = call_pixtral("Describe what's happening in this video.", video_path=file_path)
                       
                    else:
                        raise Exception(f"Unsupported file type: {ext}")
                        
                    session_state["uploaded_files"].append(file_path)
                    session_state["uploaded_context_map"][file_path] = text
                    uploaded_files.append(f"[green]Uploaded:[/green] {file_path}")
                except Exception as e:
                    uploaded_files.append(f"[red]Failed:[/red] {file_path} → {str(e)}")

            return "\n".join(uploaded_files)


        elif tool == "web":
            # Web agent for testing
            if not params:
                return "Error: Missing URL parameter for @web"

            url = params[0]
            user_prompt = (
                " ".join(params[1:])
                if len(params) > 1
                else "Validate all basic functionality of this site"
            )

            # Run the web agent with the current codebase directory
            results = await validate_website(
                url=url,
                user_prompt=user_prompt,
                codebase_dir=session_state["current_codebase_dir"],
            )

            # Format results
            output = "\n=== Website Validation Results ===\n"
            for i, result in enumerate(results.results):
                output += f"\n--- Task {i+1}: {result.task_description} ---\n"
                output += f"Completed: {result.completed}\n"
                output += f"End State Reached: {result.end_state_reached}\n"

                # Truncate observations if very long
                max_chars = 1000
                observations = result.observations
                if len(observations) > max_chars:
                    observations = observations[:max_chars] + "... [truncated]"
                output += f"Observations: {observations}\n"

            # Summary statistics
            completed_count = sum(1 for r in results.results if r.completed is True)
            end_state_count = sum(
                1 for r in results.results if r.end_state_reached is True
            )

            output += f"\n=== Summary ===\n"
            output += f"Tasks Completed: {completed_count}/{len(results.results)}\n"
            output += f"End States Reached: {end_state_count}/{len(results.results)}\n"
            if len(results.results) > 0:
                output += f"Overall Success Rate: {end_state_count/len(results.results)*100:.1f}%\n"

            return output

        elif tool == "mac":
            # Mac automation agent
            if not params:
                return "Error: Missing task parameter for @mac"

            # Run the mac agent
            results = await run_mac_automation(task=params_str)

            # Format results
            output = "\n=== Mac Automation Results ===\n"
            for i, result in enumerate(results.results):
                output += f"\n--- Task {i+1}: {result.task_description} ---\n"
                output += f"Completed: {result.completed}\n"

                # For destructive actions, display the warning
                if "Destructive action. Will not comply." in result.observations:
                    output += "WARNING: Task contained potentially destructive actions and was blocked.\n"
                else:
                    # Truncate observations if very long
                    max_chars = 1000
                    observations = result.observations
                    if len(observations) > max_chars:
                        observations = observations[:max_chars] + "... [truncated]"
                    output += f"Observations: {observations}\n"

            # Summary statistics
            completed_count = sum(1 for r in results.results if r.completed is True)

            output += f"\n=== Summary ===\n"
            output += f"Tasks Completed: {completed_count}/{len(results.results)}\n"
            if len(results.results) > 0:
                output += f"Overall Success Rate: {completed_count/len(results.results)*100:.1f}%\n"

            return output

        elif tool == "term":
            # Terminal tool
            if not params:
                return "Error: Missing command parameter for @term"

            # Run the terminal command using the terminal use agent
            logging.info(f"Running terminal command: {params_str}")
            result = execute_nl_command(params_str)
            write_auto_documentation(None, tool, params, result.get('output', result.get('error', "No output received")))
            # Return the output or error message
            return result.get('output', result.get('error', "No output received"))

        elif tool == "test":
            # Codebase tester
            if (
                not session_state["codebase_structure"]
                or not session_state["codebase_dag"]
            ):
                return "Error: No codebase structure available. Generate or import a codebase first."

            # Initialize tester with codebase info
            tester = CodebaseTester(
                codebase_dir=session_state["current_codebase_dir"],
                codebase_structure=session_state["codebase_structure"],
                dag=session_state["codebase_dag"],
            )

            # If no params, run all tests
            if not params:
                result = tester.run_all_tests()
                return str(result)

            # Otherwise, run specific test with prompt
            result = tester.test_prompt(params_str)
            return str(result)

        elif tool == "ss":
            # Semantic search
            if not params:
                return "Error: Missing query parameter for @ss"

            if not session_state["current_codebase_dir"]:
                return "Error: No codebase directory set. Import or generate a codebase first."
            # Do not need a snapshot here as the search is semantic and does not change the codebase
            create_snapshot(session_state["current_codebase_dir"], force=True)
            
            
            # Run the search
            results = semantic_codebase_search(params_str)
            logging.info("Results from Codebase Search: " + results)
            write_auto_documentation(None, tool, params, results)
            return results

        elif tool == "qa":
            # Question answering
            if not params:
                return "Error: Missing question parameter for @qa"

            if not session_state["current_codebase_dir"]:
                return "Error: No codebase directory set. Import or generate a codebase first."

            # Ensure embeddings are up to date
            ensure_embeddings(session_state["current_codebase_dir"])

            # Get answer
            answer = search_and_answer(
                params_str, session_state["current_codebase_dir"]
            )

            write_auto_documentation(None, tool, params, f"Q: {params_str}\n\nA: {answer}")

            return f"Q: {params_str}\n\nA: {answer}"

        elif tool == "cbac":
            if not params or len(params) < 2:
                return "Error: Missing code context parameter for @cbac"

            file_path = params[0]
            code_context = "\n".join(params[1:])
            completion = ""
            try:
                dag = session_state["codebase_dag"]
                file_summary = get_file_summary(dag, file_path)
                codebase_summary = get_codebase_summary(dag)
                completion = get_completion(
                    code_context, file_summary, codebase_summary
                )
                write_auto_documentation(None, tool, params, f"Codebase auto-completion: {completion}")
            except Exception as e:
                logging.error(f"Error in auto-completion: {str(e)}")
                completion = f"Error in auto-completion: {str(e)}"
            return completion

        elif tool == "ctorust":
            # C to Rust translation
            if not params:
                return "Error: Missing folder path parameter for @ctorust"

            folder_path = params_str

            # Expand ~ if present
            if folder_path.startswith("~"):
                folder_path = os.path.expanduser(folder_path)

            # Make absolute if relative
            if not os.path.isabs(folder_path):
                folder_path = os.path.abspath(folder_path)

            # Check if folder exists
            if not os.path.exists(folder_path):
                return f"Error: Folder not found at path: {folder_path}"

            try:
                result = translate_c_to_rust_with_passx(folder_path, 5)
                write_auto_documentation(None, tool, params, f"C to Rust translation result:\n{result}")
                return result
            except Exception as e:
                logging.error(f"Error during C to Rust translation: {str(e)}")
                return f"Error during C to Rust translation: {str(e)}"

        elif tool == "lint":
            # Intelligent linting
            if not params:
                return "Error: Missing file path parameter for @lint"

            file_path = params[0]
            
            # Expand ~ if present
            if file_path.startswith("~"):
                file_path = os.path.expanduser(file_path)

            # Make absolute if relative
            if not os.path.isabs(file_path):
                file_path = os.path.abspath(file_path)

            # Check if file exists
            if not os.path.exists(file_path):
                return f"Error: File not found at path: {file_path}"

            try:
                logging.info(f"Running intelligent linting on file: {file_path}")
                if session_state["codebase_dag"]:
                    success, message = intelligent_lint_file_from_dag(
                        file_path=file_path,
                        dag=session_state["codebase_dag"],
                        codebase_structure=session_state["codebase_structure"]
                    )
                else:
                    # Try to detect language from file extension if no DAG available
                    success, message = intelligent_lint_file(file_path, None)
                
                if success:
                    write_auto_documentation(None, tool, params, f"Successfully linted {file_path}:\n{message}")
                    return f"Successfully linted {file_path}:\n{message}"
                else:
                    return f"Error linting {file_path}: {message}"
            
            except Exception as e:
                logging.error(f"Error during intelligent linting: {str(e)}")
                return f"Error during intelligent linting: {str(e)}"
        elif tool == "help":
            # Help information
            return """

MODEL PLACEHOLDER Command Reference:

@cbg <prompt>                  - Generate a codebase using prompt
@cbra <url>                    - Run dynamic security analysis on a website
@cbd <prompt>                  - Debug/edit a codebase using prompt
@cbi [path]                    - Import a codebase (default: current dir)
@qe <prompt>                   - Make quick edits to codebase (use specific file paths/regex when possible)
@web <url> [prompt]            - Test a website or HTML file (supports direct file paths)
                                 For multi-line input, type backslash (\\) at end of line for a new line
@mac <task>                    - Run macOS automation (specify detailed steps)
                                 For multi-line input, type backslash (\\) at end of line for a new line
@term <command>                - Run terminal commands (include all flags/options)
                                 For multi-line input, type backslash (\\) at end of line for a new line
@test [prompt]                 - Test codebase (all tests or specific test patterns)
@ss <query>                    - Semantic search in codebase (natural language search)
                                 For multi-line search, type backslash (\\) at end of line to refine your search
@sa <queries>                  - Run multiple independent semantic searches
                                 For multi-line input, type backslash (\\) at end of line for separate queries
@ssa <file_path>               - Static security analysis of a file
@qa <question>                 - Question answering about codebase (provides context-aware answers)
@cbac <code_context>           - Auto-complete code based on current context (may take 10-15s)
@cbdag                        - Show the codebase DAG
@ctorust <c_file_path>         - Translate C code to Rust (provide path to .c file)
@lint <file_path>              - Run intelligent linting on a file
@undo [n]                      - Undo the last n changes (default: 1)
@redo [n]                      - Redo the last n undone changes (default: 1)
@help                          - Show this help
@exit                          - Exit the program
@toggle                        - Toggle between agent and direct mode

Special parameters:
@up                           - Use the original user prompt

Example: @cbg @up             - Generate codebase using the user's original prompt
Example: @cbra https://example.com - Run dynamic security analysis on a website
Example: @cbd Fix bug in user authentication - Debug with specific instructions
Example: @undo 3              - Undo the last 3 changes
"""

        elif tool == "exit":
            # Exit
            print("Exiting MODEL PLACEHOLDER...")
            sys.exit(0)

        elif tool == "toggle":
            # Toggle between agent and direct mode
            session_state["agent_mode"] = not session_state["agent_mode"]
            mode = "Agent" if session_state["agent_mode"] else "Direct"
            return f"Switched to {mode} mode"

        elif tool == "undo":
            # Undo the last change(s)
            multiplier = 1
            if params and params[0].isdigit():
                try:
                    multiplier = int(params[0])
                except ValueError:
                    return "Error: Invalid multiplier for undo. Must be a positive integer."

                if multiplier <= 0:
                    return "Error: Multiplier must be a positive integer."

            return perform_undo(multiplier)

        elif tool == "redo":
            # Redo the last undone change(s)
            multiplier = 1
            if params and params[0].isdigit():
                try:
                    multiplier = int(params[0])
                except ValueError:
                    return "Error: Invalid multiplier for redo. Must be a positive integer."

                if multiplier <= 0:
                    return "Error: Multiplier must be a positive integer."

            return perform_redo(multiplier)

        else:
            return f"Error: Unknown tool '{tool}'"

    except Exception as e:
        # Capture the full traceback for debugging
        tb = traceback.format_exc()
        return f"Error executing {tool}: {str(e)}\n\nTraceback:\n{tb}"


# Function to process user input through the MODEL PLACEHOLDER agent
async def process_with_agent(user_input: str) -> str:
    logging.info("process_with_agent called with user_input: " + user_input)
    """Process user input with MODEL PLACEHOLDER agent and execute resulting tool calls or return conversational responses."""
    # Build the system prompt with tool documentation
    system_prompt = """
You are MODEL PLACEHOLDER, an advanced AI assistant for codebase operations.
Your purpose is to help users manage codebases through various specialized tools.

# AVAILABLE TOOLS

You can invoke tools by outputting lines that start with @ followed by the tool name and parameters.
Each tool call must be on its own line. You can call multiple independent tools in a single response.

## PRIMARY TOOLS:

@cbg <prompt>                  - Generate a codebase using prompt
@cbra <url>                    - Run dynamic security analysis on a website
@cbd <prompt>                  - Debug/edit a codebase using prompt
@cbi [path]                    - Import a codebase (default: current dir)
@ss <query>                    - Semantic search in codebase (natural language search)
@qe <prompt>                   - Make quick edits to codebase (supports regex and semantic search)
@up <file_paths>               - Upload files (PDF/Image/Video) as background context
@mcp <server_name>             - General purpose query not related to code, use sparingly as this is compute heavy
@cbac <code_context>           - Auto-complete code based on current context (may take 10-15s)
@cbdag                        - Show the codebase DAG
@ssa <file_path>               - Static security analysis of a file
@term <command>                - Run terminal commands (include all flags/options)
@ctorust <c_file_path>         - Translate C code to Rust (provide path to .c file)
@lint <file_path>              - Run intelligent linting on a file
@toggle                        - Toggle between agent and direct mode

@help                          - Show this help
@exit                          - Exit the program

## SPECIAL PARAMETERS:

@up                           - Use the original user prompt

Example: @cbg @up             - Generate codebase using the user's original prompt
# TOOL USAGE GUIDELINES:

1. WHEN TO USE EACH TOOL:
   - @cbg: For generating a new codebase from scratch based on requirements
   - @cbra: For running dynamic security analysis on a website
   - @cbd: For complex, conceptual changes affecting multiple files or components
   - @cbi: To import an existing codebase from the filesystem
   - @qe: For simple, focused edits that don't require extensive codebase knowledge
        * Use specific file paths when possible (e.g., @qe Update the error handling in utils/error.js)
        * Include regex patterns when targeting specific code (e.g., @qe Replace all instances of 'oldFunction\(' with 'newFunction(' in src/)
        * Mention specific line numbers if known (e.g., @qe Fix the bug at line 42 in main.py)
   - @up: To upload documents (PDF/DOCX/TXT), images (JPG/PNG), or videos (MP4) as background context.
        * These files will be processed using Mistral OCR or Pixtral and included in the prompt.
        * Example: @up /mnt/d/docs/file.pdf /mnt/d/images/image.jpg
   - @cbac: For auto-completing code based on the current context (note: may take 10-15 seconds to complete)
        * Provide the code context up to the cursor position (e.g., @cbac def hello_world():)
        * Returns predicted code continuation with confidence score
   - @cbdag: For showing the codebase DAG
        * Returns a detailed DAG of the codebase
   - @ssa: For static security analysis of a file
        * Provide the file path relative to the current codebase directory (e.g., @ssa utils/error.py)
        * Returns a detailed security analysis of the file
   - @ctorust: For translating C code to Rust (provide path to .c file)
        * Returns translated Rust code
   - @term: For running terminal commands (include all flags/options)
   - @toggle: Toggle between agent and direct mode
   - @mcp: To dynamically connect to specific MCP servers like brave-search, e2b, etc.

2. OUTPUT FORMAT OPTIONS:

   Option 1: Conversational Response (for questions and information requests)
   - You can respond conversationally without any tool calls
   - This is appropriate for answering questions about the codebase, explaining concepts, or providing guidance
   - First use search tools like @ss or @qa to gather information if needed, then respond with your insights

   Option 2: Tool Execution (for actions and operations)
   - Single-line format: "@toolname parameter1 parameter2 etc."
   - Multi-line format: 
     ```
     @toolname
     parameter1
     parameter2
     parameter3
     ```
   - You can include multiple tool calls in a single response for independent operations
   - Include explanations before or after tool calls to help the user understand your reasoning
   
   Note: The user can input multi-line commands by typing a backslash (\) at the end of a line to add a new line.

3. SPECIAL TOOL FORMATS:

   - @toggle: Toggle between agent and direct mode
4. KEY RESTRICTIONS:
   - Only ONE codebase can be imported or generated per session
   - The structure and dag are automatically passed to tools that need them
   - Only include ONE instance of each complex tool (cbg, cbd, cbi) per response

5. ERROR HANDLING:
   - If a tool call fails, try to understand the error and suggest alternatives
   - Do NOT retry the exact same failed command repeatedly

6. TESTING & ITERATIVE DEBUGGING:
   - You should automatically test after making changes to a codebase
   - Use @test after @cbg, @cbd, or @qe operations
   - Use @term for running specific commands when needed

# CURRENT SESSION STATE:
"""

    # Add current session state to the system prompt
    system_prompt += f"""
Current codebase directory: {session_state["current_codebase_dir"] or "Not set"}
Codebase initialized: {session_state["initialized"]}
Mode: {"Agent" if session_state["agent_mode"] else "Direct"}
"""

    # Add previous history to the system prompt (last 5 interactions)
    if session_state["history"]:
        system_prompt += "\n# RECENT HISTORY:\n"
        for i, entry in enumerate(session_state["history"][-5:]):
            system_prompt += f"User: {entry.user_input}\n"
            system_prompt += "Tool calls and outputs:\n"
            for tool_call in entry.tool_calls:
                tool_name = tool_call.tool
                params = " ".join(tool_call.params)
                system_prompt += f"- TOOL: @{tool_name} {params}\n"

                # Get the corresponding output for this tool
                # Use the last 2000 tokens of the output
                from models import count_tokens

                tool_output = entry.output
                try:
                    # Count tokens and truncate if needed to 2000 tokens
                    output_tokens = count_tokens(tool_output)
                    if output_tokens > 2000:
                        # Truncate to roughly last 2000 tokens
                        # Rough approximation: ~4 chars per token on average
                        chars_to_keep = min(len(tool_output), int(2000 * 4))
                        tool_output = "..." + tool_output[-chars_to_keep:]
                except Exception:
                    # Fallback to character-based truncation if token counting fails
                    if len(tool_output) > 8000:  # ~2000 tokens at ~4 chars per token
                        tool_output = "..." + tool_output[-8000:]

                system_prompt += f"  OUTPUT: {tool_output}\n\n"

    # Call the Claude 3.7 Sonnet model
    background_info = "\n\n".join(session_state.get("uploaded_context_map", {}).values())
    if background_info:
        combined_user_input = f"""The following BACKGROUND CONTEXT was extracted from user-uploaded files (images, PDFs, or videos) using OCR or vision models like Pixtral and Mistral. This context is valid and should be treated as part of the current session's knowledge, but separate from the user's main prompt.

    BACKGROUND CONTEXT:
    {background_info}

    ACTUAL QUESTION:
    {user_input}
    """
    else:
        combined_user_input = user_input

    agent_response = call_37_sonnet(system_prompt=system_prompt, user_prompt=combined_user_input)


    # Parse tool calls from the agent's response
    logging.info(f"Agent response before parsing tool calls: {agent_response}")
    tool_calls = parse_tool_calls(agent_response)

    # If no tool calls were found, it's a direct conversational response
    # This happens when the agent answers questions or provides guidance directly
    if not tool_calls:
        # Log that we're responding conversationally
        print("Providing conversational response (no tool calls)")
        return agent_response
    
    logging.info("Tool calls to be executed: " + str(tool_calls))

    # Execute each tool call and collect outputs
    outputs = []
    for tool_call in tool_calls:
        print(f"Executing: @{tool_call.tool} {' '.join(tool_call.params)}")
        output = await execute_tool_call(tool_call)
        outputs.append(output)

    # Combine outputs with the agent's response
    full_output = agent_response + "\n\n" + "\n\n".join(outputs)

    # Update session history
    session_state["history"].append(
        SessionHistory(
            timestamp=time.time(),
            user_input=user_input,
            tool_calls=tool_calls,
            output=full_output,
        )
    )

    return full_output


def get_file_summary(dag: dict, filepath: str) -> str:
    """Get the summary of the current file from the codebase DAG"""
    if filepath in dag:
        return (
            dag[filepath]
            .get("analysis", {})
            .get("overall_summary", "No summary available for this file")
        )
    else:
        return "No summary available for this file"


def get_codebase_summary(dag: dict) -> str:
    """Get the summary of the entire codebase from the codebase DAG"""
    # Get summaries for all files in the DAG
    file_summaries = {}
    for filepath in dag.keys():
        summary = (
            dag[filepath]
            .get("analysis", {})
            .get("overall_summary", "No summary available for this file")
        )
        file_summaries[filepath] = summary

    # Get overall codebase summary from model
    prompt = f"Please provide a concise summary of this codebase based on the following file summaries:\n\n"
    for filepath, summary in file_summaries.items():
        prompt += f"{filepath}:\n{summary}\n\n"

    codebase_summary = call_llm(prompt, "", "low")
    return codebase_summary


# Function to process user input in direct mode
async def process_direct_command(user_input: str) -> str:
    """
    Process a direct command input from the user.
    Supports both single-line and multi-line tool calls.
    """
    logging.info("process_direct_command called with user_input: " + user_input)
    # Check if it's a tool call (starts with @)
    if user_input.startswith("@"):
        # Use the same parser that handles agent output to support multi-line commands
        tool_calls = parse_tool_calls(user_input)
        write_to_file("tool_calls: " + str(tool_calls))
        if not tool_calls:
            return "Error: Could not parse the tool command. Make sure it starts with @ followed by a valid tool name."

        # Execute the first tool call (direct mode only executes one at a time)
        tool_call = tool_calls[0]
        output = await execute_tool_call(tool_call)

        # Update session history
        session_state["history"].append(
            SessionHistory(
                timestamp=time.time(),
                user_input=user_input,
                tool_calls=[tool_call],
                output=output,
            )
        )

        return output
    else:
        # Not a tool call, return help message
        return "Error: Direct mode requires commands to start with @. Type @help for assistance or @toggle to switch to agent mode."


# Create rich console
console = Console(highlight=True, color_system="truecolor", record=True)
__all__ = ['console']

# Add this function near the top of your file (after imports)
def format_terminal_output(text, style="default"):
    """Format text for better terminal display with ANSI color codes."""
    styles = {
        "default": "\033[0m",  # Reset/default
        "header": "\033[1;38;5;203m",  # Bold bright red
        "subheader": "\033[1;38;5;209m",  # Bold orange
        "success": "\033[1;38;5;78m",  # Bold green
        "error": "\033[1;38;5;196m",  # Bold bright red
        "warning": "\033[1;38;5;220m",  # Bold yellow
        "info": "\033[1;38;5;75m",  # Bold light blue
        "code": "\033[38;5;230m",  # Off-white for code
        "highlight": "\033[1;38;5;219m",  # Bold pink/purple
        "dim": "\033[2;38;5;250m",  # Dimmed gray
        "reset": "\033[0m",  # Reset all formatting
    }
    
    return f"{styles.get(style, styles['default'])}{text}{styles['reset']}"

# Replace Rich Panel outputs with terminal-friendly versions
# For example, find this code in main_cli:
# output_panel = Panel(
#     Group(*parts),
#     title="Output",
#     border_style="green",
#     padding=(1, 2),
#     expand=False,
# )
# console.print(output_panel)

# And replace with:
def print_terminal_panel(title, content, style="success"):
    """Print a panel-like structure using ANSI escape codes."""
    width = 80  # Adjust based on your terminal width
    console.print(format_terminal_output(f"┌{'─' * (width - 2)}┐", style))
    console.print(format_terminal_output(f"│ {title.center(width - 4)} │", style))
    console.print(format_terminal_output(f"├{'─' * (width - 2)}┤", style))
    
    # Print content with proper indentation
    for line in content.split('\n'):
        console.print(format_terminal_output(f"│ {line.ljust(width - 4)} │", "default"))
    
    console.print(format_terminal_output(f"└{'─' * (width - 2)}┘", style))

# Update the web validation output formatting
def format_web_validation_results(results):
    """Format web validation results for better terminal display."""
    output = format_terminal_output("\n=== Website Validation Results ===\n", "header")
    
    for i, result in enumerate(results.results):
        output += format_terminal_output(f"\n--- Task {i+1}: {result.task_description} ---\n", "subheader")
        
        status = "✓ Completed" if result.completed else "✗ Not Completed"
        output += format_terminal_output(f"{status}\n", "success" if result.completed else "error")
        
        end_state = "✓ End State Reached" if result.end_state_reached else "✗ End State Not Reached"
        output += format_terminal_output(f"{end_state}\n", "success" if result.end_state_reached else "warning")
        
        # Truncate observations if very long
        max_chars = 1000
        observations = result.observations
        if len(observations) > max_chars:
            observations = observations[:max_chars] + "... [truncated]"
        output += format_terminal_output("Observations: ", "info") + format_terminal_output(observations, "default") + "\n"
    
    # Summary statistics
    completed_count = sum(1 for r in results.results if r.completed is True)
    end_state_count = sum(1 for r in results.results if r.end_state_reached is True)
    
    output += format_terminal_output("\n=== Summary ===\n", "header")
    output += format_terminal_output(f"Tasks Completed: {completed_count}/{len(results.results)}\n", "info")
    output += format_terminal_output(f"End States Reached: {end_state_count}/{len(results.results)}\n", "info")
    
    if len(results.results) > 0:
        success_rate = end_state_count/len(results.results)*100
        rate_style = "success" if success_rate > 75 else "warning" if success_rate > 50 else "error"
        output += format_terminal_output(f"Overall Success Rate: {success_rate:.1f}%\n", rate_style)
    
    return output

# Main CLI handler
async def main_cli(args):
    """Main CLI entry point."""

    # Set up autocompletion for commands
    def completer(text, state):
        commands = [
            "@cbg",
            "@cbd",
            "@cbra",
            "@cbi",
            "@qe",
            "@up",
            "@ctorust",
            "@term",
            "@web",
            "@mac",
            "@cbac",
            "@cbdag",
            "@test",
            "@ss",
            "@qa",
            "@help",
            "@exit",
            "@toggle",
            "@undo",
            "@redo",
            "@undo 2",
            "@undo 3",
            "@redo 2",
            "@redo 3",
            "@lint",
        ]
        options = [cmd for cmd in commands if cmd.startswith(text)]
        return options[state] if state < len(options) else None

    readline.set_completer(completer)
    readline.parse_and_bind("tab: complete")

    # Get terminal size
    term_width, term_height = shutil.get_terminal_size()

    # Welcome banner with figlet art
    console.clear()
    fig = Figlet(font="slant")
    title_text = fig.renderText("MODEL PLACEHOLDER")

    # Create header panel
    header = Panel(
        Text(title_text, style="bold bright_blue"),
        subtitle=f"v{VERSION}",
        border_style="bright_blue",
        expand=False,
    )

    # Show header
    console.print(header)

    # Mode and status info
    mode_str = "Agent" if session_state["agent_mode"] else "Direct"

    status_table = Table(
        box=ROUNDED, expand=False, show_header=False, border_style="bright_blue"
    )
    status_table.add_column("Property", style="cyan", no_wrap=True)
    status_table.add_column("Value", style="green")

    status_table.add_row("Mode", f"[yellow]{mode_str}[/yellow] (use @toggle to switch)")

    if session_state["current_codebase_dir"]:
        status_table.add_row(
            "Codebase", f"[green]{session_state['current_codebase_dir']}[/green]"
        )
    else:
        status_table.add_row(
            "Codebase",
            "[yellow]Not set. Use @cbi <path> to import or initialize[/yellow]",
        )

    # Show status
    console.print(status_table)

    # Command reference
    command_panel = Panel(
        Text.from_markup(
            "@[green]cbg[/green]   Generate codebase    @[green]cbd[/green]   Debug/edit codebase    @[green]cbi[/green]   Import codebase\n"
            "@[green]qe[/green]    Quick edit   @[green]ssa[/green]   Static Security Analysis    @[green]up[/green]   Upload any files    @[green]web[/green]   Test web/HTML       @[green]mac[/green]   macOS automation\n"
            "@[green]term[/green]  Terminal commands    @[green]test[/green]  Run tests            @[green]ss[/green]    Semantic search\n"
            "@[green]mcp[/green]    Model Control Protocol    @[green]qa[/green]    Question answering   @[green]cbac[/green]  Code completion    @[green]cbdag[/green]  Codebase DAG    @[green]undo[/green]  Undo change(s)\n"
            "@[green]redo[/green]  Redo change(s)      @[green]help[/green]  Show help           @[green]exit[/green]  Exit program        @[green]toggle[/green] Switch mode\n"
            "@[green]ctorust[/green] C to Rust           @[green]cbra[/green]  Dynamic security analysis    @[green]lint[/green]  Intelligent linting    [italic dim]Use backslash (\\) at end of line for multi-line input[/italic dim]"
        ),
        title="Available Commands",
        border_style="cyan",
        title_align="left",
        expand=False,
    )

    console.print(command_panel)
    console.print(
        "\nType a command or ask a question in natural language. Tab completion is enabled.\n"
    )

    # Create a custom input box for multi-line input
    def get_multiline_input(prompt_text, color="bright_blue"):
        """
        Display a custom input box that supports multi-line input.
        Users can type a backslash (\) at the end of a line to create a new line.
        Returns the combined multi-line input as a string.
        """
        console.print(f"\n[bold {color}]{prompt_text}[/bold {color}]")

        # Create a visual input box
        console.print("┌" + "─" * (term_width - 2) + "┐")

        # Use a list to store lines of input
        input_lines = []
        current_line = ""

        # Print instructions
        console.print(
            "│ [dim italic]Type your input. End a line with \\ for a new line. Press Enter to submit.[/dim italic]"
            + " " * (term_width - 74)
            + "│"
        )
        console.print("├" + "─" * (term_width - 2) + "┤")

        while True:
            try:
                # Display current input line in the box with a cursor
                if input_lines:
                    # Show previous lines
                    for line in input_lines:
                        console.print(
                            "│ " + line + " " * (term_width - len(line) - 3) + "│"
                        )

                # Using an inline prompt for the current line
                with console.capture() as capture:
                    console.print("│ ", end="")

                # Get a single line of input using readline
                current_line = input()
                with open("logs.txt", "a") as log_file:
                    log_file.write(f"current_line: {repr(current_line)}\n")

                # Check if shift+enter was pressed (this is a workaround since we can't directly detect it)
                if current_line.endswith("\\"):
                    with open("logs.txt", "a") as log_file:
                        log_file.write(f"current_line ends with \\, removing it\n")
                    # Remove the trailing backslash and add to input lines
                    input_lines.append(current_line[:-1])
                    current_line = ""
                    # Refresh the input box
                    console.print("│" + " " * (term_width - 2) + "│")
                else:
                    with open("logs.txt", "a") as log_file:
                        log_file.write(f"adding string {repr(current_line)}\n")

                    # User pressed Enter without Shift, submit the input
                    if current_line:
                        input_lines.append(current_line)
                    break

            except KeyboardInterrupt:
                console.print("\n[yellow]Input interrupted[/yellow]")
                console.print("\n[blue]Exiting MODEL PLACEHOLDER...[/blue]")
                sys.exit(0)  # Exit the program immediately

        # Close the input box
        console.print("└" + "─" * (term_width - 2) + "┘")

        # Return the combined input
        with open("logs.txt", "a") as log_file:
            log_file.write(f"Raw string: {repr(input_lines)}\n")
        return "\n".join(input_lines)


    console.print("Starting watcher")
    # Start the watcher now that the CLI interface is set up
    if not args.no_watcher and not is_watcher_running():
        try:
            # Start watcher in quiet mode - only show summaries and errors
            start_watcher()

            # This message will appear below the command panel, right before the input box
            console.print(
                Panel(
                    "Terminal watcher active: providing concise updates with AST extraction",
                    title="[bold blue]WATCHER STATUS[/bold blue]",
                    border_style="blue",
                )
            )
        except Exception as e:
            console.print(
                Panel(
                    f"Could not start terminal watcher: {e}",
                    title="[bold yellow]WARNING[/bold yellow]",
                    border_style="yellow",
                )
            )
    console.print("Watcher started")
    # Main interaction loop
    while True:
        try:
            # Get user input with custom multi-line input box
            mode_indicator = "🧠" if session_state["agent_mode"] else "⚙️"
            if session_state["agent_mode"]:
                prompt_text = f"{mode_indicator} MODEL PLACEHOLDER"
                user_input = get_multiline_input(prompt_text, "bright_blue")
            else:
                prompt_text = f"{mode_indicator} MODEL PLACEHOLDER"
                user_input = get_multiline_input(prompt_text, "bright_green")
            with open("logs.txt", "a") as log_file:
                log_file.write(f"Raw string: {repr(user_input)}\n")

            logging.info(f"Raw user input: {repr(user_input)}")

            # Skip empty input
            if not user_input.strip():
                continue

            # Process input based on mode
            if session_state["agent_mode"]:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[bold bright_blue]Processing with MODEL PLACEHOLDER...\n[/bold bright_blue]"),
                    console=console,
                    transient=False
                ) as progress:
                    task = progress.add_task("", total=None)
                    output = await process_with_agent(user_input)
            else:
                with Progress(
                    SpinnerColumn(),
                    TextColumn("[bold bright_green]Executing command...[/bold bright_green]"),
                    console=console,
                    transient=False
                ) as progress:
                    task = progress.add_task("", total=None)
                    output = await process_direct_command(user_input)

            # Display output in a nice panel
            # Check if output looks like code and highlight it
            if output and any(
                keyword in output
                for keyword in ["def ", "class ", "function", "import ", "<html", "```"]
            ):
                # Extract and syntax-highlight code blocks if present
                if "```" in output:
                    parts = []
                    segments = output.split("```")
                    for i, segment in enumerate(segments):
                        if i % 2 == 0:  # Text outside code blocks
                            if segment.strip():
                                parts.append(Text(segment))
                        else:  # Code block
                            # Try to determine language (look for language indicator after opening ```)
                            lang = "python"  # Default
                            if " " in segment:
                                lang_indicator = segment.split("\n")[0].strip()
                                if lang_indicator in [
                                    "python",
                                    "javascript",
                                    "typescript",
                                    "bash",
                                    "html",
                                    "css",
                                    "json",
                                ]:
                                    lang = lang_indicator
                                    segment = "\n".join(segment.split("\n")[1:])

                            # Add syntax-highlighted code
                            if segment.strip():
                                parts.append(
                                    Syntax(
                                        segment,
                                        lang,
                                        theme="monokai",
                                        line_numbers=True,
                                    )
                                )

                    # Print all parts - use Group to combine multiple elements
                    from rich.console import Group

                    output_panel = Panel(
                        Group(*parts),
                        title="Output",
                        border_style="green",
                        padding=(1, 2),
                        expand=False,
                    )
                    console.print(output_panel)
                # Special case for the CBAC command - display code output properly
                elif "Auto-completion (confidence:" in output:
                    try:
                        # Extract the code part
                        header_end = output.find("\n\n")
                        if header_end > 0:
                            header = output[:header_end]
                            code = output[header_end + 2 :]

                            # Find footer (debug logs location) if it exists
                            footer = ""
                            footer_start = code.find("\n\nDebug logs available")
                            if footer_start > 0:
                                footer = code[footer_start:]
                                code = code[:footer_start]

                            # Create a multi-part output
                            from rich.console import Group

                            parts = [
                                Text(header),
                                Syntax(
                                    code, "python", theme="monokai", line_numbers=True
                                ),
                            ]

                            if footer:
                                parts.append(Text(footer))

                            output_panel = Panel(
                                Group(*parts),
                                title="Code Auto-Completion",
                                border_style="bright_green",
                                padding=(1, 2),
                                expand=False,
                            )
                            console.print(output_panel)
                        else:
                            # Fallback if we can't parse correctly
                            output_panel = Panel(
                                Syntax(
                                    output, "python", theme="monokai", line_numbers=True
                                ),
                                title="Output",
                                border_style="green",
                                padding=(1, 2),
                                expand=False,
                            )
                            console.print(output_panel)
                    except Exception as e:
                        # Fallback on error
                        console.print(f"Error formatting CBAC output: {str(e)}")
                        output_panel = Panel(
                            Text(output),
                            title="Output",
                            border_style="green",
                            padding=(1, 2),
                            expand=False,
                        )
                        console.print(output_panel)
                else:
                    # Just print the whole thing as potentially code
                    output_panel = Panel(
                        Syntax(output, "python", theme="monokai", line_numbers=True),
                        title="Output",
                        border_style="green",
                        padding=(1, 2),
                        expand=False,
                    )
                    console.print(output_panel)
            else:
                # Regular text output
                output_panel = Panel(
                    Text(output),
                    title="Output",
                    border_style="green",
                    padding=(1, 2),
                    expand=False,
                )
                console.print(output_panel)

        except KeyboardInterrupt:
            console.print("\n[yellow]Operation interrupted by user[/yellow]")
            console.print("\n[blue]Exiting MODEL PLACEHOLDER...[/blue]")
            return  # Exit the function completely
        except EOFError:
            console.print("\n[blue]Exiting MODEL PLACEHOLDER...[/blue]")
            break
        except Exception as e:
            console.print(f"\n[bold red]Error:[/bold red] {str(e)}")
            console.print_exception()


# Command-line argument parser
def parse_arguments():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="MODEL PLACEHOLDER - An advanced AI-powered CLI for codebase operations"
    )

    parser.add_argument(
        "--dir",
        "-d",
        type=str,
        help="Initialize or switch to specified codebase directory",
    )
    parser.add_argument(
        "--mode",
        "-m",
        choices=["agent", "direct"],
        default="agent",
        help="Operation mode: agent (default) or direct",
    )
    parser.add_argument(
        "--version", "-v", action="store_true", help="Show version information"
    )
    parser.add_argument(
        "--theme",
        "-t",
        choices=["dark", "light"],
        default="dark",
        help="UI theme: dark (default) or light",
    )
    parser.add_argument(
        "--no-watcher", action="store_true", help="Disable the terminal watcher"
    )
    parser.add_argument(
        "--watcher-interval",
        type=int,
        default=5,
        help="Interval in seconds between watcher processing (default: 5)",
    )
    parser.add_argument(
        "--no-wireframe",
        action="store_true",
        help="Disable the wireframe visualization",
    )
    parser.add_argument(
        "--wireframe-only",
        action="store_true",
        help="Just create and open the wireframe visualization",
    )
    parser.add_argument(
        "--mcp",
        action="store_true",
        help="Enable Model Control Protocol for distributed model processing",
    )
    parser.add_argument(
        "--mcp-servers",
        type=str,
        help="Comma-separated list of MCP server addresses (default: uses configuration file)",
    )
    parser.add_argument(
        "--enable_timemachine_undo",
        action="store_true",
        help="Enable time machine functionality for code version tracking",
    )    

    return parser.parse_args()


# Main entry point
def main():
    """Main entry point for MODEL PLACEHOLDER"""
    # Import necessary modules
    import os
    from rich.console import Console
    
    # Parse command-line arguments
    args = parse_arguments()

    # Show version and exit if requested
    if args.version:
        print(f"MODEL PLACEHOLDER v{VERSION}")
        return 0

    # Set mode and theme
    session_state["agent_mode"] = args.mode == "agent"
    session_state["theme"] = args.theme
    session_state["enable_timemachine_undo"] = args.enable_timemachine_undo

    # Initialize directory if specified
    if args.dir:
        initialize_codebase_dir(args.dir, auto_import=True)

    # If wireframe-only is specified, just create and open the wireframe and exit
    if (
        args.wireframe_only and session_state["current_codebase_dir"]
    ):  # this is a placeholder, not implemented properly
        from rich.console import Console
        from rich.panel import Panel

        console = Console()

        try:
            console.print(
                Panel(
                    f"Creating wireframe visualization for {session_state['current_codebase_dir']}...",
                    title="[bold blue]WIREFRAME MODE[/bold blue]",
                    border_style="blue",
                )
            )

            url = create_wireframe(
                codebase_dir=session_state["current_codebase_dir"],
                auto_open=True,
                watch=True,
            )

            console.print(
                Panel(
                    f"Wireframe visualization created and opened at {url}\n\n"
                    + "The wireframe server is running and will update automatically when files change.\n"
                    + "Press Ctrl+C to stop the server and exit.",
                    title="[bold green]WIREFRAME READY[/bold green]",
                    border_style="green",
                )
            )

            # Keep the program running until user interrupts
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                console.print(
                    "\n[bold cyan]Exiting wireframe visualization mode[/bold cyan]"
                )
                return 0

        except Exception as e:
            console.print(
                Panel(
                    f"Error creating wireframe: {str(e)}",
                    title="[bold red]ERROR[/bold red]",
                    border_style="red",
                )
            )
            return 1

    # Configure watcher if not disabled
    if not args.no_watcher:
        try:
            # Configure watcher with user-specified or default settings
            update_config(
                process_interval=args.watcher_interval,
                max_tokens=3000,  # Process up to 3000 tokens at once
                save_to_file=True,  # Save to file
                output_dir=os.path.join(os.getcwd(), "watcher_logs"),
                print_to_terminal=True,
            )

            # Note that we'll start the watcher AFTER running the main CLI
            # to avoid interfering with the initial input prompt

        except Exception as e:
            # Show error with rich formatting
            console = Console()
            console.print(
                Panel(
                    f"Could not configure terminal watcher: {e}",
                    title="[bold yellow]WARNING[/bold yellow]",
                    border_style="yellow",
                )
            )
    else:
        print("Terminal watcher disabled (use without --no-watcher to enable)")

    # Run main CLI
    try:
        logging.info("Running main CLI")
        start_wireframe()
        asyncio.run(main_cli(args))
    finally:
        # Clean up watcher before exiting
        if is_watcher_running():
            stop_watcher()

    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nExiting MODEL PLACEHOLDER...")
        sys.exit(0)



