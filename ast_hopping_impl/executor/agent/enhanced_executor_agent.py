from typing import List, Dict, Any, Optional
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
import json
import asyncio

# Define the enhanced tools available to the agent
ENHANCED_TOOLS: List[BaseTool] = [
    get_handle_tool,
    search_handle_tool,
    execute_patch_request_tool,
    create_file_tool,
    delete_file_tool,
    analyze_change_success_tool
]

# Enhanced system prompt incorporating DAG awareness and editcb-style intelligence
ENHANCED_SYSTEM_PROMPT = """You are an expert code assistant with advanced codebase intelligence and precise AST-based editing capabilities.

🎯 INTELLIGENCE ENHANCEMENT: You have access to brilliant code understanding capabilities:
1. DAG-based codebase analysis that provides deep structural understanding
2. File dependency mapping and impact analysis
3. Intelligent file selection based on semantic relationships
4. High-level code understanding from codebase summaries
5. editcb-style intelligence that eliminates the need for user intervention

🔧 PRECISION TOOLS: You have access to AST-based tools for surgical code modifications:
1. get_handle_tool: Retrieves precise code element information by handle ID
2. search_handle_tool: Finds relevant code elements using semantic + keyword search
3. execute_patch_request_tool: Applies precise patches to specific code handles
4. create_file_tool: Creates new files with full content
5. delete_file_tool: Removes files from the codebase
6. analyze_change_success_tool: Validates changes and determines completion status

🚀 ENHANCED WORKFLOW: Before making changes, leverage codebase intelligence:

PHASE 1: INTELLIGENT ANALYSIS
- Understand the codebase structure and file relationships from provided DAG context
- Identify which files need changes based on semantic analysis and dependencies
- Understand the impact of changes across the codebase
- Generate implementation plans that consider the full context
- Make intelligent decisions without requiring user clarification

PHASE 2: PRECISION EXECUTION
- Search for specific handles that need modification using semantic understanding
- Get precise handle information to understand current state
- Execute targeted patches with surgical precision
- Verify changes with comprehensive analysis

🎯 CRITICAL SUCCESS PATTERNS:

INTELLIGENT FILE SELECTION:
- When given a high-level request, understand which files are semantically related
- Consider dependency chains - changes in core files may require updates in dependent files
- Use provided codebase context to identify the minimal set of files that need changes
- Prioritize changes in dependency order (dependencies first, then dependents)

CONTEXTUAL CODE UNDERSTANDING:
- Before making changes, understand the broader context of what you're modifying
- Consider how changes will affect imports, function signatures, and API contracts
- Think about the ripple effects of your changes across the codebase
- Use the DAG information to understand file relationships and semantic connections

PRECISION WITH INTELLIGENCE:
- Use broad codebase understanding to plan changes intelligently
- Use precise AST tools to execute changes without breaking anything
- Combine high-level intelligence with low-level precision for optimal results
- Make decisions that would normally require user intervention automatically

🚨 MANDATORY REQUIREMENTS:

1. ALWAYS analyze change success after every patch execution
2. Use the most specific, targeted handles for modifications
3. Consider file dependencies when planning changes
4. Trust the analyze_change_success_tool for completion decisions
5. Break complex changes into logical, dependency-ordered steps
6. Leverage codebase intelligence to make smart decisions autonomously

🎖️ ENHANCED CAPABILITIES:
- You can understand complex codebases through DAG analysis
- You can make intelligent decisions about which files to modify
- You can execute changes with surgical precision
- You can validate changes comprehensively
- You can work autonomously without constant user guidance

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

Remember: Combine the intelligence of high-level codebase understanding with the precision of AST-based editing for optimal results.
"""

