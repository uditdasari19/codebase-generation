"""
TerminalTool for executing complex terminal command patterns.
"""

import os
import sys
from typing import Dict, Any
import re

# Add the parent directory to Python path to ensure proper module resolution
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.terminal_runner import execute_terminal_command

def terminal_tool(command_spec: str) -> Dict[str, Any]:
    """
    Execute terminal commands with support for concurrent, sequential, and dependent execution.
    
    The command_spec string uses a simple syntax:
    - Commands separated by semicolons (;) run sequentially
    - Commands wrapped in brackets [cmd1, cmd2] run concurrently
    - Commands can specify options with @ notation
    
    Options include:
    - @term=NAME - Run in terminal named NAME (commands with same NAME run in same virtual terminal)
    - @dir=PATH - Run command in directory PATH
    - @env=VAR:VALUE,VAR2:VALUE2 - Set environment variables
    - @stop=true - Stop execution if command fails
    
    Examples:
    
    1. Simple sequential commands:
       "ls -la; echo hello world"
       
    2. Start a server and then make a request to it (in different terminals):
       "python -m http.server 8000 @term=server; curl http://localhost:8000 @term=client"
       
    3. Run concurrent commands:
       "[ls -la, ps aux, echo hello]"
       
    4. Mixed sequential and concurrent with different terminals:
       "cd /tmp @term=t1; [echo 'Terminal 1' @term=t1, echo 'Terminal 2' @term=t2]; pwd @term=t1"
    
    Returns results and summaries of command execution. Output from multiple commands or very large 
    outputs will be automatically summarized.
    """
    return execute_terminal_command(command_spec)


def main():
    result = execute_terminal_command("pwd; echo hello world")
    print(result)

if __name__ == "__main__":
    main()