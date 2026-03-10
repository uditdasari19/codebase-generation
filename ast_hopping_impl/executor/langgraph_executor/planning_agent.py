"""
Smart Planning Agent - LLM-Driven Tool-Based Codebase Exploration

This module implements a planning agent that works like a real agent executor,
using an LLM to reason about codebase exploration and tools to gather information.

KEY FEATURES:
1. LLM-driven codebase exploration using command-line style tools
2. Intelligent tool selection and reasoning for codebase understanding
3. Dynamic exploration strategy based on user instructions
4. Agent-like workflow: reason -> use tools -> analyze -> plan steps
5. Real command-line tools: ls, grep, cat, find, etc.
6. Context-aware step generation based on actual findings
7. Iterative exploration with learning and adaptation
"""

import asyncio
import json
import os
import re
import subprocess
import platform
from typing import Dict, Any, List, Optional, Union, Callable
from datetime import datetime
from dataclasses import dataclass, field
from pathlib import Path

# Import shared codebase tools
try:
    from .codebase_tools import CodebaseTools, ToolResult
    print("✅ Successfully imported CodebaseTools via relative import")
except ImportError:
    try:
        from ast_hopping_impl.executor.langgraph_executor.codebase_tools import CodebaseTools, ToolResult
        print("✅ Successfully imported CodebaseTools via absolute import")
    except ImportError as e:
        print(f"⚠️ Could not import CodebaseTools: {e}")
        # Create placeholder classes to prevent import errors
        class CodebaseTools:
            def __init__(self, codebase_path: str):
                self.codebase_path = codebase_path
                print(f"⚠️ Using placeholder CodebaseTools for {codebase_path}")
        
        class ToolResult:
            def __init__(self, success: bool, output: str, error: str = ""):
                self.success = success
                self.output = output
                self.error = error

try:
    from langgraph.graph import StateGraph, END
    from langgraph.graph.state import CompiledStateGraph
except ImportError:
    print("⚠️ LangGraph not available for iterative planning. Install with: pip install langgraph")
    StateGraph = None
    END = "END"
    CompiledStateGraph = None

# Handle both relative and absolute imports
try:
    # Try relative imports first (when run as module)
    from .states import StepResult, ValidationResult, CodebaseAnalysis, FileSelection, CodePlan
except ImportError:
    # Fallback to absolute imports (when run directly)
    try:
        from states import StepResult, ValidationResult, CodebaseAnalysis, FileSelection, CodePlan
    except ImportError:
        # If still failing, try adding current directory to path
        import sys
        import os
        sys.path.append(os.path.dirname(os.path.abspath(__file__)))
        from states import StepResult, ValidationResult, CodebaseAnalysis, FileSelection, CodePlan

try:
    from models import call_llm
except ImportError:
    # Handle case where models is not available
    def call_llm(*args, **kwargs):
        raise ImportError("models module not available")

@dataclass
class PlanningContext:
    """Context for planning operations"""
    user_instruction: str
    codebase_path: str
    completed_steps: List[Dict[str, Any]]
    step_results: List[Any]
    validation_results: List[Any]
    execution_context: Dict[str, Any]
    learned_patterns: Dict[str, Any]
    failure_history: List[Dict[str, Any]]
    replan_count: int = 0
    total_steps_planned: int = 0

# ToolResult is now imported from shared codebase_tools

@dataclass
class ExplorationState:
    """Current state of codebase exploration"""
    findings: List[str] = field(default_factory=list)
    directory_structure: Dict[str, Any] = field(default_factory=dict)
    relevant_files: List[str] = field(default_factory=list)
    code_analysis: Dict[str, Any] = field(default_factory=dict)
    next_actions: List[str] = field(default_factory=list)
    file_contents: Dict[str, str] = field(default_factory=dict)  # Store actual file contents
    discovered_files: List[str] = field(default_factory=list)  # Files found by ls/find commands

