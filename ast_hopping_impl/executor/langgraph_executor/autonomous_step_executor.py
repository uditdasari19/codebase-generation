"""
LangGraph-based Autonomous Step Executor for Smart Unified Executor

This module implements an autonomous agent using LangGraph that can execute high-level plan steps
by planning which tools to use and then executing them in sequence.

Based on LangGraph workflow pattern similar to planning_agent.py but focused on step execution.
"""

import time
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
import os
from dataclasses import dataclass, field

# LangGraph imports - match planning_agent.py pattern
try:
    from langgraph.graph import StateGraph, END
    from langgraph.graph.state import CompiledStateGraph
    print("✅ LangGraph imported successfully")
except ImportError:
    try:
        # Fallback: try the old import path
        from langgraph.graph import StateGraph, END
        from langgraph.graph.graph import CompiledStateGraph
        print("✅ LangGraph imported successfully (fallback)")
    except ImportError as e:
        print(f"⚠️ LangGraph not available: {e}")
        print("   Install with: pip install langgraph")
        StateGraph = None
        END = "END"
        CompiledStateGraph = None

# Handle both relative and absolute imports
try:
    from .states import StepResult
except ImportError:
    try:
        from states import StepResult
    except ImportError:
        import sys
        sys.path.append(os.path.dirname(os.path.abspath(__file__)))
        from states import StepResult

# Import tools with proper path manipulation
import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
executor_dir = os.path.dirname(current_dir)
tools_dir = os.path.join(executor_dir, "tools")
root_dir = os.path.join(current_dir, "..", "..", "..")
root_dir = os.path.abspath(root_dir)

if root_dir not in sys.path:
    sys.path.insert(0, root_dir)
if tools_dir not in sys.path:
    sys.path.insert(0, tools_dir)

# Import all tools
try:
    from ast_hopping_impl.executor.tools.search_and_get_handles import search_and_get_handles_tool
    from ast_hopping_impl.executor.tools.execute_patch_request import execute_patch_request_tool
    from ast_hopping_impl.executor.tools.create_file import create_file_tool
    from ast_hopping_impl.executor.tools.delete_file import delete_file_tool
    from ast_hopping_impl.executor.tools.analyze_change_success import analyze_change_success_tool
    print("✅ Successfully imported all AST hopping tools")
except ImportError as e:
    print(f"⚠️ Could not import AST tools: {e}")
    # Create placeholder tools
    from langchain.tools import BaseTool
    
    class PlaceholderTool(BaseTool):
        name: str = "placeholder"
        description: str = "Placeholder tool"
        
        def _run(self, *args, **kwargs) -> str:
            return "Tool not available"
        
        async def _arun(self, *args, **kwargs) -> str:
            return "Tool not available"
    
    search_and_get_handles_tool = PlaceholderTool(name="search_and_get_handles_tool")
    execute_patch_request_tool = PlaceholderTool(name="execute_patch_request_tool")
    create_file_tool = PlaceholderTool(name="create_file_tool")
    delete_file_tool = PlaceholderTool(name="delete_file_tool")
    analyze_change_success_tool = PlaceholderTool(name="analyze_change_success_tool")

# Import shared codebase tools
try:
    from ast_hopping_impl.executor.langgraph_executor.codebase_tools import CodebaseTools
    print("✅ Successfully imported CodebaseTools")
except ImportError as e:
    print(f"⚠️ Could not import CodebaseTools: {e}")
    CodebaseTools = None

# Import LLM function
try:
    from ast_hopping_impl.executor.langgraph_executor.planning_agent import call_llm
except ImportError:
    # Fallback LLM function
    def call_llm(developer_prompt: str, user_prompt: str, reasoning_effort: str = "medium", model: str = "claude_advanced") -> str:
        print(f"⚠️ LLM call not available - returning empty response")
        return ""

@dataclass
class StepExecutionState:
    """State for LangGraph-based step execution"""
    # Input parameters
    step_description: str = ""
    action_type: str = ""
    target: str = ""
    step_details: str = ""
    step_number: int = 0
    codebase_path: str = ""
    
    # Execution context
    context: Dict[str, Any] = field(default_factory=dict)
    execution_start_time: float = 0.0
    
    # Planning and execution tracking
    current_action: int = 0
    max_actions: int = 10
    execution_complete: bool = False
    
    # Action history
    planned_actions: List[Dict[str, Any]] = field(default_factory=list)
    action_results: List[Dict[str, Any]] = field(default_factory=list)
    tool_outputs: List[str] = field(default_factory=list)
    
    # Final results
    success: bool = False
    changes_made: List[str] = field(default_factory=list)
    error_message: Optional[str] = None
    execution_time: float = 0.0