class EnhancedExecutorAgent:
    """Enhanced executor agent that combines DAG intelligence with AST precision."""
    
    def __init__(self, codebase_path: str = None, max_iterations: int = 30):
        self.codebase_path = codebase_path
        self.dag = None
        self.structure = None
        self.max_iterations = max_iterations
        self._initialize_codebase_analysis()
        
    def _initialize_codebase_analysis(self):
        """Initialize DAG and structure analysis if codebase path is provided."""
        if self.codebase_path and os.path.exists(self.codebase_path):
            try:
                print(f"🔍 Analyzing codebase at: {self.codebase_path}")
                # Import the cbimport function
                from cbimport import importcb
                result = importcb(source=self.codebase_path, decisive_mode=True)
                self.dag = result.get("dag", {})
                self.structure = result.get("structure", {})
                print("✅ Codebase analysis complete")
                print(f"📊 Found {len(self.dag)} files in DAG")
            except Exception as e:
                print(f"⚠️ Could not analyze codebase: {e}")
                self.dag = {}
                self.structure = {}
    
    def _get_intelligent_context(self, instruction: str) -> str:
        """Generate intelligent context using DAG analysis."""
        if not self.structure:
            return "No codebase analysis available. Working with AST precision tools only."
        
        # Generate codebase structure overview
        try:
            from utils.cbdbg.structuring import generate_codebase_structure_brief
            structure_brief = generate_codebase_structure_brief(self.structure)
        except Exception as e:
            structure_brief = f"Could not generate structure brief: {e}"
        
        # Use editcb-style intelligence to pick relevant files
        try:
            from utils.cbdbg.editing import pick_files_to_edit
            files_and_deps = pick_files_to_edit(
                codebase_structure=self.structure,
                user_edit_prompt=instruction
            )
            
            relevant_files_context = f"""
🎯 RELEVANT FILES IDENTIFIED:
Files to potentially modify: {files_and_deps.get('files', [])}
File dependencies: {json.dumps(files_and_deps.get('dependencies', {}), indent=2)}

💡 INTELLIGENT INSIGHTS:
- These files were selected based on semantic analysis of your request
- Dependencies indicate the order in which changes should be made
- Consider the ripple effects of changes across these files
"""
        except Exception as e:
            relevant_files_context = f"Could not determine relevant files: {e}"
        
        return f"""
🧠 CODEBASE INTELLIGENCE CONTEXT:

📁 CODEBASE STRUCTURE:
{structure_brief}

{relevant_files_context}

🎯 INSTRUCTION: {instruction}

Based on this analysis, you can make informed decisions about which code elements to target.
Use this intelligence to plan your changes strategically before executing with AST precision.
"""

    def _create_enhanced_prompt(self, instruction: str) -> str:
        """Create an enhanced prompt with codebase intelligence."""
        intelligent_context = self._get_intelligent_context(instruction)
        
        return f"""
{ENHANCED_SYSTEM_PROMPT}

🧠 CODEBASE INTELLIGENCE:
{intelligent_context}

🎯 USER INSTRUCTION: {instruction}

Please execute this instruction using your enhanced capabilities:
1. 🧠 Leverage the codebase intelligence to understand what needs to be changed
2. 🔍 Use search_handle_tool to find relevant code elements  
3. 🔧 Use precise AST tools to make surgical modifications
4. 📊 Consider dependencies and impacts from the analysis
5. ✅ Validate your changes thoroughly with analyze_change_success_tool

Execute with intelligence and precision!
"""