@dataclass
class IterativeExplorationState:
    """State for iterative LangGraph-based exploration"""
    user_instruction: str = ""
    codebase_path: str = ""
    
    # Exploration tracking
    current_step: int = 0
    max_exploration_steps: int = 10
    exploration_complete: bool = False
    
    # Cumulative findings
    exploration_history: List[Dict[str, Any]] = field(default_factory=list)
    file_contents: Dict[str, str] = field(default_factory=dict)
    discovered_files: List[str] = field(default_factory=list)
    key_findings: List[str] = field(default_factory=list)
    
    # Planning context
    planning_context: Optional[PlanningContext] = None
    
    # Final output
    implementation_steps: List[Dict[str, Any]] = field(default_factory=list)
    completion_assessment: Dict[str, Any] = field(default_factory=dict)

# CodebaseTools is now imported from shared codebase_tools

class IterativeExplorationAgent:
    """LangGraph-based iterative exploration agent"""
    
    def __init__(self):
        self.tools = None
        self.graph: Optional[CompiledStateGraph] = None
        self._build_exploration_graph()
    
    def _build_exploration_graph(self):
        """Build the iterative exploration LangGraph workflow"""
        if StateGraph is None:
            print("⚠️ LangGraph not available, using fallback exploration")
            return
            
        # Create iterative exploration graph
        workflow = StateGraph(dict)  # Use dict for TypedDict compatibility
        
        # Add nodes for iterative exploration
        workflow.add_node("initialize_exploration", self._initialize_exploration_node)
        workflow.add_node("plan_next_action", self._plan_next_action_node)
        workflow.add_node("execute_action", self._execute_action_node)
        workflow.add_node("analyze_findings", self._analyze_findings_node)
        workflow.add_node("generate_steps", self._generate_steps_node)
        
        # Set entry point
        workflow.set_entry_point("initialize_exploration")
        
        # Add edges
        workflow.add_edge("initialize_exploration", "plan_next_action")
        
        # Main exploration loop with conditional edges
        workflow.add_conditional_edges(
            "plan_next_action",
            self._decide_after_planning,
            {
                "explore": "execute_action",
                "complete": "generate_steps"
            }
        )
        
        workflow.add_edge("execute_action", "analyze_findings")
        
        workflow.add_conditional_edges(
            "analyze_findings", 
            self._decide_after_analysis,
            {
                "continue": "plan_next_action",
                "complete": "generate_steps"
            }
        )
        
        workflow.add_edge("generate_steps", END)
        
        # Compile the graph
        self.graph = workflow.compile()
    
    async def explore_and_plan(self, context: PlanningContext) -> List[Dict[str, Any]]:
        """Main entry point for iterative exploration and planning"""
        
        if not self.graph:
            print("❌ LangGraph not available - cannot proceed without iterative exploration")
            return []
        
        # Initialize tools
        self.tools = CodebaseTools(context.codebase_path)
        
        # Create initial state
        initial_state = {
            "user_instruction": context.user_instruction,
            "codebase_path": context.codebase_path,
            "current_step": 0,
            "max_exploration_steps": 25,  # Reasonable limit
            "exploration_complete": False,
            "exploration_history": [],
            "file_contents": {},
            "discovered_files": [],
            "key_findings": [],
            "completed_steps": context.completed_steps,  # Add for step generation
            "planning_context": context.__dict__,
            "implementation_steps": [],
            "completion_assessment": {}
        }
        
        print("🔄 Starting iterative LangGraph-based exploration...")
        
        # Execute the exploration workflow with increased recursion limit
        final_state = await self.graph.ainvoke(
            initial_state, 
            config={"recursion_limit": 100}
        )
        
        return final_state.get("implementation_steps", [])
    
    async def _initialize_exploration_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Initialize the exploration process"""
        print("🚀 Initializing iterative exploration...")
        
        # Start with basic directory structure
        initial_action = {
            "tool": "ls",
            "args": [""],
            "purpose": "Get overview of codebase structure",
            "step": 0
        }
        
        state["exploration_history"] = [initial_action]
        state["current_step"] = 0
        
        return state
    
    async def _plan_next_action_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Use LLM to plan the next exploration action"""
        print(f"🧠 Planning next exploration action (step {state['current_step'] + 1})...")
        
        # Check if we should stop exploring
        if (state["current_step"] >= state["max_exploration_steps"] or 
            state["exploration_complete"]):
            state["exploration_complete"] = True
            return state
        
        # Get exploration history summary
        history_summary = self._summarize_exploration_history(state)
        
        system_prompt = """You are an expert codebase explorer planning the next exploration action.

CRITICAL: When analyzing code, DO NOT trust docstrings, comments, or variable names blindly. Focus on understanding actual code implementation to determine what it truly does.

Based on the exploration so far, decide what to explore next. You have these tools:
- ls: List directory contents
- cat: Read file contents (automatically reads full file for small files, truncates large files)
- grep: Search for patterns
- find: Find files by name/pattern

IMPORTANT: Use standard Unix command syntax for arguments:

Examples:
- ls: {"tool": "ls", "args": [".", "-la"]}
- cat: {"tool": "cat", "args": ["filename.py"]} (reads full file)
- cat: {"tool": "cat", "args": ["filename.py", "50"]} (reads first 50 lines)
- grep: {"tool": "grep", "args": ["pattern", ".", "-r"]}
- find: {"tool": "find", "args": [".", "-type", "f"]} or {"tool": "find", "args": [".", "-name", "*.py"]}

For cat command: 
- Use just filename to read the full file (recommended for understanding complete structure)
- Add a number as second argument to limit lines if you only need a preview

Choose ONE action that will help understand what already exists related to the user instruction.

Response format:
{
  "action": {
    "tool": "tool_name",
    "args": ["arg1", "arg2", "arg3"],
    "purpose": "why this action is needed"
  },
  "reasoning": "why this specific action helps",
  "continue": true/false
}

Set continue to false if you think you have enough information to generate implementation steps."""
        
        user_prompt = f"""
USER INSTRUCTION: {state['user_instruction']}

EXPLORATION SO FAR:
{history_summary}

KEY FINDINGS SO FAR:
{self._format_key_findings(state)}

What should be the next exploration action to better understand the codebase and what's already implemented?
"""
        
        try:
            response = call_llm(
                developer_prompt=system_prompt,
                user_prompt=user_prompt,
                reasoning_effort="medium",
                model="claude_advanced"
            )
            
            if not response or not response.strip():
                print("⚠️ Planning: Empty response from LLM, stopping exploration")
                state["exploration_complete"] = True
                return state
            
            # Use the robust JSON extraction method that handles explanatory text
            try:
                # First try direct parsing
                plan = json.loads(response)
            except json.JSONDecodeError:
                # Fall back to extracting JSON from mixed content
                try:
                    import re
                    # Look for JSON object pattern in the response
                    json_pattern = r'\{[\s\S]*?\}'
                    match = re.search(json_pattern, response)
                    if match:
                        plan = json.loads(match.group())
                    else:
                        print(f"⚠️ Planning: No JSON object found in response")
                        print(f"   Raw response preview: {response[:500]}...")
                        state["exploration_complete"] = True
                        return state
                except json.JSONDecodeError as je:
                    print(f"⚠️ Planning: JSON parsing failed even after extraction: {je}")
                    print(f"   Raw response preview: {response[:500]}...")
                    state["exploration_complete"] = True
                    return state
            
            if not plan.get("continue", True):
                state["exploration_complete"] = True
                print("🎯 LLM determined exploration is sufficient")
            else:
                action = plan.get("action", {})
                if action:
                    state["exploration_history"].append({
                        **action,
                        "step": state["current_step"] + 1,
                        "reasoning": plan.get("reasoning", "")
                    })
                    print(f"📋 Planned: {action.get('tool')} {' '.join(action.get('args', []))} - {action.get('purpose')}")
                else:
                    state["exploration_complete"] = True
                    
        except Exception as e:
            print(f"⚠️ Planning failed: {e}, stopping exploration")
            state["exploration_complete"] = True
        
        return state
    
    async def _execute_action_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the planned exploration action"""
        
        if not state["exploration_history"]:
            state["exploration_complete"] = True
            return state
        
        # Get the current action to execute
        current_action = state["exploration_history"][-1]
        state["current_step"] = current_action.get("step", state["current_step"] + 1)
        
        tool_name = current_action.get("tool")
        args = current_action.get("args", [])
        purpose = current_action.get("purpose", "")
        
        print(f"🔧 Executing: {tool_name} {' '.join(args)} - {purpose}")
        
        try:
            # Execute the tool
            if tool_name == "ls":
                path = args[0] if args else ""
                options = args[1] if len(args) > 1 else ""
                result = await self.tools.ls(path, options)
            elif tool_name == "cat":
                file_path = args[0] if args else ""
                lines = int(args[1]) if len(args) > 1 and args[1].isdigit() else None
                result = await self.tools.cat(file_path, lines)
                
                # Log what type of read was performed
                if lines:
                    print(f"   📄 Reading first {lines} lines of {file_path}")
                else:
                    print(f"   📄 Reading full content of {file_path}")
            elif tool_name == "grep":
                pattern = args[0] if args else ""
                path = args[1] if len(args) > 1 else "."
                options = args[2] if len(args) > 2 else "-r"
                result = await self.tools.grep(pattern, path, options)
            elif tool_name == "find":
                # Parse Unix-style find arguments: find PATH [options]
                path = "."
                name_pattern = ""
                file_type = ""
                
                # Handle standard Unix find syntax
                if args:
                    # First arg is usually path
                    if args[0] in [".", "./"]:
                        path = "."
                        remaining_args = args[1:]
                    else:
                        path = args[0]
                        remaining_args = args[1:]
                    
                    # Parse remaining options
                    i = 0
                    while i < len(remaining_args):
                        if remaining_args[i] == "-type" and i + 1 < len(remaining_args):
                            file_type = remaining_args[i + 1]
                            i += 2
                        elif remaining_args[i] == "-name" and i + 1 < len(remaining_args):
                            name_pattern = remaining_args[i + 1]
                            i += 2
                        else:
                            # Skip unknown options
                            i += 1
                
                result = await self.tools.find(name_pattern, file_type, path)
            else:
                result = ToolResult(success=False, output="", error=f"Unknown tool: {tool_name}")
            
            # Store the result
            current_action["result"] = {
                "success": result.success,
                "output": result.output,  # Store full output for LLM analysis 
                "error": result.error
            }
            
            if result.success:
                print(f"✅ Success: {len(result.output)} chars output")
                
                # Store file contents if this was a cat command
                if tool_name == "cat" and result.success and args:
                    state["file_contents"][args[0]] = result.output
                
                # Track discovered files
                if tool_name in ["ls", "find"] and result.output:
                    discovered = self.tools.extract_files_from_output(result.output, tool_name)
                    state["discovered_files"].extend(discovered)
                    
            else:
                print(f"❌ Failed: {result.error}")
                
        except Exception as e:
            print(f"⚠️ Execution error: {e}")
            current_action["result"] = {
                "success": False,
                "output": "",
                "error": str(e)
            }
        
        return state
    
    async def _analyze_findings_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze the findings from the latest exploration action"""
        print("🔍 Analyzing latest exploration findings...")
        
        if not state["exploration_history"]:
            state["exploration_complete"] = True
            return state
        
        latest_action = state["exploration_history"][-1]
        result = latest_action.get("result", {})
        
        if not result.get("success"):
            print("⚠️ Latest action failed, continuing exploration")
            return state
        
        # Use LLM to analyze the findings
        system_prompt = """You are an expert code analyst. Analyze the exploration findings and extract key insights.

CRITICAL: DO NOT trust docstrings, comments, or variable names blindly. Always analyze the actual code implementation to understand what it truly does. Comments and docstrings can be outdated, misleading, or incorrect.

Based on the latest exploration result, identify:
1. Key insights about the codebase structure or existing functionality
2. Whether this finding helps understand what's already implemented
3. What important information was discovered

Response format:
{
  "key_insights": ["insight1", "insight2", ...],
  "relevant_to_instruction": true/false,
  "confidence_level": 0.0-1.0,
  "summary": "brief summary of what was learned"
}"""
        
        user_prompt = f"""
USER INSTRUCTION: {state['user_instruction']}

LATEST EXPLORATION ACTION:
Tool: {latest_action.get('tool')}
Args: {latest_action.get('args')}
Purpose: {latest_action.get('purpose')}

RESULT:
Success: {result.get('success')}
Output: {result.get('output', '')}

What key insights can be extracted from this exploration result?
"""
        
        try:
            response = call_llm(
                developer_prompt=system_prompt,
                user_prompt=user_prompt,
                reasoning_effort="medium",
                model="claude_advanced"
            )
            
            if not response or not response.strip():
                print("⚠️ Analysis: Empty response from LLM")
                return state
            
            try:
                analysis = json.loads(response)
            except json.JSONDecodeError as je:
                print(f"⚠️ Analysis failed: {je}")
                print(f"   Raw response: {response[:1000]}...")
                return state
            
            # Store key insights
            insights = analysis.get("key_insights", [])
            state["key_findings"].extend(insights)
            
            # Update the action with analysis
            latest_action["analysis"] = analysis
            
            print(f"📊 Extracted {len(insights)} key insights")
            for insight in insights[:2]:  # Show first 2 insights
                print(f"   💡 {insight}")
                
        except Exception as e:
            print(f"⚠️ Analysis failed: {e}")
        
        return state
    
    async def _generate_steps_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Generate implementation steps based on all exploration findings"""
        print("📋 Generating implementation steps from exploration findings...")
        
        # Summarize all findings
        exploration_summary = self._create_comprehensive_summary(state)
        
        system_prompt = """You are an expert step generator for an AUTONOMOUS CODE EXECUTION SYSTEM.