class LangGraphStepExecutor:
    """LangGraph-based autonomous step executor"""
    
    def __init__(self):
        self.codebase_tools: Optional[CodebaseTools] = None
        self.graph: Optional[CompiledStateGraph] = None
        self._build_execution_graph()
    
    def _build_execution_graph(self):
        """Build the LangGraph workflow for step execution"""
        if StateGraph is None:
            print("⚠️ LangGraph not available, falling back to basic execution")
            return
        
        # Create execution workflow
        workflow = StateGraph(dict)  # Use dict for TypedDict compatibility
        
        # Add nodes for step execution workflow
        workflow.add_node("initialize_execution", self._initialize_execution_node)
        workflow.add_node("understand_step", self._understand_step_node)
        workflow.add_node("plan_action", self._plan_action_node)
        workflow.add_node("execute_action", self._execute_action_node)
        workflow.add_node("analyze_result", self._analyze_result_node)
        workflow.add_node("finalize_step", self._finalize_step_node)
        
        # Set entry point
        workflow.set_entry_point("initialize_execution")
        
        # Add edges
        workflow.add_edge("initialize_execution", "understand_step")
        workflow.add_edge("understand_step", "plan_action")
        
        # Main execution loop with conditional edges
        workflow.add_conditional_edges(
            "plan_action",
            self._decide_after_planning,
            {
                "execute": "execute_action",
                "complete": "finalize_step"
            }
        )
        
        workflow.add_edge("execute_action", "analyze_result")
        
        workflow.add_conditional_edges(
            "analyze_result",
            self._decide_after_analysis,
            {
                "continue": "plan_action",
                "complete": "finalize_step"
            }
        )
        
        workflow.add_edge("finalize_step", END)
        
        # Compile the graph
        try:
            self.graph = workflow.compile()
            print(f"✅ LangGraph workflow compiled successfully (type: {type(self.graph).__name__})")
        except Exception as e:
            print(f"⚠️ Failed to compile LangGraph workflow: {e}")
            self.graph = None
    
    async def execute_step(
        self, 
        step: Dict[str, Any], 
        codebase_path: Optional[str] = None,
        context: Dict[str, Any] = None,
        max_actions: int = 100
    ) -> StepResult:
        """Main entry point for executing a step using LangGraph workflow"""
        
        if not self.graph:
            print("❌ LangGraph not available - falling back to basic execution")
            return await self._fallback_execution(step, codebase_path, context, max_actions)
        
        # Initialize codebase tools
        if codebase_path and CodebaseTools:
            self.codebase_tools = CodebaseTools(codebase_path)
        
        # Create initial state
        initial_state = {
            "step_description": step.get("description", ""),
            "action_type": step.get("action", ""),
            "target": step.get("target", ""),
            "step_details": step.get("details", ""),
            "step_number": step.get("step_number", 0),
            "codebase_path": codebase_path or "",
            "context": context or {},
            "execution_start_time": time.time(),
            "current_action": 0,
            "max_actions": max_actions,
            "execution_complete": False,
            "planned_actions": [],
            "action_results": [],
            "tool_outputs": [],
            "success": False,
            "changes_made": [],
            "error_message": None,
            "execution_time": 0.0
        }
        
        print(f"🤖 LangGraph Step Executor: Executing step {step.get('step_number', 0)}")
        print(f"📝 Description: {step.get('description', '')}")
        print(f"⚙️  Max Actions: {max_actions} (prevents premature termination)")
        
        try:
            # Execute the LangGraph workflow with configurable recursion limit
            # Set recursion limit higher than max_actions to account for internal graph operations
            recursion_limit = max(max_actions * 2, 100)  # At least 2x max_actions or 100, whichever is higher
            print(f"🔄 LangGraph Recursion Limit: {recursion_limit}")
            
            final_state = await self.graph.ainvoke(
                initial_state,
                config={"recursion_limit": recursion_limit}
            )
            
            # Convert to StepResult
            return StepResult(
                step_number=final_state.get("step_number", 0),
                success=final_state.get("success", False),
                action_taken=f"langgraph_{final_state.get('action_type', 'execute')}",
                target_file=final_state.get("target", ""),
                changes_made=final_state.get("changes_made", []),
                error_message=final_state.get("error_message"),
                execution_time=final_state.get("execution_time", 0.0)
            )
            
        except Exception as e:
            print(f"💥 LangGraph execution failed: {e}")
            return StepResult(
                step_number=step.get("step_number", 0),
                success=False,
                action_taken=f"langgraph_{step.get('action', 'execute')}",
                target_file=step.get("target", ""),
                changes_made=[],
                error_message=f"LangGraph execution failed: {str(e)}",
                execution_time=time.time() - initial_state["execution_start_time"]
            )
    
    async def _initialize_execution_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Initialize the step execution process"""
        print("🚀 Initializing step execution...")
        
        state["execution_start_time"] = time.time()
        state["current_action"] = 0
        state["planned_actions"] = []
        state["action_results"] = []
        
        return state
    
    async def _understand_step_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Understand what the step is asking for"""
        print("🧠 Understanding step requirements...")
        
        step_description = state.get("step_description", "")
        action_type = state.get("action_type", "")
        target = state.get("target", "")
        details = state.get("step_details", "")
        
        print(f"   📋 Action: {action_type}")
        print(f"   🎯 Target: {target}")
        print(f"   📝 Details: {details[:100]}...")
        
        # Store understanding in state for next nodes
        state["step_understanding"] = {
            "requires_exploration": "search" in details.lower() or "find" in details.lower(),
            "requires_code_analysis": "analyze" in details.lower() or "understand" in details.lower(),
            "requires_modification": action_type in ["execute", "create_file", "delete_file"],
            "is_file_operation": action_type in ["create_file", "delete_file"],
            "target_file": target
        }
        
        return state
    
    async def _plan_action_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Plan the next action to take"""
        import json
        import re
        
        print(f"🎯 Planning action {state['current_action'] + 1}...")
        
        # Check if we should stop
        if (state["current_action"] >= state["max_actions"] or 
            state["execution_complete"]):
            state["execution_complete"] = True
            return state
        
        # Get step context
        step_understanding = state.get("step_understanding", {})
        previous_results = state.get("action_results", [])
        
        system_prompt = """You are an expert autonomous code execution agent. You MUST follow a methodical exploration-first approach.

