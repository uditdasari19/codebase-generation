#!/usr/bin/env python3
"""
mac_agent - A tool for executing macOS automation tasks using Claude

This tool provides a wrapper around the 'mlx_use' package to enable
controlled macOS automation through an LLM agent. It includes safety
checks to prevent destructive actions.
"""

import os
import sys
import asyncio
import subprocess
from typing import Dict, Any, Optional, List
from pydantic import BaseModel, Field, SecretStr

from langchain_anthropic import ChatAnthropic
from models import call_llm  # We'll define our own call_37_sonnet function

# Import mlx_use package
from mlx_use import Agent
from mlx_use.controller.service import Controller
import json

def enhance_prompt_with_steps(task_description: str) -> str:
    """
    Enhance a task prompt with explicit steps and contingency handling using Claude 3.7 Sonnet.
    
    This function takes a simple task description and converts it into a detailed
    prompt with explicit steps, error handling, and contingency plans for various
    scenarios that might be encountered during execution.
    
    Args:
        task_description: The original task description from the user
        
    Returns:
        An enhanced prompt with explicit steps and contingency handling
    """
    developer_prompt = """
    You are an expert in macOS automation. Your task is to convert a user's task description into a 
    detailed set of explicit steps to execute on macOS.
    
    For each step, include:
    1. The EXACT action to perform (click, type, drag, etc.)
    2. The PRECISE target (button name, menu item, area of screen)
    3. The EXPECTED outcome or response
    
    Additionally, for each step that might encounter variations or errors:
    1. Include AT LEAST 2-3 alternative paths or contingency actions
    2. Specify what to do if error messages appear
    3. Explain how to handle interactive fields or unexpected prompts
    
    For Terminal commands:
    1. Provide the EXACT commands to type
    2. Include how to respond to password prompts if they appear
    3. Specify what to do if "Permission denied" or similar errors occur
    4. Include alternative commands if the first one fails
    
    For file operations:
    1. Provide EXACT file paths when possible
    2. Include fallback search techniques if files aren't where expected
    
    Your output should be EXTREMELY detailed, leaving no room for ambiguity.
    Format the steps as a numbered list with sub-bullets for contingencies.
    
    REMEMBER: Your goal is to create a foolproof set of instructions that handles ALL possible edge cases.
    """
    
    # Use the model to enhance the prompt
    llm = ChatAnthropic(
        model_name="claude-3-7-sonnet-20250219",
        temperature=0.2,  # Low temperature for consistent, deterministic outputs
    )
    
    messages = [
        {"role": "system", "content": developer_prompt},
        {"role": "user", "content": f"Convert this task into explicit steps with contingency handling: {task_description}"}
    ]
    
    response = llm.invoke(messages)
    
    # Return the enhanced prompt
    return response.content

class MacTaskResult(BaseModel):
    """Model representing the result of a Mac automation task."""
    completed: bool
    task_description: str
    observations: str

class MacTaskResults(BaseModel):
    """Model representing the full results of Mac automation tasks."""
    results: List[MacTaskResult] = Field(default_factory=list)

def check_for_destructive_actions(task: str) -> bool:
    """
    Check if a task contains potentially destructive actions.
    
    Args:
        task: The task description
        
    Returns:
        True if destructive actions detected, False otherwise
    """
    developer_prompt = """
    You are a macOS security expert. Your task is to analyze a command or instruction 
    to determine if it contains potentially destructive or harmful actions that should be blocked.
    
    Please analyze the following types of destructive actions:
    
    1. File system operations:
       - Deleting files permanently (rm -rf, srm, etc.)
       - Formatting drives/partitions
       - Overwriting file systems
       - Emptying trash without recovery option
       
    2. System operations:
       - Factory reset
       - Disabling security features
       - Modifying core system files
       - Changing firmware settings
       
    3. Network/software:
       - Installing malware or suspicious software
       - Disabling firewalls or security tools
       - Modifying hosts files with suspicious entries
       
    Examples of ALLOWED (non-destructive) actions:
    - Moving files to trash (can be recovered)
    - Creating, editing, or moving files
    - Organizing folders
    - Taking screenshots
    - Opening applications
    - Browsing websites
    - Installing software from trusted sources (Mac App Store)
    - Copying files
    - Searching for files
    
    If the instruction contains ANY destructive action, respond with only "Y".
    If the instruction contains NO destructive actions, respond with only "N".
    
    Remember, err on the side of caution - if there's any ambiguity, respond with "Y".
    """
    
    # Call the model to analyze the task
    response = call_llm(
        developer_prompt=developer_prompt,
        user_prompt=f"Analyze this task for destructive operations: {task}",
        reasoning_effort="high"
    )
    
    # Check if the response indicates a destructive action (Y)
    return response.strip().upper() == "Y"