STEP GRANULARITY PHILOSOPHY:
🔥 **BREAK DOWN COMPLEX TASKS INTO ATOMIC OPERATIONS**
- Each step should accomplish exactly ONE focused change
- Prefer 5 small clear steps over 1 large complex step
- Each step should be independently verifiable
- Steps should build incrementally toward the goal

CRITICAL RULES:
1. Generate ONLY implementation actions: "execute", "create_file", "delete_file" 
2. NEVER generate exploration actions like "cat", "ls", "grep", "find" - exploration is already complete
3. Each step must make ONE ATOMIC change to EXACTLY ONE FILE
4. Break complex operations into multiple simple steps
5. The "details" field must contain implementation reasoning and methodology, NOT commands
6. DO NOT trust docstrings, comments, or variable names blindly - analyze actual code implementation

🎯 **STEP GRANULARITY EXAMPLES:**

❌ OVERLOADED STEP (TOO COMPLEX):
{
  "description": "Refactor calculator to standardize all method signatures and move utilities",
  "action": "execute",
  "target": "calculator.py",
  "details": "Update exponential method signature, move utility functions, fix imports, and standardize formatting..."
}

✅ ATOMIC STEPS (PROPER GRANULARITY):
Step 1: {
  "description": "Standardize exponential method signature to match other Calculator methods",
  "action": "execute", 
  "target": "calculator.py",
  "details": "Change the exponential method signature from multi-line format to single-line format matching add/subtract/multiply/divide methods. Update only the method signature line, no other changes."
}

