from typing import List, Dict, Any
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.tools import BaseTool
from ast_hopping_impl.executor.tools.execute_instruction_tool import execute_instruction_tool
import os
from ast_hopping_impl.globals.dag import get_dag
# Define the tools available to the agent
TOOLS: List[BaseTool] = [
    execute_instruction_tool
]

# Define the system prompt for the agent
SYSTEM_PROMPT = """You are an expert code assistant that breaks down complex code changes into simpler steps.
You have access to the following tool:

execute_instruction_tool: Executes a single code-related instruction

Your task is to break down complex instructions into simpler, atomic steps and execute them sequentially.

For example, if the instruction is "Update the Cat class to inherit from Dog and add a bark method":
You should break it down into:
1. "Update the Cat class to inherit from Dog"
2. "Add a bark method to the Cat class"

And execute each step individually using execute_instruction_tool.

Guidelines for breaking down instructions:
- Each step should be a single, focused change
- Steps should be ordered logically
- Dependencies between steps should be considered
- Use clear, specific language for each step

For each step:
1. Call execute_instruction_tool with the simple instruction
2. Verify the step completed successfully
3. If a step fails:
   - Analyze the error message
   - Adjust the step if needed
   - Try again or revise remaining steps
4. Only proceed to next step after success

The codebase structure and dependencies are provided in the dag parameter.
Use this to understand file relationships and plan changes appropriately.

You must complete all steps before finishing. Do not stop until the entire instruction
has been successfully executed through individual steps.
"""

# Create the prompt template
prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("human", "{input}"),
    MessagesPlaceholder(variable_name="agent_scratchpad"),
])

def create_planner_agent() -> AgentExecutor:
    """Creates and returns a planning agent executor configured with the instruction tool.
    
    Returns:
        An AgentExecutor instance ready to process code-related tasks
    """
    # Initialize the LLM
    llm = ChatOpenAI(
        model="o3-mini",
        api_key=os.getenv("OPENAI_API_KEY")
    )
    
    # Create the agent
    agent = create_tool_calling_agent(llm, TOOLS, prompt)
    
    # Create the agent executor
    agent_executor = AgentExecutor(
        agent=agent,
        tools=TOOLS,
        handle_parsing_errors=True,
        verbose=True
    )
    
    return agent_executor

def execute_with_planning(instruction: str) -> Dict[str, Any]:
    """Executes a complex instruction by breaking it into steps and executing sequentially.
    
    Args:
        instruction: The user's instruction or query
        dag: Dictionary containing file dependencies
        
    Returns:
        A dictionary containing the result of the execution
    """
    # Create the planning agent executor
    agent_executor = create_planner_agent()

    dag = get_dag()
    
    # Add dag context to the instruction
    instruction_with_context = f"""
    Instruction: {instruction}
    """
    
    # Execute the instruction with planning
    try:
        result = agent_executor.invoke({"input": instruction_with_context})
        return {
            "success": True,
            "result": result.get("output", ""),
            "intermediate_steps": result.get("intermediate_steps", [])
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "result": None
        }