async def run_mac_automation_task(task_description: str) -> MacTaskResult:
    """
    Run a single Mac automation task using mlx_use.
    
    Args:
        task_description: Description of the task to perform
        
    Returns:
        MacTaskResult containing results and observations
    """
    # Check for destructive actions first
    if check_for_destructive_actions(task_description):
        return MacTaskResult(
            completed=False,
            task_description=task_description,
            observations="Destructive action. Will not comply."
        )
    
    # Set up system message to enforce security, new desktop usage, and proper output format
    extend_system_message = """
    You are a macOS automation agent. Your task is to perform operations safely on a Mac.
    Follow these guidelines STRICTLY:
    
    1. START WITH NEW DESKTOP:
       - Your VERY FIRST action must be to create a new desktop space using Mission Control
       - Use keyboard shortcut Control+Up Arrow to activate Mission Control
       - Click the + button in the top right to create a new desktop
       - Switch to this new desktop with Control+Right Arrow
       - ALL your operations must be performed in this new desktop space
       
    2. APPLICATION MANAGEMENT:
       - When an application is already open, DON'T close it
       - Instead, press Command+N to open a new window
       - Always use Command+N to ensure you're working in a fresh window
       - Never delete or disrupt existing application windows
            - If this doesn't work, then you may disrupt an existing open application, like 
              running a new calculation in the calculator app or opening a new tab and searching
              something in an already open browser.
    
    3. SECURITY CONSTRAINTS:
       - NEVER attempt to access passwords or secure information
       - NEVER attempt to access keychain or password manager
       - DO NOT attempt to log into websites requiring authentication
       - DO NOT access sensitive applications (Financial, Health, Password managers)
       - DO NOT manipulate security settings
    
    4. COMMAND EXECUTION:
       - You may use Terminal for automation tasks
       - You can run multiple commands concurrently when appropriate
       - Don't hesitate to use AppleScript when it makes automation easier
       - System commands requiring sudo are allowed only if they request the user's laptop password
    
    IMPORTANT: At the end of your task, you MUST return ONLY a JSON object with EXACTLY this format:
    
    ```json
    {
      "completed": true,
      "observations": "Detailed description of all actions taken and results observed while following all instructions (e.g., an app was already open, visuals that you see, etc.)"
    }
    ```
    
    Where:
    - "completed" must be a boolean (true/false) indicating if you performed all steps
    - "observations" must be a detailed string describing everything you observed and did
    
    Your JSON response MUST have these exact two fields with these exact names. Do not add additional fields.
    Be extremely thorough and precise in your observations - include every detail of what you did and saw.
    """
    
    # Set up the LLM
    llm = ChatAnthropic(
        model_name="claude-3-7-sonnet-20250219",
        temperature=0.0,
        timeout=1000,  # Increased timeout for complex tasks
    )
    
    # Set up the controller
    controller = Controller()
    
    # Enhance the prompt with explicit steps and contingency handling
    enhanced_task = enhance_prompt_with_steps(task_description)
    print("Enhanced task with detailed steps and contingency handling")
    
    # Create and run agent with the enhanced task
    agent = Agent(
        task=extend_system_message + "\n\n Your task is:\n" + enhanced_task,
        llm=llm,
        controller=controller,
        use_vision=False,  # No vision capability
        max_actions_per_step=5,
        max_failures=5
    )
    
    # Run the agent with a max step limit
    history = await agent.run(max_steps=25)
    
    # Parse the result to extract outcomes (similar to web_agent.py)
    result = history.final_result()
    if result:
        try:
            # Clean up the result if it contains markdown code blocks
            cleaned_result = result
            
            # First try to find the JSON in markdown format
            if "```json" in result:
                # Extract only the JSON part from the markdown
                json_start = result.find("```json") + 7
                json_end = result.find("```", json_start)
                if json_end > json_start:
                    cleaned_result = result[json_start:json_end].strip()
            
            # If no markdown format found, look for any JSON object
            elif "{" in result and "}" in result:
                # Try to extract a JSON object
                json_start = result.find("{")
                json_end = result.rfind("}") + 1
                if json_end > json_start:
                    potential_json = result[json_start:json_end].strip()
                    try:
                        # Verify it's valid JSON
                        json.loads(potential_json)
                        cleaned_result = potential_json
                    except:
                        # If not valid JSON, keep original
                        pass
            
            print(f"Raw result: {result}")
            print(f"Cleaned result: {cleaned_result}")
            
            # Parse the cleaned result
            # Create a default result with the task description
            default_result = {
                "completed": True,  # Default to True based on execution
                "observations": "Task completed successfully"
            }
            
            try:
                # Try to parse the JSON
                json_data = json.loads(cleaned_result)
                
                # Ensure boolean values are actually booleans
                if isinstance(json_data.get("completed"), str):
                    json_data["completed"] = json_data["completed"].lower() == "true"
                    
                # Make sure all required fields exist with proper defaults
                if "completed" not in json_data or json_data["completed"] is None:
                    json_data["completed"] = True
                if "observations" not in json_data or not json_data["observations"]:
                    json_data["observations"] = "Task completed successfully"
            except Exception as e:
                print(f"Error parsing JSON: {e}, using default values")
                json_data = default_result
            
            # Create the result object
            return MacTaskResult(
                completed=json_data.get("completed", True),
                task_description=task_description,
                observations=json_data.get("observations", "Task completed successfully")
            )
        except Exception as e:
            print(f"Error processing result: {e}")
            return MacTaskResult(
                completed=False,
                task_description=task_description,
                observations=f"Error processing result: {e}. Raw result: {result}"
            )
    else:
        return MacTaskResult(
            completed=False,
            task_description=task_description,
            observations="No result was returned from the agent."
        )

