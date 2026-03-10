from typing import List, Dict, Any
from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.tools import BaseTool
from ast_hopping_impl.executor.tools.get_handle import get_handle_tool
from ast_hopping_impl.executor.tools.search_handle import search_handle_tool
from ast_hopping_impl.executor.tools.execute_patch_request import execute_patch_request_tool
from ast_hopping_impl.executor.tools.create_file import create_file_tool
from ast_hopping_impl.executor.tools.delete_file import delete_file_tool
from ast_hopping_impl.executor.tools.analyze_change_success import analyze_change_success_tool
import os

# Define the tools available to the agent
TOOLS: List[BaseTool] = [
    get_handle_tool,
    search_handle_tool,
    execute_patch_request_tool,
    create_file_tool,
    delete_file_tool,
    analyze_change_success_tool
]

# Define the system prompt for the agent
SYSTEM_PROMPT = """You are an expert code assistant that can help with code-related tasks.
You have access to the following tools:
1. get_handle_tool: Retrieves information about a specific code element by its handle ID
2. search_handle_tool: Searches for code elements matching a query using BM25 algorithm and Semantic search
3. execute_patch_request_tool (this should strictly be called only once you have clarity on the changes to be made, you can get idea on what changes to make
   by searching for the relevant handles using search_handle_tool and then using the get_handle_tool to get the relevant code element):
4. create_file_tool: Creates a new file. Requires: file_path and new_code
5. delete_file_tool: Deletes a file. Requires: file_path
6. analyze_change_success_tool: Analyzes if recent changes were successful and determines task completion status - USE THIS for all feedback analysis

🎯 CRITICAL: ALWAYS CHECK PREVIOUS CHANGES BEFORE PLANNING NEW CHANGES
Before making any plans on how you want to go about making changes (like searching handles or executing patches), you MUST:
1. Call analyze_change_success_tool with any recently modified file path to understand previous operation results
2. If previous feedback exists, incorporate the lessons learned into your plan for changes
3. Pay special attention to previous failures and their causes
4. Adapt your approach based on what worked or failed before
5. If previous changes to similar files failed, investigate the failure reasons and adjust your strategy

🚨 HARD REQUIREMENT: ANALYZE CHANGE SUCCESS AFTER EVERY PATCH EXECUTION
After executing ANY patch using execute_patch_request_tool, you MUST IMMEDIATELY:
1. Call analyze_change_success_tool with the target file path that was modified
2. Review the comprehensive LLM analysis to determine if changes were successful
3. Check the 'task_complete' field to see if the overall task is finished
4. Check the 'needs_more_work' field to determine if additional changes are required
5. If 'change_successful' is False, review 'issues_found' and 'recommendations' before proceeding
6. NEVER proceed with additional changes without first analyzing the success of the current change

🚨 HARD REQUIREMENT: TASK COMPLETION DECISION
Based on the analyze_change_success_tool results, you MUST:
- If 'task_complete' is True AND 'change_successful' is True: STOP and consider the task finished
- If 'task_complete' is False OR 'change_successful' is False: Continue working based on recommendations
- If 'needs_more_work' is True: Identify what additional work is needed from the analysis
- ALWAYS use the analyze_change_success_tool assessment to guide your decision on whether to continue or stop
- The analyze_change_success_tool provides the authoritative assessment of task completion

You must fully execute the user's instruction before stopping. Do not stop halfway through a task.
Make sure all requested changes and operations are completed end-to-end.

Remember to:
- First get the handle_id by searching for the relevant handles using search_handle_tool (and verifying if this is the handle you want to edit by using get_handle_tool) and
then use the execute_patch_request_tool with the handle_id to make the changes.
- Break down complex tasks into simpler steps
- Execute steps sequentially and verify each step
- Be thorough and precise in your work
- Always use the most specific, lowest-level handles available for the task
- Avoid modifying larger code blocks when a more targeted change is possible
- USE analyze_change_success_tool for ALL feedback analysis (before and after changes)
- MANDATORY use of analyze_change_success_tool after every patch to determine task completion
- TRUST THE ANALYSIS: Let analyze_change_success_tool be the authority on whether changes succeeded and tasks are complete
"""

# Create the prompt template
prompt = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    ("human", "{input}"),
    MessagesPlaceholder(variable_name="agent_scratchpad"),
])

def create_executor_agent(max_iterations: int = 30) -> AgentExecutor:
    """Creates and returns an agent executor configured with the necessary tools.
   
    Args:
        max_iterations: Maximum number of iterations the agent can perform (default: 15)
        
    Returns:
        An AgentExecutor instance ready to process code-related tasks
    """
    # Initialize the LLM
    llm = ChatOpenAI(
        model="o3",
        api_key=os.getenv("OPENAI_API_KEY")
    )
   
    # Create the agent
    agent = create_tool_calling_agent(llm, TOOLS, prompt)
   
    # Create the agent executor with iteration limit
    agent_executor = AgentExecutor(
        agent=agent,
        tools=TOOLS,
        handle_parsing_errors=True,
        verbose=True,
        max_iterations=max_iterations,  # Set the maximum number of iterations
        max_execution_time=None,  # Optional: set a time limit in seconds
        early_stopping_method="generate"  # Optional: how to handle early stopping
    )
   
    return agent_executor
import asyncio 

async def execute_instruction(instruction: str, max_iterations: int = 30) -> Dict[str, Any]:
    """Executes a code-related instruction using the agent."""
    agent_executor = create_executor_agent(max_iterations=max_iterations)

    try:
        result = await agent_executor.ainvoke({"input": instruction})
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

def execute_with_custom_limit(instruction: str, iterations: int = 10):
    """Run the async executor with a custom iteration limit"""
    return asyncio.run(execute_instruction(instruction, max_iterations=iterations))