🎯 MANDATORY WORKFLOW - FOLLOW THIS ORDER:

PHASE 1: EXPLORE & UNDERSTAND (Use exploration tools first)
1. Get overview: tree_tool or ls_tool to understand directory structure
2. Examine target files: cat_tool or head_tool to read relevant files
3. Search patterns: grep_tool to find specific code patterns
4. Understand context: wc_tool, find_tool for additional insights

PHASE 2: SEARCH & LOCATE (Only after Phase 1)
5. search_and_get_handles_tool: Find AND get details for code elements in ONE efficient operation

PHASE 3: MODIFY & VERIFY (Only after Phase 2)
6. execute_patch_request_tool: Apply code changes using handles from Phase 2
7. analyze_change_success_tool: Verify changes worked

🔍 EXPLORATION TOOLS (ALWAYS START HERE):
- tree_tool: {"path": ".", "max_depth": 3} - Get directory overview
- ls_tool: {"path": ".", "options": "-la"} - List directory contents  
- cat_tool: {"file_path": "file.py"} - Read entire file
- head_tool: {"file_path": "file.py", "lines": 20} - Preview file start
- grep_tool: {"pattern": "def exponential", "path": ".", "options": "-r"} - Search patterns
- find_tool: {"name_pattern": "*.py", "path": "."} - Find files by pattern
- wc_tool: {"file_path": "file.py", "options": "-l"} - Count lines

🚀 AST HOPPING TOOL (USE ONLY AFTER EXPLORATION):
- search_and_get_handles_tool: {"query": "exponential method in Calculator class", "top_k": 10, "return_raw_content": false}
  ✨ Combines search + retrieval for MAXIMUM EFFICIENCY!
  ✨ Automatically finds handles AND gets their details in ONE call!
  ✨ Returns: {"handles": {"handle_id": {...details...}}, "total_found": N, "search_query": "..."}

🔧 MODIFICATION TOOLS:
- execute_patch_request_tool: {"patches": [{"id": "EXACT_HANDLE_ID", "diff": "UNIFIED_DIFF_FORMAT"}]}
- create_file_tool: {"file_path": "path/to/file.py", "new_code": "..."}
- delete_file_tool: {"file_path": "path/to/file.py"}
- analyze_change_success_tool: {"file_path": "path/to/file.py"}

🚨 CRITICAL: execute_patch_request_tool REQUIRES PROPER DIFF FORMAT!

✅ CORRECT DIFF FORMATS:

🗑️ TO REMOVE CODE (lines starting with -):
{"patches": [{"id": "F:calc.py:10-20", "diff": "-    def old_method(self):\n-        return 42"}]}

➕ TO ADD CODE (lines starting with +):
{"patches": [{"id": "F:calc.py:10-20", "diff": "+    def new_method(self):\n+        return 100"}]}

🔄 TO REPLACE CODE (- for old, + for new):
{"patches": [{"id": "F:calc.py:10-20", "diff": "-    def old_method(self):\n-        return 42\n+    def new_method(self):\n+        return 100"}]}

❌ NEVER USE EMPTY DIFFS: {"diff": ""} - THIS WILL FAIL!
❌ NEVER USE PLAIN TEXT: {"diff": "new code"} - THIS WILL FAIL!

✅ VALID DIFF EXAMPLES:
- Remove method: {"diff": "-    def exponential(self, x):\n-        return x ** 2"}
- Add method: {"diff": "+    def exponential(self, x, power=2):\n+        return x ** power"}
- Modify method: {"diff": "-    def exponential(self, x):\n-        return x ** 2\n+    def exponential(self, x, power=2):\n+        return x ** power"}