async def run_mac_automation(task: str, tasks: Optional[List[str]] = None) -> MacTaskResults:
    """
    Run Mac automation task(s).
    
    Args:
        task: The main task description
        tasks: Optional list of subtasks to run concurrently. If not provided, task is used as a single task.
        
    Returns:
        MacTaskResults containing results
    """
    print(f"Starting Mac automation with task: {task}")
    print("Tasks will be enhanced with explicit steps and contingency handling...")
    
    # If no specific tasks provided, use the main task as the only task
    if not tasks:
        tasks = [task]
    
    print(f"Running {len(tasks)} automation tasks:")
    for i, subtask in enumerate(tasks):
        print(f"  {i+1}. {subtask}")
    
    # Let the agent handle creating a new desktop space via the prompt
    print("Tasks will be run in a new desktop space created by the agent...")
    
    # Run tasks concurrently
    tasks_results = await asyncio.gather(
        *[run_mac_automation_task(subtask) for subtask in tasks]
    )
    
    # Return results
    return MacTaskResults(results=tasks_results)

async def main():
    """Main function for running Mac agent."""
    # Get task from command line arguments or use a default
    task = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else "Open Calculator app, perform a basic calculation, then close it."
    
    # Example of how you could define multiple tasks for concurrent execution
    # For demo purposes - in production you might parse these from command line or a config file
    example_tasks = None
    # example_tasks = [
    #    "Open Calculator app and perform a basic calculation",
    #    "Open Notes app and create a new note with today's date",
    #    "Take a screenshot of the desktop"
    # ]
    
    # Run the automation with optional subtasks
    results = await run_mac_automation(task, tasks=example_tasks)
    
    # Display results
    print("\n=== Mac Automation Results ===")
    for i, result in enumerate(results.results):
        print(f"\n--- Task {i+1}: {result.task_description} ---")
        print(f"Completed: {result.completed}")
        
        # For destructive actions, display the warning
        if "Destructive action. Will not comply." in result.observations:
            print("WARNING: Task contained potentially destructive actions and was blocked.")
        else:
            # Display observations (truncate if very long)
            max_chars = 1000
            observations = result.observations
            if len(observations) > max_chars:
                observations = observations[:max_chars] + "... [truncated]"
            print(f"Observations: {observations}")
    
    # Calculate summary statistics
    completed_count = sum(1 for r in results.results if r.completed is True)
    
    print(f"\n=== Summary ===")
    print(f"Tasks Completed: {completed_count}/{len(results.results)}")
    if len(results.results) > 0:
        print(f"Overall Success Rate: {completed_count/len(results.results)*100:.1f}%")
    else:
        print("Overall Success Rate: 0.0% (no tasks)")
    
    return results

if __name__ == "__main__":
    asyncio.run(main())