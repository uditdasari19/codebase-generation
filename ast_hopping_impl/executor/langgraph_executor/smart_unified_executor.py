"""
Smart Unified LangGraph Executor - Solves Planning/Execution Disconnect

This module implements a truly unified executor that combines planning and execution
with shared state management and incremental planning to eliminate the disconnect.

KEY IMPROVEMENTS:
1. Unified State Management - Single state shared between planning and execution
2. Incremental Planning - Plans and executes step-by-step instead of separate phases
3. Context-Aware Replanning - Preserves execution history during replanning
4. Smart State Transitions - Intelligent flow between plan/execute/validate/replan
5. Continuous Intelligence - Maintains codebase analysis throughout the process
"""

import asyncio
import json
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
import uuid
import os

try:
    from langgraph.graph import StateGraph, END
    from langgraph.graph.state import CompiledStateGraph
except ImportError:
    print("⚠️ LangGraph not available. Install with: pip install langgraph")
    StateGraph = None
    END = "END"
    CompiledStateGraph = None

# Handle both relative and absolute imports
try:
    # Try relative imports first (when run as module)
    from .states import StepResult, ValidationResult, CodebaseAnalysis, FileSelection, CodePlan
    from .autonomous_step_executor import AutonomousStepExecutorAgent
    from .step_observer import StepObserver
    from .tools import tool_registry, analyze_codebase_with_intelligence
    from .planning_agent import create_planning_agent, PlanningContext
except ImportError:
    # Fallback to absolute imports (when run directly)
    try:
        from states import StepResult, ValidationResult, CodebaseAnalysis, FileSelection, CodePlan
        from autonomous_step_executor import AutonomousStepExecutorAgent
        from step_observer import StepObserver
        from tools import tool_registry, analyze_codebase_with_intelligence
        from planning_agent import create_planning_agent, PlanningContext
    except ImportError:
        # If still failing, try adding current directory to path
        import sys
        import os
        sys.path.append(os.path.dirname(os.path.abspath(__file__)))
        from states import StepResult, ValidationResult, CodebaseAnalysis, FileSelection, CodePlan
        from autonomous_step_executor import AutonomousStepExecutorAgent
        from step_observer import StepObserver
        from tools import tool_registry, analyze_codebase_with_intelligence
        from planning_agent import create_planning_agent, PlanningContext

try:
    from models import call_llm
except ImportError:
    # Handle case where models is not available
    def call_llm(*args, **kwargs):
        raise ImportError("models module not available")

# Add fallback for planning agent imports
try:
    # Check if planning agent was imported successfully
    create_planning_agent
    PlanningContext
except NameError:
    # Fallback placeholders if planning agent is not available
    def create_planning_agent():
        raise ImportError("Planning agent not available")
    
    class PlanningContext:
        def __init__(self, **kwargs):
            raise ImportError("Planning agent not available")

class SmartExecutionStage(Enum):
    """Stages in the smart unified execution process"""
    INITIALIZE = "initialize"
    ANALYZE_CODEBASE = "analyze_codebase"
    PLAN_NEXT_STEPS = "plan_next_steps"
    EXECUTE_STEP = "execute_step"
    VALIDATE_STEP = "validate_step"
    INCREMENTAL_REPLAN = "incremental_replan"
    COMPLETE = "complete"

@dataclass
class SmartUnifiedState:
    """Unified state that combines planning and execution intelligence"""
    
    # Core request
    user_instruction: str = ""
    codebase_path: Optional[str] = None
    
    # Current stage and progress
    current_stage: SmartExecutionStage = SmartExecutionStage.INITIALIZE
    current_step_index: int = 0
    total_steps_planned: int = 0
    
    # Codebase intelligence (persistent across replanning)
    codebase_analysis: CodebaseAnalysis = field(default_factory=CodebaseAnalysis)
    file_selection: FileSelection = field(default_factory=FileSelection)
    
    # Dynamic planning (grows incrementally)
    current_plan: CodePlan = field(default_factory=CodePlan)
    planned_steps: List[Dict[str, Any]] = field(default_factory=list)
    pending_steps: List[Dict[str, Any]] = field(default_factory=list)
    
    # Execution history (preserved across replanning)
    completed_steps: List[Dict[str, Any]] = field(default_factory=list)
    step_results: List[StepResult] = field(default_factory=list)
    validation_results: List[ValidationResult] = field(default_factory=list)
    
    # Smart context (learns from experience)
    execution_context: Dict[str, Any] = field(default_factory=dict)
    learned_patterns: Dict[str, Any] = field(default_factory=dict)
    failure_history: List[Dict[str, Any]] = field(default_factory=list)
    
    # Status tracking
    is_complete: bool = False
    is_successful: bool = False
    needs_replanning: bool = False
    replan_count: int = 0
    max_replan_attempts: int = 3
    
    # Messages and errors
    messages: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    
    # Execution metadata
    execution_start: Optional[str] = None
    execution_end: Optional[str] = None