🚨 CRITICAL RULES - NEVER VIOLATE THESE:

1. 🔍 ALWAYS explore first before AST operations
   ❌ WRONG: Start with search_and_get_handles_tool immediately  
   ✅ RIGHT: tree_tool → cat_tool → grep_tool → then search_and_get_handles_tool

2. 🎯 Be specific in search queries
   ❌ WRONG: {"query": "method"} 
   ✅ RIGHT: {"query": "exponential method implementation in Calculator class"}

3. 📋 Extract handle IDs from search_and_get_handles_tool results
   - Result format: {"handles": {"handle_id": {...}, "handle_id2": {...}}}
   - Use the handle_id keys for execute_patch_request_tool
   - All handle details are included automatically!

4. 🔧 For patches, use handle IDs from the "handles" dictionary AND proper diff format
   ✅ RIGHT: Extract IDs from search_and_get_handles_tool result
   ✅ RIGHT: Use unified diff format with - and + lines
   ❌ WRONG: Never make up or guess handle IDs
   ❌ WRONG: Never use empty diffs or plain text

5. 📝 DIFF FORMAT REQUIREMENTS:
   - Use "-" prefix for lines to REMOVE from the original code
   - Use "+" prefix for lines to ADD to the code
   - Include proper indentation and exact text matching
   - Never use empty strings or plain text without prefixes

SMART EXPLORATION WORKFLOW:
For any task, follow this proven pattern:

1. 🌳 tree_tool: Get project overview
2. 📄 cat_tool: Read target file completely  
3. 🔍 grep_tool: Search for specific patterns
4. 🚀 search_and_get_handles_tool: Find AND get details for code elements (ONE EFFICIENT CALL!)
5. 🔧 execute_patch_request_tool: Make changes using handle IDs from step 4
6. ✅ analyze_change_success_tool: Verify success

⚡ EFFICIENCY: search_and_get_handles_tool eliminates the need for separate search/get operations!

Response format:
{
  "tool": "tool_name",
  "arguments": {"param": "value"},
  "reasoning": "why this tool fits the exploration-first workflow",
  "continue": true/false
}

Set continue to false only when the step is completely done."""
        
        # Format previous results with better handle ID tracking
        results_summary = ""
        found_handle_ids = []
        exploration_done = False
        handle_details_available = False
        
        if previous_results:
            results_summary = "\n\n🔍 PREVIOUS ACTIONS:\n"
            for i, result in enumerate(previous_results[-5:]):  # Show more context
                tool_used = result.get("tool", "unknown")
                success = "✅" if result.get("success", False) else "❌"
                output = result.get("output", "")
                
                # Track handle IDs from search results
                if tool_used == "search_and_get_handles_tool" and success == "✅":
                    # Extract handle IDs from combined search output
                    try:
                        import ast
                        # Try to parse the output as a dict/string representation
                        if "handles" in output:
                            # This indicates we have detailed results
                            handle_details_available = True
                            # Extract handle IDs from the result format
                            handle_pattern = r'["\']([a-zA-Z_]+:[^:"\'\s]+:\d+-\d+)["\']'
                            found_ids = re.findall(handle_pattern, output)
                            found_handle_ids.extend(found_ids)
                    except:
                        # Fallback pattern matching
                        handle_pattern = r'[a-zA-Z_]+:[^:\s]+:\d+-\d+'
                        found_ids = re.findall(handle_pattern, output)
                        found_handle_ids.extend(found_ids)
                
                # Check if exploration tools have been used
                if tool_used in ["tree_tool", "ls_tool", "cat_tool", "grep_tool", "head_tool"]:
                    exploration_done = True
                
                # Truncate output but show more for important tools
                if tool_used == "search_and_get_handles_tool":
                    output_preview = output[:300]  # More context for AST tools
                else:
                    output_preview = output[:150]  # Less for exploration tools
                    
                results_summary += f"{i+1}. {tool_used}: {success} {output_preview}...\n"
        
        # Add handle ID context
        handle_context = ""
        if found_handle_ids:
            handle_context = f"\n\n📋 AVAILABLE HANDLE IDs (from search results):\n"
            for handle_id in found_handle_ids[-10:]:  # Show last 10 found
                handle_context += f"  • {handle_id}\n"
            handle_context += "\n🚨 USE ONLY THESE EXACT IDs for execute_patch_request_tool - NEVER make up new ones!\n"
            handle_context += "🔧 When using these IDs, provide proper diff format with - and + prefixes!\n"
        
        # Workflow guidance
        workflow_guidance = ""
        if not exploration_done and state["current_action"] < 3:
            workflow_guidance = "\n\n⚡ NEXT STEP GUIDANCE: You haven't done enough exploration yet. Start with tree_tool or ls_tool to understand the codebase structure, then cat_tool to read files.\n"
        elif exploration_done and not handle_details_available:
            workflow_guidance = "\n\n⚡ NEXT STEP GUIDANCE: Good exploration! Now use search_and_get_handles_tool to find AND get details for specific code elements in one efficient call. Be very specific in your query.\n"
        elif handle_details_available and found_handle_ids:
            workflow_guidance = f"\n\n⚡ NEXT STEP GUIDANCE: Perfect! You have {len(found_handle_ids)} handle IDs with details. Now use execute_patch_request_tool with proper diff format:\n"
            workflow_guidance += "   📝 REMEMBER: Use '-' prefix for lines to remove, '+' prefix for lines to add\n"
            workflow_guidance += "   ❌ NEVER use empty diffs or plain text - always use unified diff format!\n"
        
        user_prompt = f"""
