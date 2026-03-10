"""
LangGraph-based Code Planner with Multi-Stage Planning.

This module implements a sophisticated planning system using LangGraph state management
and Claude Advanced reasoning capabilities for code modifications.
"""

import asyncio
import json
from typing import Dict, Any, List, Optional
from datetime import datetime
import uuid

try:
    from langgraph.graph import StateGraph, END
    from langgraph.graph.state import CompiledStateGraph
except ImportError:
    print("⚠️ LangGraph not available. Install with: pip install langgraph")
    # Fallback to basic implementation
    StateGraph = None
    END = "END"
    CompiledStateGraph = None

from .states import (
    PlannerState, PlanStage, CodebaseAnalysis, 
    FileSelection, CodePlan, create_initial_planner_state
)
from .tools import tool_registry, analyze_codebase_with_intelligence
from models import call_llm

class CodePlannerGraph:
    """LangGraph-based code planner with intelligent multi-stage planning"""
    
    def __init__(self):
        self.graph: Optional[CompiledStateGraph] = None
        self._build_graph()
    
    def _build_graph(self):
        """Build the LangGraph planning workflow"""
        if StateGraph is None:
            print("⚠️ LangGraph not available, using fallback implementation")
            return
        
        # Create the state graph
        workflow = StateGraph(PlannerState)
        
        # Add nodes for each planning stage
        workflow.add_node("analyze_codebase", self._analyze_codebase_node)
        workflow.add_node("understand_request", self._understand_request_node)
        workflow.add_node("identify_files", self._identify_files_node)
        workflow.add_node("create_plan", self._create_plan_node)
        workflow.add_node("validate_plan", self._validate_plan_node)
        
        # Set entry point
        workflow.set_entry_point("analyze_codebase")
        
        # Add edges between nodes
        workflow.add_edge("analyze_codebase", "understand_request")
        workflow.add_edge("understand_request", "identify_files")
        workflow.add_edge("identify_files", "create_plan")
        workflow.add_edge("create_plan", "validate_plan")
        
        # Add conditional edge from validate_plan
        workflow.add_conditional_edges(
            "validate_plan",
            self._should_complete,
            {
                "complete": END,
                "replan": "create_plan"
            }
        )
        
        # Compile the graph
        self.graph = workflow.compile()
    
    async def _analyze_codebase_node(self, state: PlannerState) -> PlannerState:
        """Analyze the codebase using DAG intelligence and parallel processing"""
        print("📊 Stage 1: Analyzing Codebase...")
        
        state["current_stage"] = PlanStage.ANALYZE_CODEBASE
        state["messages"].append(f"[{datetime.now().isoformat()}] Starting codebase analysis")
        
        # Check if we already have codebase analysis from previous planning cycle
        if (state["codebase_analysis"].analysis_complete and 
            state["codebase_analysis"].file_count > 0):
            print("✅ Codebase analysis already complete - skipping re-analysis during replan")
            state["messages"].append("✅ Reusing existing codebase analysis (no re-ingestion needed)")
            return state
        
        if not state["codebase_path"]:
            # No codebase path provided - analyze code fragments only
            print("🔍 No codebase path - analyzing code fragments only...")
            try:
                from .tools import analyze_code_fragments_only
                fragment_result = await analyze_code_fragments_only(
                    state["user_instruction"], 
                    codebase_path=state.get("codebase_path")
                )
                
                state["codebase_analysis"] = CodebaseAnalysis(
                    analysis_complete=True,
                    error="No codebase path provided - analyzed code fragments only"
                )
                
                # Store fragment analysis in request understanding
                state["request_understanding"]["code_fragments"] = fragment_result
                state["messages"].append(f"✅ Code fragment analysis complete: {fragment_result.get('fragment_count', 0)} fragments")
                
            except Exception as e:
                state["codebase_analysis"] = CodebaseAnalysis(
                    analysis_complete=False,
                    error=f"Code fragment analysis failed: {str(e)}"
                )
                state["errors"].append(f"Code fragment analysis failed: {str(e)}")
            
            return state
        
        try:
            print("🚀 Running comprehensive codebase analysis (will initialize HopTree once)")
            # Use comprehensive parallel codebase analysis (includes code fragments)
            analysis_result = await analyze_codebase_with_intelligence(
                state["codebase_path"], 
                state["user_instruction"]
            )
            
            if analysis_result["success"]:
                state["codebase_analysis"] = CodebaseAnalysis(
                    dag=analysis_result["dag"],
                    structure=analysis_result["structure"],
                    file_count=analysis_result["file_count"],
                    analysis_complete=True,
                    error=None
                )
                
                # Store comprehensive intelligence
                state["request_understanding"]["structure_brief"] = analysis_result.get("structure_brief", "")
                state["request_understanding"]["file_selection_preview"] = analysis_result.get("file_selection", {})
                state["request_understanding"]["code_fragments"] = analysis_result.get("code_fragments", {})
                
                fragment_count = analysis_result.get("code_fragments", {}).get("fragment_count", 0)
                state["messages"].append(f"✅ Comprehensive analysis complete: {analysis_result['file_count']} files, {fragment_count} code fragments analyzed")
                print("🎯 HopTree initialized and ready for all future operations (including replanning)")
            else:
                state["codebase_analysis"] = CodebaseAnalysis(
                    analysis_complete=False,
                    error=analysis_result["error"]
                )
                state["errors"].append(f"Codebase analysis failed: {analysis_result['error']}")
                
                # Try to get code fragments anyway
                try:
                    from .tools import analyze_code_fragments_only
                    fragment_result = await analyze_code_fragments_only(
                        state["user_instruction"],
                        codebase_path=state.get("codebase_path")
                    )
                    state["request_understanding"]["code_fragments"] = fragment_result
                    state["messages"].append(f"✅ Fallback code fragment analysis: {fragment_result.get('fragment_count', 0)} fragments")
                except Exception as e:
                    state["errors"].append(f"Fallback fragment analysis also failed: {str(e)}")
                
        except Exception as e:
            state["codebase_analysis"] = CodebaseAnalysis(
                analysis_complete=False,
                error=str(e)
            )
            state["errors"].append(f"Codebase analysis exception: {str(e)}")
        
        return state
    
    async def _understand_request_node(self, state: PlannerState) -> PlannerState:
        """Understand the user request using Claude Advanced reasoning"""
        print("🧠 Stage 2: Understanding Request...")
        
        state["current_stage"] = PlanStage.UNDERSTAND_REQUEST
        state["messages"].append(f"[{datetime.now().isoformat()}] Analyzing request with Claude Advanced")
        
        # Prepare comprehensive context for Claude Advanced reasoning
        codebase_context = ""
        if state["codebase_analysis"].analysis_complete:
            structure_brief = state["request_understanding"].get("structure_brief", "")
            file_preview = state["request_understanding"].get("file_selection_preview", {})
            
            codebase_context = f"""
CODEBASE CONTEXT:
- Total files: {state["codebase_analysis"].file_count}
- Structure overview: {structure_brief}...
- Preliminary file selection: {file_preview.get('files', [])}
"""
        
        # Add code fragments context
        code_fragments_context = ""
        fragments_data = state["request_understanding"].get("code_fragments", {})
        if fragments_data.get("success"):
            fragments_summary = fragments_data.get("summary", "")
            fragment_count = fragments_data.get("fragment_count", 0)
            
            code_fragments_context = f"""
CODE FRAGMENTS ANALYSIS:
- Found {fragment_count} relevant code fragments
- Fragment analysis summary:
{fragments_summary}

This provides concrete examples of existing code patterns and structures relevant to your request.
"""
        elif fragments_data.get("error"):
            code_fragments_context = f"""
CODE FRAGMENTS ANALYSIS:
- Analysis failed: {fragments_data.get('error')}
"""
        
        system_prompt = """You are an expert code analysis system with advanced reasoning capabilities.

Your task is to deeply understand a code modification request and provide comprehensive analysis that will guide the planning process.

You now have access to both high-level codebase structure AND specific code fragments that are relevant to the request. Use this rich context to provide precise, informed analysis.

Use your advanced reasoning to:
1. Break down the request into core components
2. Identify the type of modification (feature, fix, refactor, etc.)
3. Assess complexity and potential challenges
4. Identify key technical concepts involved
5. Determine the scope of changes needed
6. Leverage the code fragment insights to understand existing patterns

Provide structured analysis that will enable precise planning."""

        user_prompt = f"""
USER INSTRUCTION: {state["user_instruction"]}

{codebase_context}

{code_fragments_context}

Please provide a comprehensive analysis of this request:

1. **REQUEST BREAKDOWN**:
   - What exactly is being requested?
   - What are the core components/features involved?
   - What is the expected outcome?

2. **TECHNICAL ANALYSIS**:
   - What type of modification is this? (feature/fix/refactor/optimization/etc.)
   - What programming concepts are involved?
   - What are the key technical challenges?
   - How do the existing code fragments inform the implementation approach?

3. **SCOPE ASSESSMENT**:
   - How complex is this request? (low/medium/high)
   - What areas of the codebase will likely be affected?
   - Are there any dependencies or prerequisites?
   - What existing patterns can be leveraged or need to be modified?

4. **PLANNING INSIGHTS**:
   - What should be the main focus of the implementation plan?
   - What potential risks or edge cases should be considered?
   - What validation criteria should be used?
   - How can the existing code fragments guide the implementation strategy?

5. **CODE FRAGMENT INSIGHTS** (if available):
   - What patterns do you see in the existing code that are relevant?
   - Are there specific functions/classes that need to be modified or used as templates?
   - What coding style and conventions should be followed?

Provide a structured JSON response with your analysis.
"""
        
        try:
            reasoning_result = call_llm(
                developer_prompt=system_prompt,
                user_prompt=user_prompt,
                reasoning_effort="high"  # Use Claude Advanced reasoning
            )
            
            # Parse the reasoning result
            try:
                understanding = json.loads(reasoning_result)
            except json.JSONDecodeError:
                # Fallback to text analysis
                understanding = {
                    "request_breakdown": reasoning_result[:300],
                    "technical_analysis": "Analysis provided in text format",
                    "scope_assessment": "medium",
                    "planning_insights": reasoning_result[-300:],
                    "code_fragment_insights": "Analysis included code fragment context"
                }
            
            state["request_understanding"].update(understanding)
            state["messages"].append("✅ Request analysis complete with Claude Advanced reasoning and code fragments")
            
        except Exception as e:
            state["request_understanding"]["error"] = str(e)
            state["errors"].append(f"Request understanding failed: {str(e)}")
        
        return state
    
    async def _identify_files_node(self, state: PlannerState) -> PlannerState:
        """Identify files to modify using intelligent analysis"""
        print("📁 Stage 3: Identifying Files...")
        
        state["current_stage"] = PlanStage.IDENTIFY_FILES
        state["messages"].append(f"[{datetime.now().isoformat()}] Identifying relevant files")
        
        if not state["codebase_analysis"].analysis_complete:
            # No codebase analysis available
            state["file_selection"] = FileSelection(
                selection_reasoning="No codebase analysis available - files will be identified during execution",
                confidence=0.3
            )
            return state
        
        # Use the file selection from codebase analysis
        file_selection_preview = state["request_understanding"].get("file_selection_preview", {})
        
        if file_selection_preview.get("success"):
            state["file_selection"] = FileSelection(
                files_to_modify=file_selection_preview["files"],
                dependencies=file_selection_preview["dependencies"],
                selection_reasoning=file_selection_preview["reasoning"],
                confidence=0.9 if file_selection_preview["files"] else 0.5
            )
            state["messages"].append(f"✅ Files identified: {len(file_selection_preview['files'])} files")
        else:
            state["file_selection"] = FileSelection(
                selection_reasoning=f"File selection failed: {file_selection_preview.get('reasoning', 'Unknown error')}",
                confidence=0.2
            )
            state["errors"].append("File identification failed")
        
        return state
    
    async def _create_plan_node(self, state: PlannerState) -> PlannerState:
        """Create a detailed implementation plan using Claude Advanced"""
        print("📋 Stage 4: Creating Implementation Plan...")
        
        state["current_stage"] = PlanStage.CREATE_PLAN
        state["messages"].append(f"[{datetime.now().isoformat()}] Creating detailed implementation plan")
        
        # Gather all context for plan creation
        request_analysis = state["request_understanding"]
        file_selection = state["file_selection"]
        codebase_analysis = state["codebase_analysis"]
        
        system_prompt = """You are an expert software architect creating detailed implementation plans for an AUTONOMOUS CODE EXECUTION SYSTEM.

CRITICAL: The steps you create will be executed by an AUTONOMOUS AGENT that has full access to code search and analysis tools. You should specify DETAILED actions, but NOT include low-level search or information gathering operations.

🤖 AUTONOMOUS EXECUTION CONTEXT:
- The step executor is a smart agent with tools for searching, analyzing, and modifying code
- Detailed plans with precise instructions enable the agent to execute changes efficiently and accurately
- The agent will handle all searching, analysis, and code discovery based on your detailed specifications
- Your job is to specify DETAILED implementation requirements and exact changes needed

🎯 ACTION TYPES TO USE:
- "execute": Make specific changes to existing code with detailed instructions
- "create_file": Create a new file with specific content and requirements
- "delete_file": Delete an existing file

🚫 DO NOT USE THESE ACTIONS (agent handles these autonomously):
- "search_handles": Agent searches autonomously
- "get_handle": Agent retrieves code autonomously  

Your task is to create a comprehensive, actionable plan for code modifications that provides detailed implementation guidance. Detailed plans with precise instructions enable even smart agents to execute changes with maximum efficiency and accuracy.

Create a plan that:
1. Is broken down into clear, sequential steps with detailed specifications
2. Identifies specific changes to make with precise implementation details
3. Provides clear success criteria for each step
4. Considers risks and dependencies
5. Can be executed with surgical precision
6. **CONSTRAINT: Each step must focus on changes to EXACTLY ONE FILE and ONE SPECIFIC CHANGE** - break down all changes within a file into separate atomic steps
7. **STRICT ADHERENCE: Each step should contain PRECISE instructions that tools will follow EXACTLY** - avoid vague descriptions

Focus on creating a plan that leverages both high-level understanding and precise execution. Each step should be atomic and change-focused to ensure clean, manageable execution and easier debugging.

IMPORTANT GUIDANCE FOR DETAILED STEP BREAKDOWN:
- Specify EXACTLY what changes to make with detailed implementation requirements
- Example: "Add comprehensive error handling to the authentication function with try-catch blocks, specific error types, and logging" not "Search for authentication function"
- Example: "Create user validation utility class with specific methods: validateEmail(), validatePassword(), validateUsername() with detailed validation rules" not "Search for existing validation patterns"  
- Example: "Add structured logging to all database operations with transaction IDs, timing metrics, and error details" not "Find database operation functions"
- The step executor will handle all searching, analysis, and code discovery
- Focus on the detailed implementation requirements of each step, not the process of finding code

CRITICAL STEP BREAKDOWN RULES:
1. Each step accomplishes exactly ONE specific change to EXACTLY ONE FILE with detailed implementation requirements
2. If multiple changes are needed to one file, create multiple separate atomic steps
3. If changes span multiple files, create separate steps for each file
4. Examples of ATOMIC, FILE-FOCUSED implementation steps:
   - "Add comprehensive error handling to src/auth/login.py with specific try-catch blocks around authentication logic, custom AuthenticationError class, and structured logging"
   - "Create utils/health_monitor.py with class HealthMonitor containing methods: checkDatabaseHealth(), checkAPIHealth(), generateHealthReport() with specific implementation details"  
   - "Add input validation to models/user.py in User class registration method with regex patterns for email, password strength requirements, and username format validation"
   - "Implement Redis caching in services/database.py for query methods with TTL configuration, cache invalidation logic, and fallback mechanisms"
5. Order steps logically: foundational changes → dependent changes → integrations
6. Each step should be independently achievable and verifiable with detailed specifications

CRITICAL DETAILS FIELD REQUIREMENTS:
- The "details" field must describe the EXACT FUNCTIONALITY and SPECIFIC IMPLEMENTATION requirements
- Focus on PRECISE implementation details that can be followed exactly: what functions to add, what parameters they need, what logic to implement
- The step executor will handle all searching, analysis, and code discovery
- Specify detailed requirements like:
  * Exact functions/methods to add with signatures and parameters
  * Specific logic and algorithms to implement  
  * Detailed integration points and dependencies
  * Specific error handling patterns and logging requirements
  * Exact validation rules and business logic
- Avoid search operations like "Search for X function" or "Find Y class"
- Use detailed descriptions like "Implement validateUserInput() method in User class that checks email format using regex pattern /^[^\s@]+@[^\s@]+\.[^\s@]+$/, enforces password minimum 8 characters with special chars, and validates username 3-20 alphanumeric characters"

This approach ensures:
- Atomic changes that are easy to execute, validate, and debug
- Clear specifications that can be implemented precisely
- Better error isolation and recovery with specific requirements
- Cleaner execution logs with detailed progress tracking
- Tools execute EXACTLY what is requested with detailed specifications

Create a plan that breaks down changes into these atomic, file-focused steps with precise implementation instructions.
"""
        
        user_prompt = f"""
USER INSTRUCTION: {state["user_instruction"]}

REQUEST ANALYSIS:
{json.dumps(request_analysis, indent=2)}

FILE SELECTION:
Files to modify: {file_selection.files_to_modify}
Dependencies: {json.dumps(file_selection.dependencies, indent=2)}
Selection reasoning: {file_selection.selection_reasoning}
Confidence: {file_selection.confidence}

CODEBASE CONTEXT:
Total files: {codebase_analysis.file_count}
Analysis complete: {codebase_analysis.analysis_complete}

Please create a detailed implementation plan with the following structure:

{{
  "plan_id": "unique_plan_id",
  "description": "Brief description of the plan",
  "estimated_complexity": "low|medium|high",
  "steps": [
    {{
      "step_number": 1,
      "description": "What this step does (be specific about the single change)",
      "action": "execute|create_file|delete_file",
      "target": "single_file_path or search_query",
      "details": "EXACT, SPECIFIC implementation instructions that tools will follow literally - no vague descriptions",
      "success_criteria": "How to verify this step succeeded"
    }}
  ],
  "risks": ["potential risk 1", "potential risk 2"],
  "prerequisites": ["prerequisite 1", "prerequisite 2"],
  "validation_criteria": ["criteria 1", "criteria 2"]
}}

CRITICAL STEP BREAKDOWN RULES:
1. Each step accomplishes exactly ONE specific change to EXACTLY ONE FILE with detailed implementation requirements
2. If multiple changes are needed to one file, create multiple separate atomic steps
3. If changes span multiple files, create separate steps for each file
4. Examples of ATOMIC, FILE-FOCUSED implementation steps:
   - "Add comprehensive error handling to src/auth/login.py with specific try-catch blocks around authentication logic, custom AuthenticationError class, and structured logging"
   - "Create utils/health_monitor.py with class HealthMonitor containing methods: checkDatabaseHealth(), checkAPIHealth(), generateHealthReport() with specific implementation details"  
   - "Add input validation to models/user.py in User class registration method with regex patterns for email, password strength requirements, and username format validation"
   - "Implement Redis caching in services/database.py for query methods with TTL configuration, cache invalidation logic, and fallback mechanisms"
5. Order steps logically: foundational changes → dependent changes → integrations
6. Each step should be independently achievable and verifiable with detailed specifications

CRITICAL DETAILS FIELD REQUIREMENTS:
- The "details" field must describe the EXACT FUNCTIONALITY and SPECIFIC IMPLEMENTATION requirements
- Focus on PRECISE implementation details that can be followed exactly: what functions to add, what parameters they need, what logic to implement
- The step executor will handle all searching, analysis, and code discovery
- Specify detailed requirements like:
  * Exact functions/methods to add with signatures and parameters
  * Specific logic and algorithms to implement  
  * Detailed integration points and dependencies
  * Specific error handling patterns and logging requirements
  * Exact validation rules and business logic
- Avoid search operations like "Search for X function" or "Find Y class"
- Use detailed descriptions like "Implement validateUserInput() method in User class that checks email format using regex pattern /^[^\s@]+@[^\s@]+\.[^\s@]+$/, enforces password minimum 8 characters with special chars, and validates username 3-20 alphanumeric characters"

This approach ensures:
- Atomic changes that are easy to execute, validate, and debug
- Clear specifications that can be implemented precisely
- Better error isolation and recovery with specific requirements
- Cleaner execution logs with detailed progress tracking
- Tools execute EXACTLY what is requested with detailed specifications

Create a plan that breaks down changes into these atomic, file-focused steps with precise implementation instructions.
"""
        
        try:
            plan_result = call_llm(
                developer_prompt=system_prompt,
                user_prompt=user_prompt,
                reasoning_effort="high"  # Use Claude Advanced reasoning
            )
            
            # Parse the plan
            try:
                plan_data = json.loads(plan_result)
                
                state["plan"] = CodePlan(
                    plan_id=plan_data.get("plan_id", str(uuid.uuid4())),
                    description=plan_data.get("description", "Implementation plan"),
                    steps=plan_data.get("steps", []),
                    estimated_complexity=plan_data.get("estimated_complexity", "medium"),
                    risks=plan_data.get("risks", []),
                    prerequisites=plan_data.get("prerequisites", []),
                    validation_criteria=plan_data.get("validation_criteria", [])
                )
                
                state["messages"].append(f"✅ Implementation plan created: {len(plan_data.get('steps', []))} steps")
                
            except json.JSONDecodeError:
                # Fallback plan creation
                state["plan"] = CodePlan(
                    plan_id=str(uuid.uuid4()),
                    description=f"Plan for: {state['user_instruction'][:100]}",
                    steps=[
                        {
                            "step_number": 1,
                            "description": "Implement the requested functionality",
                            "action": "execute",
                            "target": state["user_instruction"],
                            "details": "Analyze the request and implement the required changes",
                            "success_criteria": "Functionality implemented successfully"
                        }
                    ],
                    estimated_complexity="medium",
                    risks=["Plan parsing failed - using fallback"],
                    prerequisites=[],
                    validation_criteria=["Changes compile successfully"]
                )
                state["errors"].append("Plan parsing failed - using fallback plan")
            
        except Exception as e:
            # Error fallback
            state["plan"] = CodePlan(
                plan_id=str(uuid.uuid4()),
                description="Error fallback plan",
                steps=[],
                estimated_complexity="unknown",
                risks=[f"Plan creation failed: {str(e)}"],
                prerequisites=[],
                validation_criteria=[]
            )
            state["errors"].append(f"Plan creation failed: {str(e)}")
        
        return state
    
    async def _validate_plan_node(self, state: PlannerState) -> PlannerState:
        """Validate the implementation plan"""
        print("✅ Stage 5: Validating Plan...")
        
        state["current_stage"] = PlanStage.VALIDATE_PLAN
        state["messages"].append(f"[{datetime.now().isoformat()}] Validating implementation plan")
        
        plan = state["plan"]
        
        # Basic validation checks
        validation_issues = []
        
        if not plan.steps:
            validation_issues.append("Plan has no steps")
        
        if not plan.description:
            validation_issues.append("Plan has no description")
        
        if not plan.validation_criteria:
            validation_issues.append("Plan has no validation criteria")
        
        # Advanced validation using Claude
        if not validation_issues:
            system_prompt = """You are an expert plan validator. Analyze the implementation plan for completeness, feasibility, and potential issues."""
            
            user_prompt = f"""
IMPLEMENTATION PLAN:
{json.dumps(plan, indent=2, default=str)}

ORIGINAL REQUEST: {state["user_instruction"]}

Please validate this plan and provide feedback:
1. Is the plan complete and actionable?
2. Are there any missing steps or considerations?
3. Are the risks properly identified?
4. Is the plan feasible with the available tools?

Respond with JSON: {{"valid": true/false, "feedback": "detailed feedback", "suggestions": ["suggestion1", "suggestion2"]}}
"""
            
            try:
                validation_result = call_llm(
                    developer_prompt=system_prompt,
                    user_prompt=user_prompt,
                    reasoning_effort="medium"
                )
                
                validation_data = json.loads(validation_result)
                state["plan_validated"] = validation_data.get("valid", True)
                state["validation_feedback"] = validation_data.get("feedback", "Plan appears valid")
                
                if not state["plan_validated"]:
                    validation_issues.extend(validation_data.get("suggestions", []))
                
            except Exception as e:
                state["plan_validated"] = len(validation_issues) == 0
                state["validation_feedback"] = f"Validation check failed: {str(e)}"
        else:
            state["plan_validated"] = False
            state["validation_feedback"] = f"Plan validation failed: {'; '.join(validation_issues)}"
        
        if state["plan_validated"]:
            state["messages"].append("✅ Plan validation successful")
            state["completed"] = True
        else:
            state["errors"].append(f"Plan validation failed: {state['validation_feedback']}")
        
        return state
    
    def _should_complete(self, state: PlannerState) -> str:
        """Determine if planning should complete or continue"""
        if state["plan_validated"]:
            return "complete"
        elif len(state["errors"]) > 3:  # Too many errors, stop trying
            state["completed"] = True
            return "complete"
        else:
            return "replan"
    
    async def plan(
        self, 
        user_instruction: str, 
        codebase_path: Optional[str] = None
    ) -> PlannerState:
        """Execute the planning workflow"""
        print(f"🚀 Starting LangGraph Code Planning for: {user_instruction[:100]}...")
        
        # Create initial state
        initial_state = create_initial_planner_state(user_instruction, codebase_path)
        
        if self.graph is not None:
            # Use LangGraph if available
            result = await self.graph.ainvoke(initial_state)
        else:
            # Fallback to sequential execution
            result = await self._fallback_planning(initial_state)
        
        print("✅ Planning completed!")
        return result
    
    async def _fallback_planning(self, state: PlannerState) -> PlannerState:
        """Fallback planning implementation when LangGraph is not available"""
        print("📋 Using fallback planning (LangGraph not available)")
        
        # Execute stages sequentially
        state = await self._analyze_codebase_node(state)
        state = await self._understand_request_node(state)
        state = await self._identify_files_node(state)
        state = await self._create_plan_node(state)
        state = await self._validate_plan_node(state)
        
        return state

# Convenience function for direct use
async def create_implementation_plan(
    user_instruction: str, 
    codebase_path: Optional[str] = None
) -> Dict[str, Any]:
    """Create an implementation plan using the LangGraph planner"""
    
    planner = CodePlannerGraph()
    result_state = await planner.plan(user_instruction, codebase_path)
    
    return {
        "success": result_state["completed"] and result_state["plan_validated"],
        "plan": result_state["plan"],
        "file_selection": result_state["file_selection"],
        "codebase_analysis": result_state["codebase_analysis"],
        "messages": result_state["messages"],
        "errors": result_state["errors"],
        "validation_feedback": result_state["validation_feedback"]
    } 