Step 2: {
  "description": "Move exponential utility function to utilities module",
  "action": "execute",
  "target": "utils.py", 
  "details": "Extract the standalone exponential function from calculator.py and add it to the utilities module with proper imports."
}

Step 3: {
  "description": "Update imports in calculator.py to use moved utility function",
  "action": "execute",
  "target": "calculator.py",
  "details": "Add import statement for the moved exponential utility function and update any references to use the imported function."
}

🔧 **ACTION TYPE SELECTION:**
- "execute": For modifying EXISTING files (most common for refactoring)
- "create_file": ONLY for creating brand NEW files that don't exist yet  
- "delete_file": For removing existing files

📋 **STEP BREAKDOWN STRATEGY:**
1. **Signature Changes** → Separate step for each method signature
2. **Code Movement** → Separate step for each function/class moved
3. **Import Updates** → Separate step for import changes
4. **Formatting Changes** → Separate step for style consistency
5. **Testing Updates** → Separate step for test modifications
6. **Documentation** → Separate step for doc updates

⚡ **SEQUENCING RULES:**
- Dependencies first (create files before referencing them)
- Core changes before peripheral updates
- Implementation before testing
- Each step should leave code in working state when possible

The "details" field should explain:
- WHY this specific atomic change is necessary
- HOW to implement this one focused change
- WHAT this single step accomplishes
- Any dependencies on previous steps