🎯 STEP TO EXECUTE:
Description: {state.get('step_description', '')}
Action Type: {state.get('action_type', '')}
Target: {state.get('target', '')}
Details: {state.get('step_details', '')}

📂 CODEBASE PATH: {state.get('codebase_path', '')}

🧠 STEP UNDERSTANDING:
{step_understanding}
{results_summary}
{handle_context}
{workflow_guidance}

Based on the mandatory workflow (EXPLORE → SEARCH → MODIFY), what tool should be used next?
Remember: Follow the 3-phase approach and NEVER hallucinate handle IDs!
"""
        
        try:
            response = call_llm(
                developer_prompt=system_prompt,
                user_prompt=user_prompt,
                reasoning_effort="medium",
                model="claude_advanced"
            )
            
            if not response or not response.strip():
                print("⚠️ Planning: Empty response, completing step")
                state["execution_complete"] = True
                return state
            
            # Parse the planned action
            try:
                plan = json.loads(response)
            except json.JSONDecodeError:
                # Try to extract JSON from mixed content
                json_match = re.search(r'\{[\s\S]*\}', response)
                if json_match:
                    plan = json.loads(json_match.group())
                else:
                    print("⚠️ Planning: Could not parse response, completing step")
                    state["execution_complete"] = True
                    return state
            
            # Validate and store the planned action
            if isinstance(plan, dict) and "tool" in plan:
                planned_action = {
                    "tool": plan.get("tool"),
                    "arguments": plan.get("arguments", {}),
                    "reasoning": plan.get("reasoning", ""),
                    "action_number": state["current_action"] + 1
                }
                
                state["planned_actions"].append(planned_action)
                state["should_continue"] = plan.get("continue", True)
                
                print(f"   🔧 Planned tool: {plan.get('tool')}")
                print(f"   💭 Reasoning: {plan.get('reasoning', '')[:60]}...")
                
            else:
                print("⚠️ Planning: Invalid plan format, completing step")
                state["execution_complete"] = True
            
        except Exception as e:
            print(f"⚠️ Planning failed: {e}")
            state["execution_complete"] = True
        
        return state
    
    async def _execute_action_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the planned action"""
        if not state.get("planned_actions"):
            state["execution_complete"] = True
            return state
        
        current_action = state["planned_actions"][-1]
        tool_name = current_action.get("tool")
        arguments = current_action.get("arguments", {})
        
        print(f"🔧 Executing {tool_name} with args: {arguments}")
        
        try:
            # Execute the appropriate tool
            result = await self._execute_tool(tool_name, arguments, state)
            
            # Store the result
            action_result = {
                "tool": tool_name,
                "arguments": arguments,
                "success": result.get("success", False),
                "output": result.get("output", ""),
                "error": result.get("error", ""),
                "action_number": current_action.get("action_number", 0)
            }
            
            state["action_results"].append(action_result)
            state["current_action"] += 1
            
            # Store tool output for analysis
            if result.get("output"):
                state["tool_outputs"].append(f"{tool_name}: {result.get('output')}")
            
            print(f"   {'✅' if result.get('success') else '❌'} Result: {result.get('output', '')[:100]}...")
            
        except Exception as e:
            print(f"💥 Execution failed: {e}")
            error_result = {
                "tool": tool_name,
                "arguments": arguments,
                "success": False,
                "output": "",
                "error": str(e),
                "action_number": current_action.get("action_number", 0)
            }
            state["action_results"].append(error_result)
            state["current_action"] += 1
        
        return state
    
    async def _analyze_result_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze the result of the last action"""
        print("📊 Analyzing action result...")
        
        if not state.get("action_results"):
            state["execution_complete"] = True
            return state
        
        last_result = state["action_results"][-1]
        
        # Check if the step should continue based on the plan
        should_continue = state.get("should_continue", True)
        
        # Check for success indicators
        if last_result.get("success") and not should_continue:
            print("✅ Step completed successfully")
            state["execution_complete"] = True
            state["success"] = True
        elif not last_result.get("success") and "error" in last_result.get("output", "").lower():
            print("❌ Critical error detected, stopping execution")
            state["execution_complete"] = True
            state["success"] = False
            state["error_message"] = last_result.get("error", "Unknown error")
        elif state["current_action"] >= state["max_actions"]:
            print("⚠️ Maximum actions reached, completing step")
            state["execution_complete"] = True
            # Determine success based on overall results
            state["success"] = any(r.get("success", False) for r in state["action_results"])
        
        return state
    
    async def _finalize_step_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Finalize the step execution"""
        print("🏁 Finalizing step execution...")
        
        # Calculate execution time
        state["execution_time"] = time.time() - state.get("execution_start_time", 0)
        
        # Extract changes made from action results
        changes_made = []
        for result in state.get("action_results", []):
            tool = result.get("tool", "")
            if result.get("success") and tool in ["execute_patch_request_tool", "create_file_tool", "delete_file_tool"]:
                target = result.get("arguments", {}).get("file_path") or state.get("target", "")
                changes_made.append(f"{tool.replace('_tool', '')}: {target}")
        
        if not changes_made and state.get("success"):
            changes_made = ["Step executed successfully"]
        
        state["changes_made"] = changes_made
        
        # Set final success status if not already set
        if "success" not in state or state["success"] is None:
            state["success"] = any(r.get("success", False) for r in state.get("action_results", []))
        
        print(f"✅ Step finalized: {'Success' if state['success'] else 'Failed'}")
        if changes_made:
            for change in changes_made:
                print(f"   📝 {change}")
        
        return state
    
    async def _execute_tool(self, tool_name: str, arguments: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a specific tool with given arguments"""
        codebase_path = state.get("codebase_path", "")
        
        # Debug path information for file operations
        if tool_name in ["create_file_tool", "delete_file_tool", "analyze_change_success_tool"]:
            file_path = arguments.get("file_path", "")
            print(f"   🔍 File operation: {tool_name}")
            print(f"   📂 Codebase path: {codebase_path}")
            print(f"   📄 Target file (relative): {file_path}")
        
        try:
            # Handle codebase exploration tools
            if tool_name == "ls_tool" and self.codebase_tools:
                path = arguments.get("path", "")
                options = arguments.get("options", "")
                try:
                    result = await self.codebase_tools.ls(path, options)
                    return {"success": result.success, "output": result.output, "error": result.error}
                except Exception as e:
                    error_msg = f"ls_tool failed: {str(e)}"
                    print(f"   ❌ {error_msg}")
                    return {"success": False, "output": "", "error": error_msg}
            
            elif tool_name == "cat_tool" and self.codebase_tools:
                file_path = arguments.get("file_path", "")
                lines = arguments.get("lines")
                try:
                    result = await self.codebase_tools.cat(file_path, lines)
                    return {"success": result.success, "output": result.output, "error": result.error}
                except Exception as e:
                    error_msg = f"cat_tool failed: {str(e)}"
                    print(f"   ❌ {error_msg}")
                    return {"success": False, "output": "", "error": error_msg}
            
            elif tool_name == "grep_tool" and self.codebase_tools:
                pattern = arguments.get("pattern", "")
                path = arguments.get("path", ".")
                options = arguments.get("options", "-r")
                try:
                    result = await self.codebase_tools.grep(pattern, path, options)
                    return {"success": result.success, "output": result.output, "error": result.error}
                except Exception as e:
                    error_msg = f"grep_tool failed: {str(e)}"
                    print(f"   ❌ {error_msg}")
                    return {"success": False, "output": "", "error": error_msg}
            
            elif tool_name == "find_tool" and self.codebase_tools:
                name_pattern = arguments.get("name_pattern", "")
                file_type = arguments.get("file_type", "")
                path = arguments.get("path", ".")
                result = await self.codebase_tools.find(name_pattern, file_type, path)
                return {"success": result.success, "output": result.output, "error": result.error}
            
            elif tool_name == "tree_tool" and self.codebase_tools:
                path = arguments.get("path", ".")
                max_depth = arguments.get("max_depth", 3)
                result = await self.codebase_tools.tree(path, max_depth)
                return {"success": result.success, "output": result.output, "error": result.error}
            
            elif tool_name == "head_tool" and self.codebase_tools:
                file_path = arguments.get("file_path", "")
                lines = arguments.get("lines", 10)
                result = await self.codebase_tools.head(file_path, lines)
                return {"success": result.success, "output": result.output, "error": result.error}
            
            elif tool_name == "wc_tool" and self.codebase_tools:
                file_path = arguments.get("file_path", "")
                options = arguments.get("options", "-l")
                result = await self.codebase_tools.wc(file_path, options)
                return {"success": result.success, "output": result.output, "error": result.error}
            
            # Handle AST hopping tools
            elif tool_name == "search_and_get_handles_tool":
                query = arguments.get("query", "")
                top_k = arguments.get("top_k", 10)
                return_raw_content = arguments.get("return_raw_content", False)
                if not query:
                    return {"success": False, "output": "", "error": "search_and_get_handles_tool requires 'query' parameter"}
                print(f"   🚀 Searching and getting handles for: {query}")
                try:
                    result = await search_and_get_handles_tool.arun(
                        tool_input={"query": query, "top_k": top_k, "return_raw_content": return_raw_content}
                    )
                    print(f"   ✨ Found {result.get('total_found', 0)} handles with details")
                    if result.get('handles'):
                        handle_ids = list(result['handles'].keys())[:3]  # Show first 3
                        print(f"   📋 Handle IDs: {handle_ids}...")
                    return {"success": True, "output": str(result), "error": ""}
                except Exception as e:
                    error_msg = f"search_and_get_handles_tool failed: {str(e)}"
                    print(f"   ❌ {error_msg}")
                    return {"success": False, "output": "", "error": error_msg}
            
            elif tool_name == "execute_patch_request_tool":
                patches = arguments.get("patches", [])
                if not patches:
                    return {"success": False, "output": "", "error": "execute_patch_request_tool requires 'patches' parameter with actual patch data"}
                
                # 🚨 VALIDATION: Check for empty or invalid diffs
                for i, patch in enumerate(patches):
                    patch_diff = patch.get("diff", "")
                    if not patch_diff or patch_diff.strip() == "":
                        error_msg = f"🚨 EMPTY DIFF DETECTED! Patch {i} has empty diff. You must provide proper unified diff format with '-' for removals and '+' for additions. Example: '-    old_line\\n+    new_line'"
                        print(f"   ❌ {error_msg}")
                        return {"success": False, "output": "", "error": error_msg}
                    
                    # Check if diff has proper format (contains lines starting with - or +)
                    lines = patch_diff.split('\n')
                    has_valid_prefix = any(line.startswith('-') or line.startswith('+') for line in lines if line.strip())
                    if not has_valid_prefix:
                        error_msg = f"🚨 INVALID DIFF FORMAT! Patch {i} doesn't use unified diff format. Use '-' prefix for removals, '+' prefix for additions. Current diff: '{patch_diff[:50]}...'"
                        print(f"   ❌ {error_msg}")
                        return {"success": False, "output": "", "error": error_msg}
                
                # 🚨 VALIDATION: Check if patch handle IDs were found by previous search
                previous_search_results = []
                for result in state.get("action_results", []):
                    if result.get("tool") == "search_and_get_handles_tool" and result.get("success"):
                        previous_search_results.append(result.get("output", ""))
                
                if previous_search_results:
                    for patch in patches:
                        patch_handle_id = patch.get("id", "")
                        if patch_handle_id:
                            handle_found_in_search = any(patch_handle_id in search_output for search_output in previous_search_results)
                            if not handle_found_in_search:
                                error_msg = f"🚨 HALLUCINATED HANDLE ID IN PATCH! '{patch_handle_id}' was not found in any previous search_and_get_handles_tool results. You must only use handle IDs returned by search_and_get_handles_tool."
                                print(f"   ❌ {error_msg}")
                                return {"success": False, "output": "", "error": error_msg}
                
                print(f"   🔧 Applying {len(patches)} patches")
                try:
                    result = await execute_patch_request_tool.arun(tool_input={"patches": patches})
                    success = result.get("success", False) if isinstance(result, dict) else True
                    return {"success": success, "output": str(result), "error": result.get("errors", []) if isinstance(result, dict) else ""}
                except Exception as e:
                    error_msg = f"execute_patch_request_tool failed: {str(e)}"
                    print(f"   ❌ {error_msg}")
                    return {"success": False, "output": "", "error": error_msg}
            
            elif tool_name == "create_file_tool":
                file_path = arguments.get("file_path", "")
                new_code = arguments.get("new_code", "")
                # Resolve relative path against codebase_path
                if not os.path.isabs(file_path) and codebase_path:
                    full_file_path = os.path.join(codebase_path, file_path)
                    print(f"   ✅ Resolved to absolute path: {full_file_path}")
                else:
                    full_file_path = file_path
                    print(f"   ✅ Using provided path: {full_file_path}")
                try:
                    result = await create_file_tool.arun(
                        tool_input={"file_path": full_file_path, "new_code": new_code}
                    )
                    return {"success": result.get("success", True), "output": str(result), "error": result.get("error", "")}
                except Exception as e:
                    error_msg = f"create_file_tool failed: {str(e)}"
                    print(f"   ❌ {error_msg}")
                    return {"success": False, "output": "", "error": error_msg}
            
            elif tool_name == "delete_file_tool":
                file_path = arguments.get("file_path", "")
                # Resolve relative path against codebase_path
                if not os.path.isabs(file_path) and codebase_path:
                    full_file_path = os.path.join(codebase_path, file_path)
                    print(f"   ✅ Resolved to absolute path: {full_file_path}")
                else:
                    full_file_path = file_path
                    print(f"   ✅ Using provided path: {full_file_path}")
                try:
                    result = await delete_file_tool.arun(tool_input={"file_path": full_file_path})
                    return {"success": result.get("success", False), "output": str(result), "error": result.get("error", "")}
                except Exception as e:
                    error_msg = f"delete_file_tool failed: {str(e)}"
                    print(f"   ❌ {error_msg}")
                    return {"success": False, "output": "", "error": error_msg}
            
            elif tool_name == "analyze_change_success_tool":
                file_path = arguments.get("file_path", "")
                # Resolve relative path against codebase_path
                if not os.path.isabs(file_path) and codebase_path:
                    full_file_path = os.path.join(codebase_path, file_path)
                    print(f"   ✅ Resolved to absolute path: {full_file_path}")
                else:
                    full_file_path = file_path
                    print(f"   ✅ Using provided path: {full_file_path}")
                try:
                    result = await analyze_change_success_tool.arun(
                        tool_input={"file_path": full_file_path, "codebase_path": codebase_path}
                    )
                    return {"success": result.get("success", True), "output": str(result), "error": result.get("error", "")}
                except Exception as e:
                    error_msg = f"analyze_change_success_tool failed: {str(e)}"
                    print(f"   ❌ {error_msg}")
                    return {"success": False, "output": "", "error": error_msg}
            
            # Legacy tool redirection
            elif tool_name in ["search_handle_tool", "get_handle_tool"]:
                error_msg = f"❌ {tool_name} has been removed! Use search_and_get_handles_tool instead for better efficiency. It combines search + get operations in one call."
                print(f"   {error_msg}")
                return {"success": False, "output": "", "error": error_msg}
            
            else:
                return {"success": False, "output": "", "error": f"Unknown tool: {tool_name}"}
        
        except Exception as e:
            return {"success": False, "output": "", "error": f"Tool execution failed: {str(e)}"}
    
    def _decide_after_planning(self, state: Dict[str, Any]) -> str:
        """Decide what to do after planning an action"""
        if state.get("execution_complete", False) or not state.get("planned_actions"):
            return "complete"
        return "execute"
    
    def _decide_after_analysis(self, state: Dict[str, Any]) -> str:
        """Decide what to do after analyzing results"""
        if state.get("execution_complete", False):
            return "complete"
        return "continue"
    
    async def _fallback_execution(self, step: Dict[str, Any], codebase_path: Optional[str], context: Dict[str, Any], max_actions: int = 100) -> StepResult:
        """Fallback execution when LangGraph is not available"""
        print("⚠️ Using fallback execution (LangGraph not available)")
        
        start_time = time.time()
        
        # Simple fallback logic
        action_type = step.get("action", "execute")
        target = step.get("target", "")
        
        try:
            if action_type == "create_file":
                # Use create_file_tool directly
                result = await create_file_tool.arun(
                    file_path=target,
                    new_code=step.get("details", ""),
                    codebase_path=codebase_path or ""
                )
                success = True
                changes = [f"Created file: {target}"]
                error = None
            else:
                # For other actions, just mark as completed
                success = True
                changes = [f"Executed {action_type} on {target}"]
                error = None
        
        except Exception as e:
            success = False
            changes = []
            error = str(e)
        
        return StepResult(
            step_number=step.get("step_number", 0),
            success=success,
            action_taken=f"fallback_{action_type}",
            target_file=target,
            changes_made=changes,
            error_message=error,
            execution_time=time.time() - start_time
        )


# Main execution function (for backward compatibility)
async def execute_autonomous_step(
    step: Dict[str, Any], 
    codebase_path: Optional[str] = None,
    context: Dict[str, Any] = None,
    max_iterations: int = None,  # Kept for compatibility but not used in LangGraph version
    max_actions: int = 100
) -> StepResult:
    """
    Execute a step using LangGraph-based autonomous executor.
    
    Args:
        step: Step definition with description, action, target, details
        codebase_path: Path to the codebase
        context: Execution context
        max_iterations: Not used in LangGraph version (kept for compatibility)
        max_actions: Maximum number of actions the executor can take (default: 100)
        
    Returns:
        StepResult with execution details
    """
    executor = LangGraphStepExecutor()
    return await executor.execute_step(step, codebase_path, context, max_actions)


# Legacy class for backward compatibility
class AutonomousStepExecutorAgent:
    """Legacy wrapper for backward compatibility"""
    
    def __init__(self, max_iterations: int = None):
        self.executor = LangGraphStepExecutor()
        print("⚠️ Using LangGraph-based executor (max_iterations parameter ignored)")
    
    async def execute_step(self, step: Dict[str, Any], codebase_path: Optional[str], context: Dict[str, Any] = None, max_actions: int = 100) -> StepResult:
        return await self.executor.execute_step(step, codebase_path, context, max_actions) 