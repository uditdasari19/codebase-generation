from ast_hopping_impl.executor.agent.executor_agent import execute_instruction
from langchain.tools import tool

@tool 
def execute_instruction_tool(instruction: str):
    """Executes a code-related instruction using the agent.
    
    Args:
        instruction: The user's instruction or query
    """
    return execute_instruction(instruction)