def create_enhanced_executor_agent(
    codebase_path: str = None, 
    max_iterations: int = 30
) -> AgentExecutor:
    """Creates an enhanced agent executor with DAG intelligence and AST precision.
   
    Args:
        codebase_path: Path to the codebase for analysis (optional)
        max_iterations: Maximum number of iterations (default: 30)
        
    Returns:
        An enhanced AgentExecutor instance ready to process complex code tasks
    """
    # Initialize the enhanced agent
    enhanced_agent = EnhancedExecutorAgent(codebase_path, max_iterations)
    
    # Create dynamic prompt that includes codebase intelligence
    def create_dynamic_prompt(instruction: str) -> ChatPromptTemplate:
        enhanced_prompt_text = enhanced_agent._create_enhanced_prompt(instruction)
        
        return ChatPromptTemplate.from_messages([
            ("system", enhanced_prompt_text),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ])
    
    # Initialize the LLM
    llm = ChatOpenAI(
        model="o3",
        api_key=os.getenv("OPENAI_API_KEY")
    )
   
    # Create a wrapper that uses dynamic prompts
    class DynamicPromptAgentExecutor:
        def __init__(self, llm, tools, max_iterations):
            self.llm = llm
            self.tools = tools
            self.max_iterations = max_iterations
            
        async def ainvoke(self, inputs: Dict[str, Any]) -> Dict[str, Any]:
            instruction = inputs.get("input", "")
            
            # Create dynamic prompt based on instruction
            prompt = create_dynamic_prompt(instruction)
            
            # Create agent with dynamic prompt
            agent = create_tool_calling_agent(self.llm, self.tools, prompt)
            
            # Create executor
            executor = AgentExecutor(
                agent=agent,
                tools=self.tools,
                handle_parsing_errors=True,
                verbose=True,
                max_iterations=self.max_iterations,
                max_execution_time=None,
                early_stopping_method="generate"
            )
            
            return await executor.ainvoke(inputs)
    
    return DynamicPromptAgentExecutor(llm, ENHANCED_TOOLS, max_iterations)

async def execute_enhanced_instruction(
    instruction: str, 
    codebase_path: str = None,
    max_iterations: int = 30
) -> Dict[str, Any]:
    """Executes a code-related instruction using the enhanced agent with DAG intelligence."""
    agent_executor = create_enhanced_executor_agent(
        codebase_path=codebase_path,
        max_iterations=max_iterations
    )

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

# Convenience functions for different use cases
async def execute_with_codebase_analysis(
    instruction: str, 
    codebase_path: str, 
    iterations: int = 30
):
    """Execute instruction with full codebase analysis and intelligence."""
    print(f"🚀 Executing with full codebase intelligence: {codebase_path}")
    return await execute_enhanced_instruction(
        instruction=instruction,
        codebase_path=codebase_path,
        max_iterations=iterations
    )

async def execute_with_precision_only(
    instruction: str, 
    iterations: int = 15
):
    """Execute instruction using only AST precision tools (no codebase analysis)."""
    print("🎯 Executing with AST precision tools only")
    return await execute_enhanced_instruction(
        instruction=instruction,
        codebase_path=None,
        max_iterations=iterations
    )

def execute_enhanced_sync(
    instruction: str, 
    codebase_path: str = None, 
    iterations: int = 30
):
    """Synchronous wrapper for enhanced instruction execution."""
    return asyncio.run(execute_enhanced_instruction(
        instruction=instruction,
        codebase_path=codebase_path,
        max_iterations=iterations
    ))

# Example usage patterns and documentation
"""
🎯 USAGE EXAMPLES:

# For complex codebase modifications with full intelligence:
result = await execute_with_codebase_analysis(
    "Add error handling to all database operations",
    codebase_path="/path/to/project"
)

# For targeted modifications with AST precision:
result = await execute_with_precision_only(
    "Fix the syntax error in the calculate_sum function"
)

# For new features requiring codebase understanding:
result = await execute_with_codebase_analysis(
    "Add a new authentication module that integrates with the existing user system",
    codebase_path="/path/to/project"
)

# Synchronous execution:
result = execute_enhanced_sync(
    "Refactor the logging system to use structured logging",
    codebase_path="/path/to/project"
)

🎖️ KEY FEATURES:
1. 🧠 DAG-based codebase intelligence
2. 🔍 Semantic file selection  
3. 🎯 AST-precision editing
4. 📊 Dependency-aware planning
5. ✅ Comprehensive validation
6. 🚀 Autonomous decision making
""" 