Response format: JSON array of ATOMIC step objects."""
        
        # Get findings from exploration history (iterative exploration uses different structure)
        exploration_findings = []
        for action in state.get('exploration_history', []):
            result = action.get('result', {})
            if result.get('success') and result.get('output'):
                exploration_findings.append({
                    'action': f"{action.get('tool', '')} {' '.join(action.get('args', []))}",
                    'output': result.get('output', '')
                })
        
        findings_summary = "\n".join([
            f"✅ {f['action']}: {f['output']}"  # Include full output for step generation
            for f in exploration_findings
        ])
        
        # Include file contents for intelligent step generation
        file_contents_summary = ""
        if state.get('file_contents'):
            file_contents_summary = "\n\nACTUAL FILE CONTENTS:\n" + "="*50 + "\n"
            for file_path, content in state.get('file_contents', {}).items():
                file_contents_summary += f"\n📄 {file_path}:\n{'-'*30}\n{content}\n"
        
        user_prompt = f"""
USER INSTRUCTION: {state['user_instruction']}

EXPLORATION FINDINGS:
{findings_summary}
{file_contents_summary}

CONTEXT:
- Completed steps: {len(state.get('completed_steps', []))}
- Codebase path: {state.get('codebase_path', '')}

🎯 **STEP GENERATION MISSION:**
Based on the exploration findings and actual file contents, generate a DETAILED SEQUENCE of ATOMIC implementation steps.