class SmartUnifiedExecutor:
    """Smart unified executor that eliminates planning/execution disconnect"""
    
    def __init__(self):
        self.graph: Optional[CompiledStateGraph] = None
        self.step_executor = AutonomousStepExecutorAgent()
        self.step_observer = StepObserver()
        self.tool_registry = tool_registry
        
        # Initialize the iterative planning agent
        try:
            self.planning_agent = create_planning_agent()
            print("✅ Iterative Planning Agent initialized successfully")
        except ImportError:
            self.planning_agent = None
            print("⚠️ Planning agent not available - planning will fail gracefully")
        
        self._build_graph()
    
    def _build_graph(self):
        """Build the unified LangGraph workflow"""
        if StateGraph is None:
            print("⚠️ LangGraph not available, using fallback implementation")
            return
        
        # Create unified state graph
        workflow = StateGraph(dict)  # Use dict for TypedDict compatibility
        
        # Add nodes for unified workflow
        workflow.add_node("initialize", self._initialize_node)
        workflow.add_node("analyze_codebase", self._analyze_codebase_node)
        workflow.add_node("plan_next_steps", self._plan_next_steps_node)
        workflow.add_node("execute_step", self._execute_step_node)
        workflow.add_node("validate_step", self._validate_step_node)
        workflow.add_node("incremental_replan", self._incremental_replan_node)
        workflow.add_node("complete", self._complete_node)
        
        # Set entry point
        workflow.set_entry_point("initialize")
        
        # Add conditional edges for smart flow control
        workflow.add_edge("initialize", "analyze_codebase")
        workflow.add_edge("analyze_codebase", "plan_next_steps")
        
        # Main execution loop
        workflow.add_conditional_edges(
            "plan_next_steps",
            self._after_planning_decision,
            {
                "execute": "execute_step",
                "complete": "complete"
            }
        )
        
        workflow.add_edge("execute_step", "validate_step")
        
        workflow.add_conditional_edges(
            "validate_step",
            self._after_validation_decision,
            {
                "continue": "plan_next_steps",
                "replan": "incremental_replan",
                "complete": "complete"
            }
        )
        
        workflow.add_edge("incremental_replan", "plan_next_steps")
        workflow.add_edge("complete", END)
        
        # Compile the graph
        self.graph = workflow.compile()
    
    async def execute_request(
        self,
        user_instruction: str,
        codebase_path: Optional[str] = None,
        max_replan_attempts: int = 3
    ) -> Dict[str, Any]:
        """Execute a request using the smart unified approach"""
        
        print(f"🚀 Starting Smart Unified Execution: {user_instruction[:80]}...")
        
        # Handle missing codebase path by creating a UUID directory
        if not codebase_path or not codebase_path.strip():
            uuid_dir = f"codebase_{uuid.uuid4().hex[:8]}"
            os.makedirs(uuid_dir, exist_ok=True)
            codebase_path = uuid_dir
            print(f"📁 Created UUID directory for codebase: {codebase_path}")
        
        # Create initial unified state
        initial_state = {
            "user_instruction": user_instruction,
            "codebase_path": codebase_path,
            "current_stage": SmartExecutionStage.INITIALIZE.value,
            "current_step_index": 0,
            "total_steps_planned": 0,
            "codebase_analysis": CodebaseAnalysis().__dict__,
            "file_selection": FileSelection().__dict__,
            "current_plan": CodePlan().__dict__,
            "planned_steps": [],
            "pending_steps": [],
            "completed_steps": [],
            "step_results": [],
            "validation_results": [],
            "execution_context": {},
            "learned_patterns": {},
            "failure_history": [],
            "is_complete": False,
            "is_successful": False,
            "needs_replanning": False,
            "replan_count": 0,
            "max_replan_attempts": max_replan_attempts,
            "messages": [],
            "errors": [],
            "execution_start": datetime.now().isoformat(),
            "execution_end": None
        }
        
        try:
            if self.graph:
                # Use LangGraph execution
                final_state = await self.graph.ainvoke(initial_state)
            else:
                # Fallback execution
                final_state = await self._fallback_execution(initial_state)
            
            # Convert to result format
            return self._format_execution_result(final_state)
            
        except Exception as e:
            print(f"💥 Smart unified execution failed: {str(e)}")
            return {
                "success": False,
                "completed": True,
                "error": str(e),
                "user_instruction": user_instruction,
                "codebase_path": codebase_path,
                "execution_duration": 0,
                "messages": [f"Execution failed: {str(e)}"],
                "errors": [str(e)]
            }
    
    async def _initialize_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Initialize the smart execution process"""
        print("🔧 Initializing Smart Unified Execution...")
        
        state["current_stage"] = SmartExecutionStage.INITIALIZE.value
        state["messages"].append(f"[{datetime.now().isoformat()}] Starting smart unified execution")
        
        # Initialize execution context
        state["execution_context"] = {
            "start_time": datetime.now().isoformat(),
            "approach": "incremental_planning",
            "intelligence_level": "high",
            "context_preservation": "enabled"
        }
        
        print("✅ Smart execution initialized with unified state management")
        return state
    
    async def _analyze_codebase_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze codebase ONCE and reuse throughout execution"""
        print("📊 Analyzing Codebase (Smart - Once Per Session)...")
        
        state["current_stage"] = SmartExecutionStage.ANALYZE_CODEBASE.value
        
        # Check if we already have analysis (during replanning)
        if (state["codebase_analysis"].get("analysis_complete") and 
            state["codebase_analysis"].get("file_count", 0) > 0):
            print("✅ Reusing existing codebase analysis (no re-ingestion)")
            state["messages"].append("Reusing existing codebase analysis for efficiency")
            return state
        
        if not state["codebase_path"]:
            print("⚠️ No codebase path - using fragment analysis only")
            state["codebase_analysis"] = {
                "analysis_complete": True,
                "file_count": 0,
                "error": "No codebase path provided"
            }
            return state
        
        try:
            # Comprehensive analysis with intelligence
            analysis_result = await analyze_codebase_with_intelligence(
                state["codebase_path"], 
                state["user_instruction"]
            )
            
            if analysis_result["success"]:
                state["codebase_analysis"] = {
                    "dag": analysis_result["dag"],
                    "structure": analysis_result["structure"],
                    "file_count": analysis_result["file_count"],
                    "analysis_complete": True,
                    "error": None
                }
                
                # Extract file selection intelligence
                state["file_selection"] = {
                    "files_to_modify": analysis_result.get("file_selection", {}).get("files", []),
                    "dependencies": analysis_result.get("dependencies", {}),
                    "selection_reasoning": analysis_result.get("reasoning", ""),
                    "confidence": analysis_result.get("confidence", 0.8)
                }
                
                print(f"✅ Smart codebase analysis complete: {analysis_result['file_count']} files")
                state["messages"].append(f"Codebase analysis complete: {analysis_result['file_count']} files analyzed")
                
            else:
                state["codebase_analysis"] = {
                    "analysis_complete": False,
                    "error": analysis_result["error"]
                }
                state["errors"].append(f"Codebase analysis failed: {analysis_result['error']}")
                
        except Exception as e:
            state["codebase_analysis"] = {
                "analysis_complete": False,
                "error": str(e)
            }
            state["errors"].append(f"Codebase analysis exception: {str(e)}")
        
        return state
    
    async def _plan_next_steps_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Plan next steps incrementally based on current context"""
        print("🧠 Planning Next Steps (Incremental & Context-Aware)...")
        
        state["current_stage"] = SmartExecutionStage.PLAN_NEXT_STEPS.value
        
        # Check if we have pending steps to execute
        if state["pending_steps"]:
            print(f"✅ Using {len(state['pending_steps'])} existing pending steps")
            return state
        
        # Check if we're complete
        if self._is_task_complete(state):
            print("✅ Task appears to be complete - no more steps needed")
            state["is_complete"] = True
            return state
        
        try:
            # Generate next steps using smart incremental planning with comprehensive guidance
            next_steps = await self._generate_next_steps(state)
            
            if next_steps:
                state["pending_steps"].extend(next_steps)
                state["total_steps_planned"] += len(next_steps)
                print(f"📋 Generated {len(next_steps)} next steps (total planned: {state['total_steps_planned']})")
                state["messages"].append(f"Planned {len(next_steps)} next steps incrementally")
            else:
                print("✅ No more steps needed - functionality already exists or task complete")
                state["messages"].append("Analysis shows requested functionality already exists or task is complete")
                state["is_complete"] = True
                
        except Exception as e:
            print(f"❌ Planning failed: {str(e)}")
            state["errors"].append(f"Planning failed: {str(e)}")
            state["is_complete"] = True
            
        return state
    
    async def _execute_step_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the next pending step"""
        print("🔧 Executing Next Step...")
        
        state["current_stage"] = SmartExecutionStage.EXECUTE_STEP.value
        
        if not state["pending_steps"]:
            print("⚠️ No pending steps to execute")
            state["is_complete"] = True
            return state
        
        # Get next step to execute
        current_step = state["pending_steps"].pop(0)
        state["current_step_index"] += 1
        
        print(f"🔧 Executing Step {state['current_step_index']}: {current_step.get('description', 'No description')}")
        
        try:
            # Execute using the step executor with full context
            step_result = await self.step_executor.execute_step(
                current_step,
                state["codebase_path"],
                context={
                    "completed_steps": state["completed_steps"],
                    "step_results": state["step_results"],
                    "execution_context": state["execution_context"],
                    "codebase_analysis": state["codebase_analysis"],
                    "file_selection": state["file_selection"]
                }
            )
            
            # Update step result with correct step number
            step_result.step_number = state["current_step_index"]
            
            # Store results
            state["step_results"].append(step_result.__dict__ if hasattr(step_result, '__dict__') else step_result)
            
            if step_result.success:
                print(f"✅ Step {state['current_step_index']} executed successfully")
                state["completed_steps"].append(current_step)
                state["messages"].append(f"Step {state['current_step_index']} completed successfully")
            else:
                print(f"❌ Step {state['current_step_index']} failed: {step_result.error_message}")
                state["messages"].append(f"Step {state['current_step_index']} failed")
                state["errors"].append(f"Step {state['current_step_index']} execution failed")
                
                # Store failure for learning
                state["failure_history"].append({
                    "step": current_step,
                    "error": step_result.error_message,
                    "timestamp": datetime.now().isoformat()
                })
                
        except Exception as e:
            print(f"💥 Step execution threw exception: {str(e)}")
            state["errors"].append(f"Step {state['current_step_index']} exception: {str(e)}")
            
            # Create failed step result
            failed_result = {
                "step_number": state["current_step_index"],
                "success": False,
                "action": "execute|create_file|delete_file",
                "target": current_step.get("target", "unknown"),
                "changes_made": [],
                "error_message": f"Step execution exception: {str(e)}"
            }
            state["step_results"].append(failed_result)
        
        return state
    
    async def _validate_step_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Validate the most recent step execution"""
        print("🔍 Validating Step Execution...")
        
        state["current_stage"] = SmartExecutionStage.VALIDATE_STEP.value
        
        if not state["step_results"]:
            print("⚠️ No step results to validate - triggering replanning")
            state["needs_replanning"] = True
            return state
        
        # Get the most recent step and result
        latest_step_result = state["step_results"][-1]
        if isinstance(latest_step_result, dict):
            step_number = latest_step_result.get("step_number", 0)
        else:
            step_number = latest_step_result.step_number
        
        # Find the corresponding step
        executed_step = None
        if state["completed_steps"]:
            executed_step = state["completed_steps"][-1]
        
        if not executed_step:
            print("⚠️ Cannot find executed step for validation - triggering replanning")
            state["needs_replanning"] = True
            state["errors"].append(f"Step {step_number} validation failed: no executed step found")
            return state
        
        try:
            # Validate using the step observer
            validation_result = await self.step_observer.validate_step_execution(
                executed_step,
                latest_step_result if isinstance(latest_step_result, StepResult) else StepResult(**latest_step_result),
                state["codebase_path"]
            )
            
            # Store validation result
            state["validation_results"].append(validation_result.__dict__ if hasattr(validation_result, '__dict__') else validation_result)
            
            if validation_result.validated:
                print(f"✅ Step {step_number} validation passed")
                state["messages"].append(f"Step {step_number} validation successful")
                
                # Update learned patterns
                self._update_learned_patterns(state, executed_step, latest_step_result, validation_result)
                
            else:
                print(f"❌ Step {step_number} validation failed: {validation_result.validation_message}")
                state["messages"].append(f"Step {step_number} validation failed")
                state["errors"].append(f"Step {step_number} validation failed")
                
                # Determine if replanning is needed
                if validation_result.needs_replan:
                    state["needs_replanning"] = True
                    print("🔄 Replanning required due to validation failure")
                
        except Exception as e:
            print(f"💥 Validation threw exception: {str(e)} - triggering replanning")
            state["errors"].append(f"Step {step_number} validation exception: {str(e)}")
            state["needs_replanning"] = True
        
        return state
    
    async def _incremental_replan_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Perform incremental replanning that preserves context"""
        print("🔄 Performing Incremental Replanning (Context-Preserving)...")
        
        state["current_stage"] = SmartExecutionStage.INCREMENTAL_REPLAN.value
        state["replan_count"] += 1
        
        if state["replan_count"] > state["max_replan_attempts"]:
            print("❌ Maximum replan attempts reached")
            state["errors"].append("Maximum replanning attempts exceeded")
            state["is_complete"] = True
            state["is_successful"] = False
            return state
        
        try:
            print(f"🔄 Incremental replan #{state['replan_count']} - preserving execution context")
            
            # Clear pending steps but preserve completed work
            state["pending_steps"] = []
            state["needs_replanning"] = False
            
            # Analyze what went wrong
            failure_analysis = self._analyze_recent_failures(state)
            
            # Generate new steps that account for completed work
            new_steps = await self._generate_recovery_steps(state, failure_analysis)
            
            if new_steps:
                state["pending_steps"].extend(new_steps)
                print(f"📋 Generated {len(new_steps)} recovery steps")
                state["messages"].append(f"Replanning #{state['replan_count']}: {len(new_steps)} recovery steps")
            else:
                print("⚠️ No recovery steps generated - may be complete")
                state["is_complete"] = True
                
        except Exception as e:
            print(f"💥 Incremental replanning failed: {str(e)}")
            state["errors"].append(f"Replanning failed: {str(e)}")
            state["is_complete"] = True
            state["is_successful"] = False
        
        return state
    
    async def _complete_node(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Complete the execution and determine final success"""
        print("🏁 Completing Smart Unified Execution...")
        
        state["current_stage"] = SmartExecutionStage.COMPLETE.value
        state["is_complete"] = True
        state["execution_end"] = datetime.now().isoformat()
        
        # Determine overall success
        successful_steps = sum(1 for result in state["step_results"] 
                              if (result.get("success") if isinstance(result, dict) else result.success))
        total_steps = len(state["step_results"])
        validated_steps = sum(1 for result in state["validation_results"] 
                             if (result.get("validated") if isinstance(result, dict) else result.validated))
        
        # Success criteria: Most steps successful and reasonable validation rate
        success_rate = successful_steps / total_steps if total_steps > 0 else 0
        validation_rate = validated_steps / len(state["validation_results"]) if state["validation_results"] else 0
        
        state["is_successful"] = (success_rate >= 0.8 and validation_rate >= 0.7)
        
        if state["is_successful"]:
            print(f"✅ Smart execution completed successfully!")
            print(f"   📊 Steps: {successful_steps}/{total_steps} successful")
            print(f"   ✅ Validations: {validated_steps}/{len(state['validation_results'])} passed")
            state["messages"].append("Smart unified execution completed successfully")
        else:
            print(f"⚠️ Smart execution completed with issues")
            print(f"   📊 Steps: {successful_steps}/{total_steps} successful")
            print(f"   ❌ Validations: {validated_steps}/{len(state['validation_results'])} passed")
            state["messages"].append("Smart unified execution completed with issues")
        
        return state
    
    def _after_planning_decision(self, state: Dict[str, Any]) -> str:
        """Decide what to do after planning"""
        if state["is_complete"]:
            return "complete"
        elif state["pending_steps"]:
            return "execute"
        else:
            return "complete"
    
    def _after_validation_decision(self, state: Dict[str, Any]) -> str:
        """Decide what to do after validation"""
        if state["needs_replanning"]:
            return "replan"
        elif state["is_complete"] or not state["pending_steps"]:
            return "complete"
        else:
            return "continue"
    
    def _is_task_complete(self, state: Dict[str, Any]) -> bool:
        """Determine if the overall task is complete"""
        # Use Claude to assess completion
        try:
            completion_assessment = self._assess_task_completion(state)
            return completion_assessment.get("complete", False)
        except:
            # Fallback: check if we have reasonable progress and no pending steps
            return (len(state["completed_steps"]) > 0 and 
                   not state["pending_steps"] and 
                   not state["needs_replanning"])
    
    async def _generate_next_steps(self, state: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate next steps using the enhanced iterative planning agent"""
        
        print("🧠 Using Enhanced Iterative Planning Agent with LangGraph-Based Exploration...")
        
        # Check if planning agent is available
        if not self.planning_agent:
            print("❌ Planning agent not available - cannot proceed without iterative planning")
            return []
        
        try:
            # Create planning context with all execution state
            context = PlanningContext(
                user_instruction=state['user_instruction'],
                codebase_path=state['codebase_path'],
                completed_steps=state['completed_steps'],
                step_results=state['step_results'],
                validation_results=state['validation_results'],
                execution_context=state['execution_context'],
                learned_patterns=state['learned_patterns'],
                failure_history=state['failure_history'],
                replan_count=state.get('replan_count', 0),
                total_steps_planned=state.get('total_steps_planned', 0)
            )
            
            # Generate steps using iterative LangGraph-based exploration
            steps = await self.planning_agent.generate_next_steps(context)
            
            if steps:
                print(f"✅ Iterative Planning Agent generated {len(steps)} steps after tool-based exploration")
                return steps
            else:
                print("✅ Iterative Planning Agent determined no steps needed (task complete or already exists)")
                return []
                
        except Exception as e:
            print(f"❌ Iterative Planning Agent failed: {e}")
            print("❌ No fallback available - planning requires iterative exploration")
            return []
    

    
    def _format_codebase_content_for_planning(self, dag_info: Dict[str, Any]) -> str:
        """Format DAG information into a readable summary for planning"""
        if not dag_info:
            return "No existing codebase content available for analysis."
        
        formatted_content = []
        formatted_content.append("EXISTING FILES AND THEIR CONTENT:")
        formatted_content.append("=" * 50)
        
        for file_path, file_data in dag_info.items():
            formatted_content.append(f"\n📄 FILE: {file_path}")
            formatted_content.append("-" * 40)
            
            # Add dependencies
            dependencies = file_data.get('dependencies', [])
            if dependencies:
                formatted_content.append(f"Dependencies: {', '.join(dependencies)}")
            else:
                formatted_content.append("Dependencies: None")
            
            # Add file analysis if available
            analysis = file_data.get('analysis', {})
            if analysis:
                formatted_content.append("Analysis:")
                
                # Classes
                classes = analysis.get('classes', {})
                if classes:
                    formatted_content.append(f"  Classes: {', '.join(classes.keys())}")
                    for class_name, class_info in classes.items():
                        if isinstance(class_info, dict) and class_info:
                            formatted_content.append(f"    {class_name}: {class_info}")
                
                # Testing
                testing = analysis.get('testing', {})
                if testing:
                    formatted_content.append(f"  Tests: {', '.join(testing.keys())}")
                
                # Overall summary
                summary = analysis.get('overall_summary', '')
                if summary:
                    formatted_content.append(f"  Summary: {summary[:200]}...")
            
            # Add raw content (truncated for readability)
            raw_content = file_data.get('rawc', '')
            if raw_content:
                formatted_content.append("Content Preview:")
                # Show first 500 characters of content
                preview = raw_content[:500]
                if len(raw_content) > 500:
                    preview += "... [TRUNCATED]"
                formatted_content.append(f"```\n{preview}\n```")
            
            formatted_content.append("")  # Empty line between files
        
        return "\n".join(formatted_content)
    
    async def _generate_recovery_steps(self, state: Dict[str, Any], failure_analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate recovery steps using the enhanced iterative planning agent"""
        
        print("🛠️ Using Enhanced Iterative Planning Agent for Recovery Step Generation...")
        
        # Check if planning agent is available
        if not self.planning_agent:
            print("❌ Planning agent not available - cannot proceed without iterative recovery planning")
            return []
        
        try:
            # Create planning context with all execution state and failure analysis
            context = PlanningContext(
                user_instruction=state['user_instruction'],
                codebase_path=state['codebase_path'],
                completed_steps=state['completed_steps'],
                step_results=state['step_results'],
                validation_results=state['validation_results'],
                execution_context=state['execution_context'],
                learned_patterns=state['learned_patterns'],
                failure_history=state['failure_history'],
                replan_count=state.get('replan_count', 0),
                total_steps_planned=state.get('total_steps_planned', 0)
            )
            
            # Generate recovery steps using iterative exploration with failure context
            steps = await self.planning_agent.generate_recovery_steps(context, failure_analysis)
            
            if steps:
                print(f"✅ Iterative Planning Agent generated {len(steps)} recovery steps after failure analysis")
                return steps
            else:
                print("✅ Iterative Planning Agent determined no recovery steps needed")
                return []
                
        except Exception as e:
            print(f"❌ Iterative Planning Agent recovery failed: {e}")
            print("❌ No fallback available - recovery requires iterative exploration")
            return []
    

    
    def _analyze_recent_failures(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze recent failures to understand what went wrong"""
        
        recent_failures = state["failure_history"][-3:]  # Last 3 failures
        failed_validations = [r for r in state["validation_results"] 
                             if not (r.get("validated") if isinstance(r, dict) else r.validated)][-2:]  # Last 2 failed validations
        
        return {
            "recent_step_failures": recent_failures,
            "failed_validations": failed_validations,
            "replan_count": state["replan_count"],
            "common_patterns": self._identify_failure_patterns(state)
        }
    
    def _identify_failure_patterns(self, state: Dict[str, Any]) -> List[str]:
        """Identify common patterns in failures"""
        patterns = []
        
        # Analyze error messages for patterns
        error_messages = state["errors"]
        if "tool not found" in str(error_messages).lower():
            patterns.append("tool_availability_issues")
        if "file not found" in str(error_messages).lower():
            patterns.append("file_path_issues")
        if "syntax error" in str(error_messages).lower():
            patterns.append("code_syntax_issues")
        
        return patterns
    
    def _update_learned_patterns(self, state: Dict[str, Any], step: Dict[str, Any], 
                                step_result: Any, validation_result: Any):
        """Update learned patterns from successful executions"""
        
        success_pattern = {
            "action": step.get("action"),
            "target_type": step.get("target", "").split(".")[-1] if "." in step.get("target", "") else "unknown",
            "success": True,
            "timestamp": datetime.now().isoformat()
        }
        
        if "successful_patterns" not in state["learned_patterns"]:
            state["learned_patterns"]["successful_patterns"] = []
        
        state["learned_patterns"]["successful_patterns"].append(success_pattern)
    
    def _summarize_recent_work(self, state: Dict[str, Any]) -> str:
        """Summarize recent work for context"""
        if not state["completed_steps"]:
            return "No work completed yet"
        
        recent_steps = state["completed_steps"][-3:]  # Last 3 steps
        summary = []
        
        for i, step in enumerate(recent_steps):
            summary.append(f"Step {len(state['completed_steps']) - len(recent_steps) + i + 1}: {step.get('description', 'No description')}")
        
        return "\n".join(summary)
    
    def _summarize_failures(self, state: Dict[str, Any]) -> str:
        """Summarize recent failures"""
        if not state["failure_history"]:
            return "No failures recorded"
        
        recent_failures = state["failure_history"][-2:]  # Last 2 failures
        summary = []
        
        for failure in recent_failures:
            summary.append(f"Failed: {failure.get('step', {}).get('description', 'Unknown step')} - {failure.get('error', 'Unknown error')}")
        
        return "\n".join(summary)
    
    def _summarize_successful_work(self, state: Dict[str, Any]) -> str:
        """Summarize successful work completed"""
        successful_steps = [step for i, step in enumerate(state["completed_steps"]) 
                           if i < len(state["step_results"]) and 
                           (state["step_results"][i].get("success") if isinstance(state["step_results"][i], dict) 
                            else state["step_results"][i].success)]
        
        if not successful_steps:
            return "No successful work completed yet"
        
        summary = []
        for step in successful_steps:
            summary.append(f"✅ {step.get('description', 'Unknown step')}")
        
        return "\n".join(summary)
    
    def _assess_task_completion(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Use Claude to assess if the task is complete"""
        
        system_prompt = """You are an expert code completion assessor. Determine if the user's instruction has been fully completed based on the work done.

Respond with a JSON object indicating completion status and reasoning."""
        
        user_prompt = f"""
USER INSTRUCTION: {state['user_instruction']}

WORK COMPLETED:
{self._summarize_successful_work(state)}

CURRENT STATE:
- Total steps executed: {len(state['step_results'])}
- Successful steps: {sum(1 for r in state['step_results'] if (r.get('success') if isinstance(r, dict) else r.success))}
- Validated steps: {sum(1 for r in state['validation_results'] if (r.get('validated') if isinstance(r, dict) else r.validated))}
- Files modified: {len(set(r.get('target_file', '') for r in state['step_results'] if r.get('target_file')))}

Has the user's instruction been fully completed?

Response format:
{{
  "complete": true/false,
  "confidence": 0.0-1.0,
  "reasoning": "explanation of completion assessment",
  "missing_work": ["list of any missing work if not complete"]
}}
"""
        
        try:
            response = call_llm(
                developer_prompt=system_prompt,
                user_prompt=user_prompt,
                reasoning_effort="medium"
            )
            
            # Add robust error handling for JSON parsing
            if not response or not response.strip():
                print("⚠️ Completion assessment: call_llm returned empty response")
                return {"complete": False, "confidence": 0.0, "reasoning": "Empty response from assessment"}
            
            try:
                result = json.loads(response)
                if not isinstance(result, dict):
                    print(f"⚠️ Completion assessment: Response is not a dict, got {type(result)}")
                    return {"complete": False, "confidence": 0.0, "reasoning": "Invalid response format"}
                return result
            except json.JSONDecodeError as e:
                print(f"⚠️ Completion assessment: JSON parsing failed: {e}")
                print(f"   Raw response: {response[:200]}...")
                
                # Try to extract JSON from the response if it's wrapped in text
                import re
                json_match = re.search(r'\{.*\}', response, re.DOTALL)
                if json_match:
                    try:
                        result = json.loads(json_match.group())
                        if isinstance(result, dict):
                            print("✅ Successfully extracted JSON from wrapped response")
                            return result
                    except json.JSONDecodeError:
                        pass
                
                return {"complete": False, "confidence": 0.0, "reasoning": "JSON parsing failed"}
            
        except Exception as e:
            print(f"⚠️ Completion assessment failed: {e}")
            return {"complete": False, "confidence": 0.0, "reasoning": "Assessment failed"}
    
    async def _fallback_execution(self, state: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback execution when LangGraph is not available"""
        print("⚠️ Using fallback execution (LangGraph not available)")
        
        # Simple sequential execution of the nodes
        state = await self._initialize_node(state)
        state = await self._analyze_codebase_node(state)
        
        # Main execution loop
        from ast_hopping_impl.executor.config import get_executor_config
        config = get_executor_config()
        max_iterations = config.get("max_iterations", 50)  # Use config for iteration limit
        iteration = 0
        
        while not state["is_complete"] and iteration < max_iterations:
            iteration += 1
            print(f"🔄 Fallback execution iteration {iteration}")
            
            state = await self._plan_next_steps_node(state)
            if state["is_complete"]:
                break
                
            state = await self._execute_step_node(state)
            state = await self._validate_step_node(state)
            
            if state["needs_replanning"]:
                state = await self._incremental_replan_node(state)
        
        state = await self._complete_node(state)
        return state
    
    def _format_execution_result(self, final_state: Dict[str, Any]) -> Dict[str, Any]:
        """Format the final state into a standard result format"""
        
        start_time = datetime.fromisoformat(final_state["execution_start"]) if final_state["execution_start"] else datetime.now()
        end_time = datetime.fromisoformat(final_state["execution_end"]) if final_state["execution_end"] else datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        return {
            "success": final_state["is_successful"],
            "completed": final_state["is_complete"],
            "user_instruction": final_state["user_instruction"],
            "codebase_path": final_state["codebase_path"],
            "execution_duration": duration,
            
            # Smart execution specific
            "approach": "smart_unified_incremental",
            "steps_planned": final_state["total_steps_planned"],
            "steps_executed": len(final_state["step_results"]),
            "steps_completed": len(final_state["completed_steps"]),
            "steps_validated": len(final_state["validation_results"]),
            "replan_count": final_state["replan_count"],
            
            # Context preservation
            "codebase_analysis_reused": final_state["codebase_analysis"].get("analysis_complete", False),
            "context_preserved": True,
            
            # Results
            "step_results": final_state["step_results"],
            "validation_results": final_state["validation_results"],
            "messages": final_state["messages"],
            "errors": final_state["errors"],
            
            # Intelligence
            "learned_patterns": final_state["learned_patterns"],
            "execution_context": final_state["execution_context"]
        }

# Convenience function for direct use
async def execute_smart_unified_request(
    user_instruction: str,
    codebase_path: Optional[str] = None,
    max_replan_attempts: int = 3
) -> Dict[str, Any]:
    """
    Execute a request using the smart unified approach.
    
    This is the main entry point for the smart unified executor that solves
    the planning/execution disconnect.
    """
    executor = SmartUnifiedExecutor()
    return await executor.execute_request(user_instruction, codebase_path, max_replan_attempts)