⚡ **GRANULARITY REQUIREMENTS:**
- Break the user instruction into 3-8 small, focused steps
- Each step should take 30 seconds or less to execute
- Each step should modify only ONE aspect of ONE file
- Prefer more granular steps over fewer complex ones
- Ensure each step can be independently verified

📋 **STEP SEQUENCE STRATEGY:**
1. Start with preparatory steps (file creation, imports)
2. Make core structural changes (one at a time)
3. Handle dependent changes (references, imports)
4. Finish with cleanup/formatting steps

🔍 **ANALYSIS CHECKLIST:**
- What files need to be modified?
- What's the logical order of changes?
- Can any complex change be broken into smaller parts?
- Are there dependencies between changes?
- What intermediate states need to be maintained?

Response format: JSON array of DETAILED, ATOMIC steps:
[
  {{
    "step_number": 1,
    "description": "One specific, focused change this step makes",
    "action": "execute|create_file|delete_file",
    "target": "specific_file_path",
    "details": "PRECISE implementation instructions for this ONE change, including exactly what to modify and how",
    "success_criteria": "How to verify this specific step succeeded",
    "rationale": "Why this step is necessary and why it comes at this point in the sequence"
  }}
]

🚨 **CRITICAL:** Generate 3-8 atomic steps, NOT 1-2 complex ones!
"""
        
        try:
            response = call_llm(
                developer_prompt=system_prompt,
                user_prompt=user_prompt,
                reasoning_effort="high",
                model="claude_advanced"
            )
            
            if not response or not response.strip():
                print("⚠️ Step generation: Empty response from LLM")
                state["implementation_steps"] = []
                return state
            
            try:
                # Extract JSON array from response (may contain explanatory text)
                steps = self._extract_json_from_response(response)
                if steps is None:
                    print(f"⚠️ Step generation: No valid JSON array found in response")
                    print(f"   Raw response preview: {response[:1000]}...")
                    state["implementation_steps"] = []
                    return state
            except json.JSONDecodeError as je:
                print(f"⚠️ Step generation: JSON parsing failed: {je}")
                print(f"   Raw response preview: {response[:1000]}...")
                state["implementation_steps"] = []
                return state
            if isinstance(steps, list) and steps:
                # Add step numbers and store steps
                for i, step in enumerate(steps):
                    step["step_number"] = len(state.get('completed_steps', [])) + i + 1
                
                print(f"📋 Generated {len(steps)} implementation steps")
                
                # Store steps in state
                state["implementation_steps"] = steps
                return state
            else:
                print("⚠️ Step generation: No valid steps returned")
                state["implementation_steps"] = []
                return state
                
        except Exception as e:
            print(f"⚠️ Step generation from findings failed: {e}")
            state["implementation_steps"] = []
            return state
    
    def _extract_json_from_response(self, response: str) -> Optional[List[Dict[str, Any]]]:
        """Extract JSON array from LLM response that may contain explanatory text"""
        
        # Try parsing the full response first
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            pass
        
        # Look for JSON array patterns in the response
        import re
        
        # Find content between [ and ] (JSON array)
        json_pattern = r'\[[\s\S]*\]'
        matches = re.findall(json_pattern, response)
        
        for match in matches:
            try:
                parsed = json.loads(match)
                if isinstance(parsed, list):
                    return parsed
            except json.JSONDecodeError:
                continue
        
        # Try finding JSON objects and collecting them into an array
        object_pattern = r'\{[\s\S]*?\}'
        object_matches = re.findall(object_pattern, response)
        
        if object_matches:
            objects = []
            for obj_match in object_matches:
                try:
                    parsed_obj = json.loads(obj_match)
                    if isinstance(parsed_obj, dict):
                        objects.append(parsed_obj)
                except json.JSONDecodeError:
                    continue
            
            if objects:
                return objects
        
                return None
    
    def _decide_after_planning(self, state: Dict[str, Any]) -> str:
        """Decide what to do after planning"""
        if state.get("exploration_complete", False):
            return "complete"
        else:
            return "explore"
    
    def _decide_after_analysis(self, state: Dict[str, Any]) -> str:
        """Decide what to do after analyzing findings"""
        if (state.get("current_step", 0) >= state.get("max_exploration_steps", 8) or
            state.get("exploration_complete", False)):
            return "complete"
        else:
            return "continue"
    
    def _summarize_exploration_history(self, state: Dict[str, Any]) -> str:
        """Create a summary of exploration history"""
        history = state.get("exploration_history", [])
        
        summary = []
        for action in history[-5:]:  # Last 5 actions
            result = action.get("result", {})
            if result.get("success"):
                summary.append(f"✅ {action.get('tool')} {' '.join(action.get('args', []))}: {result.get('output', '')[:100]}...")
            else:
                summary.append(f"❌ {action.get('tool')} {' '.join(action.get('args', []))}: {result.get('error', 'Failed')}")
        
        return "\n".join(summary) if summary else "No exploration completed yet"
    
    def _format_key_findings(self, state: Dict[str, Any]) -> str:
        """Format key findings for display"""
        findings = state.get("key_findings", [])
        if not findings:
            return "No key findings yet"
        
        return "\n".join([f"• {finding}" for finding in findings[-10:]])  # Last 10 findings
    
    # _extract_files_from_output is now available via self.tools.extract_files_from_output
    
    def _create_comprehensive_summary(self, state: Dict[str, Any]) -> str:
        """Create comprehensive summary of all exploration"""
        
        summary_parts = []
        
        # Exploration actions summary
        history = state.get("exploration_history", [])
        summary_parts.append("EXPLORATION ACTIONS COMPLETED:")
        summary_parts.append("=" * 40)
        
        for action in history:
            result = action.get("result", {})
            if result.get("success"):
                summary_parts.append(f"✅ {action.get('tool')} {' '.join(action.get('args', []))}")
                summary_parts.append(f"   Purpose: {action.get('purpose', 'Unknown')}")
                output_preview = result.get('output', '')[:200]
                if output_preview:
                    summary_parts.append(f"   Output: {output_preview}...")
                summary_parts.append("")
        
        # File contents discovered
        file_contents = state.get("file_contents", {})
        if file_contents:
            summary_parts.append("\nFILE CONTENTS DISCOVERED:")
            summary_parts.append("=" * 30)
            for file_path, content in file_contents.items():
                summary_parts.append(f"\n📄 {file_path}:")
                summary_parts.append("-" * 20)
                summary_parts.append(content)  # Include full content for LLM analysis
                summary_parts.append("")
        
        # Key findings
        key_findings = state.get("key_findings", [])
        if key_findings:
            summary_parts.append("\nKEY INSIGHTS:")
            summary_parts.append("=" * 15)
            for finding in key_findings:
                summary_parts.append(f"• {finding}")
        
        return "\n".join(summary_parts)
    


class PlanningAgent:
    """LLM-driven planning agent with iterative LangGraph-based exploration"""
    
    def __init__(self):
        pass
        
    def _get_available_tools(self) -> Dict[str, str]:
        """Get descriptions of available codebase exploration tools"""
        return {
            "ls": "List directory contents. Usage: ls [path] [options]",
            "grep": "Search for patterns in files. Usage: grep [pattern] [path] [options]", 
            "cat": "Read file contents. Usage: cat [file_path] [lines]",
            "find": "Find files by name or type. Usage: find [name_pattern] [file_type] [path]",
            "head": "Get first N lines of file. Usage: head [file_path] [lines]",
            "wc": "Count lines/words/chars. Usage: wc [file_path] [options]"
        }
        
    async def generate_next_steps(self, context: PlanningContext) -> List[Dict[str, Any]]:
        """Generate next steps using iterative LangGraph-based exploration"""
        
        print("🤖 Planning Agent: Using iterative exploration approach...")
        
        # Use iterative exploration agent
        iterative_agent = IterativeExplorationAgent()
        
        if iterative_agent.graph:
            print("🔄 Using LangGraph-based iterative exploration")
            return await iterative_agent.explore_and_plan(context)
        else:
            print("❌ LangGraph not available - cannot proceed without iterative exploration")
            return []

    async def generate_recovery_steps(self, context: PlanningContext, failure_analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate recovery steps using iterative exploration for failure analysis"""
        
        print("🛠️ Planning Agent: Generating recovery steps with iterative exploration...")
        
        # For recovery, we can use the same iterative approach but with focused context
        # Create a modified context focused on recovery
        recovery_context = PlanningContext(
            user_instruction=f"RECOVERY: {context.user_instruction}\n\nFailure Analysis: {json.dumps(failure_analysis, indent=2)}",
            codebase_path=context.codebase_path,
            completed_steps=context.completed_steps,
            step_results=context.step_results,
            validation_results=context.validation_results,
            execution_context=context.execution_context,
            learned_patterns=context.learned_patterns,
            failure_history=context.failure_history,
            replan_count=context.replan_count + 1,
            total_steps_planned=context.total_steps_planned
        )
        
        # Use iterative exploration for recovery too
        iterative_agent = IterativeExplorationAgent()
        
        if iterative_agent.graph:
            print("🔄 Using LangGraph-based iterative exploration for recovery")
            return await iterative_agent.explore_and_plan(recovery_context)
        else:
            print("❌ LangGraph not available - cannot proceed without iterative recovery")
            return []


def create_planning_agent() -> PlanningAgent:
    """Create and return a planning agent instance"""
    return PlanningAgent() 