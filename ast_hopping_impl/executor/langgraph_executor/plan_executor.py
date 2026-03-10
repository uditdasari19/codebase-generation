"""
LangGraph-based Plan Executor with Step-by-Step Execution and Validation.

This module implements the main execution workflow that consumes plans
and executes them step by step with validation and replanning capabilities.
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
    StateGraph = None
    END = "END"
    CompiledStateGraph = None

from .states import (
    ExecutionState, ExecutionStage, StepResult, ValidationResult,
    CodePlan, create_initial_execution_state
)
from .step_executor import StepExecutorAgent
from .step_observer import StepObserver
from .planner import CodePlannerGraph
from models import call_llm

class PlanExecutorGraph:
    """LangGraph-based plan executor with step-by-step execution and validation"""
    
    def __init__(self):
        self.graph: Optional[CompiledStateGraph] = None
        self.step_executor = StepExecutorAgent()
        self.step_observer = StepObserver()
        self.replanner = CodePlannerGraph()
        self._build_graph()
    
    def _build_graph(self):
        """Build the LangGraph execution workflow"""
        if StateGraph is None:
            print("⚠️ LangGraph not available, using fallback implementation")
            return
        
        # Create the state graph
        workflow = StateGraph(ExecutionState)
        
        # Add nodes for each execution stage
        workflow.add_node("prepare_execution", self._prepare_execution_node)
        workflow.add_node("execute_step", self._execute_step_node)
        workflow.add_node("validate_step", self._validate_step_node)
        workflow.add_node("replan", self._replan_node)
        workflow.add_node("complete_execution", self._complete_execution_node)
        
        # Set entry point
        workflow.set_entry_point("prepare_execution")
        
        # Add edges
        workflow.add_edge("prepare_execution", "execute_step")
        
        # Conditional edges from execute_step
        workflow.add_conditional_edges(
            "execute_step",
            self._should_validate_or_complete,
            {
                "validate": "validate_step",
                "complete": "complete_execution"
            }
        )
        
        # Conditional edges from validate_step
        workflow.add_conditional_edges(
            "validate_step",
            self._should_continue_replan_or_complete,
            {
                "continue": "execute_step",
                "replan": "replan",
                "complete": "complete_execution"
            }
        )
        
        # Edge from replan back to execute_step
        workflow.add_edge("replan", "execute_step")
        
        # Complete execution ends the workflow
        workflow.add_edge("complete_execution", END)
        
        # Compile the graph
        self.graph = workflow.compile()
    
    async def _prepare_execution_node(self, state: ExecutionState) -> ExecutionState:
        """Prepare for plan execution"""
        print(f"🚀 Preparing to execute plan: {state['plan'].description}")
        
        state["current_stage"] = ExecutionStage.PREPARE
        state["current_step"] = 0
        state["messages"].append(f"[{datetime.now().isoformat()}] Starting plan execution")
        
        # Validate that we have a plan to execute
        if not state["plan"].steps:
            state["errors"].append("No steps in plan to execute")
            state["execution_complete"] = True
            state["execution_success"] = False
            return state
        
        print(f"📋 Plan has {len(state['plan'].steps)} steps to execute")
        state["messages"].append(f"Plan loaded: {len(state['plan'].steps)} steps")
        
        return state
    
    async def _execute_step_node(self, state: ExecutionState) -> ExecutionState:
        """Execute the current step using the step executor sub-agent"""
        
        current_step_num = state["current_step"]
        
        # Check if we've completed all steps
        if current_step_num >= len(state["plan"].steps):
            state["current_stage"] = ExecutionStage.COMPLETE
            state["execution_complete"] = True
            state["execution_success"] = True
            return state
        
        current_step = state["plan"].steps[current_step_num]
        
        print(f"🔧 Executing Step {current_step_num + 1}/{len(state['plan'].steps)}")
        state["current_stage"] = ExecutionStage.EXECUTE_STEP
        state["messages"].append(f"[{datetime.now().isoformat()}] Executing step {current_step_num + 1}")
        
        try:
            # Execute the step using the sub-agent
            step_result = await self.step_executor.execute_step(
                current_step,
                state["codebase_path"],
                context={
                    "previous_results": state["step_results"],
                    "plan": state["plan"]
                }
            )
            
            # Update step result with correct step number
            step_result.step_number = current_step_num + 1
            
            # Store the result
            state["step_results"].append(step_result)
            
            if step_result.success:
                print(f"✅ Step {current_step_num + 1} executed successfully")
                state["messages"].append(f"Step {current_step_num + 1} completed successfully")
            else:
                print(f"❌ Step {current_step_num + 1} failed: {step_result.error_message}")
                state["messages"].append(f"Step {current_step_num + 1} failed: {step_result.error_message}")
                state["errors"].append(f"Step {current_step_num + 1} execution failed")
            
        except Exception as e:
            # Create a failed step result
            step_result = StepResult(
                step_number=current_step_num + 1,
                success=False,
                action_taken=current_step.get("action", "unknown"),
                target_file=current_step.get("target", "unknown"),
                changes_made=[],
                error_message=f"Step execution exception: {str(e)}"
            )
            
            state["step_results"].append(step_result)
            state["errors"].append(f"Step {current_step_num + 1} exception: {str(e)}")
            print(f"💥 Step {current_step_num + 1} threw exception: {str(e)}")
        
        return state
    
    async def _validate_step_node(self, state: ExecutionState) -> ExecutionState:
        """Validate the current step execution using the step observer"""
        
        current_step_num = state["current_step"]
        current_step = state["plan"].steps[current_step_num]
        step_result = state["step_results"][-1]  # Get the most recent step result
        
        print(f"🔍 Validating Step {current_step_num + 1}")
        state["current_stage"] = ExecutionStage.VALIDATE_STEP
        state["messages"].append(f"[{datetime.now().isoformat()}] Validating step {current_step_num + 1}")
        
        try:
            # Validate using the observer
            validation_result = await self.step_observer.validate_step_execution(
                current_step,
                step_result,
                state["codebase_path"]
            )
            
            # Store the validation result
            state["validation_results"].append(validation_result)
            
            if validation_result.validated:
                print(f"✅ Step {current_step_num + 1} validation passed")
                state["messages"].append(f"Step {current_step_num + 1} validation successful")
                
                # Move to next step
                state["current_step"] += 1
                
            else:
                print(f"❌ Step {current_step_num + 1} validation failed: {validation_result.validation_message}")
                state["messages"].append(f"Step {current_step_num + 1} validation failed")
                state["errors"].append(f"Step {current_step_num + 1} validation failed")
                
                # Determine if we need to replan
                if validation_result.needs_replan:
                    state["needs_replan"] = True
                    print("🔄 Replanning required due to validation failure")
                else:
                    # Try to continue with next step despite validation failure
                    state["current_step"] += 1
                    print("⚠️ Continuing despite validation failure")
            
        except Exception as e:
            # Create a failed validation result
            validation_result = ValidationResult(
                step_number=current_step_num + 1,
                validated=False,
                actual_changes=[],
                expected_changes=[],
                validation_message=f"Validation exception: {str(e)}",
                needs_replan=True
            )
            
            state["validation_results"].append(validation_result)
            state["errors"].append(f"Step {current_step_num + 1} validation exception: {str(e)}")
            state["needs_replan"] = True
            print(f"💥 Step {current_step_num + 1} validation threw exception: {str(e)}")
        
        return state
    
    async def _replan_node(self, state: ExecutionState) -> ExecutionState:
        """Replan the remaining steps based on current state"""
        
        print("🔄 Replanning remaining steps...")
        state["current_stage"] = ExecutionStage.REPLAN
        state["replan_count"] += 1
        state["messages"].append(f"[{datetime.now().isoformat()}] Replanning attempt {state['replan_count']}")
        
        # Check replan limit
        if state["replan_count"] > 3:
            print("❌ Too many replan attempts, stopping execution")
            state["errors"].append("Maximum replan attempts exceeded")
            state["execution_complete"] = True
            state["execution_success"] = False
            return state
        
        try:
            # Gather context for replanning
            completed_steps = state["current_step"]
            remaining_steps = len(state["plan"].steps) - completed_steps
            
            # Create a modified user instruction that includes current state
            current_state_summary = self._summarize_current_state(state)
            
            modified_instruction = f"""
ORIGINAL REQUEST: {state['user_instruction']}

CURRENT EXECUTION STATE:
- Completed steps: {completed_steps}/{len(state['plan'].steps)}
- Last validation failure: {state['validation_results'][-1].validation_message if state['validation_results'] else 'None'}
- Current state: {current_state_summary}

Please create a new plan for the remaining work, taking into account what has already been completed and what went wrong.
"""
            
            # Use the planner to create a new plan
            replan_result = await self.replanner.plan(modified_instruction, state["codebase_path"])
            
            if replan_result["completed"] and replan_result["plan_validated"]:
                # Replace the remaining steps with the new plan
                new_steps = replan_result["plan"].steps
                
                # Keep completed steps and replace remaining ones
                state["plan"].steps = state["plan"].steps[:completed_steps] + new_steps
                state["total_steps"] = len(state["plan"].steps)
                
                print(f"✅ Replanning successful: {len(new_steps)} new steps added")
                state["messages"].append(f"Replanning successful: {len(new_steps)} new steps")
                state["needs_replan"] = False
                
            else:
                print("❌ Replanning failed")
                state["errors"].append("Replanning failed")
                state["execution_complete"] = True
                state["execution_success"] = False
            
        except Exception as e:
            print(f"💥 Replanning threw exception: {str(e)}")
            state["errors"].append(f"Replanning exception: {str(e)}")
            state["execution_complete"] = True
            state["execution_success"] = False
        
        return state
    
    async def _complete_execution_node(self, state: ExecutionState) -> ExecutionState:
        """Complete the plan execution"""
        
        print("🏁 Completing plan execution...")
        state["current_stage"] = ExecutionStage.COMPLETE
        state["execution_complete"] = True
        state["messages"].append(f"[{datetime.now().isoformat()}] Plan execution completed")
        
        # Determine overall success
        successful_steps = sum(1 for result in state["step_results"] if result.success)
        validated_steps = sum(1 for result in state["validation_results"] if result.validated)
        
        state["execution_success"] = (
            successful_steps == len(state["step_results"]) and
            validated_steps >= len(state["validation_results"]) * 0.8  # 80% validation success rate
        )
        
        if state["execution_success"]:
            print(f"✅ Plan execution completed successfully: {successful_steps}/{len(state['step_results'])} steps successful")
        else:
            print(f"⚠️ Plan execution completed with issues: {successful_steps}/{len(state['step_results'])} steps successful")
        
        return state
    
    def _should_validate_or_complete(self, state: ExecutionState) -> str:
        """Determine if we should validate the current step or complete execution"""
        
        # If we've completed all steps, go to completion
        if state["current_step"] >= len(state["plan"].steps):
            return "complete"
        
        # Otherwise, validate the current step
        return "validate"
    
    def _should_continue_replan_or_complete(self, state: ExecutionState) -> str:
        """Determine if we should continue, replan, or complete after validation"""
        
        # If replanning is needed, do that
        if state["needs_replan"]:
            return "replan"
        
        # If we've completed all steps, complete execution
        if state["current_step"] >= len(state["plan"].steps):
            return "complete"
        
        # Otherwise, continue with next step
        return "continue"
    
    def _summarize_current_state(self, state: ExecutionState) -> str:
        """Summarize the current execution state for replanning"""
        
        summary_parts = []
        
        # Summarize step results
        successful_steps = [r for r in state["step_results"] if r.success]
        failed_steps = [r for r in state["step_results"] if not r.success]
        
        summary_parts.append(f"Successful steps: {len(successful_steps)}")
        summary_parts.append(f"Failed steps: {len(failed_steps)}")
        
        # Summarize validation results
        validated_steps = [r for r in state["validation_results"] if r.validated]
        failed_validations = [r for r in state["validation_results"] if not r.validated]
        
        summary_parts.append(f"Validated steps: {len(validated_steps)}")
        summary_parts.append(f"Failed validations: {len(failed_validations)}")
        
        # Include recent errors
        if state["errors"]:
            recent_errors = state["errors"][-3:]  # Last 3 errors
            summary_parts.append(f"Recent errors: {'; '.join(recent_errors)}")
        
        return "; ".join(summary_parts)
    
    async def execute_plan(
        self,
        plan: CodePlan,
        user_instruction: str,
        codebase_path: Optional[str] = None
    ) -> ExecutionState:
        """Execute a plan step by step"""
        
        print(f"🚀 Starting Plan Execution: {plan.description}")
        
        # Create initial execution state
        initial_state = create_initial_execution_state(plan, user_instruction, codebase_path)
        
        if self.graph is not None:
            # Use LangGraph if available
            result = await self.graph.ainvoke(initial_state)
        else:
            # Fallback to sequential execution
            result = await self._fallback_execution(initial_state)
        
        print("✅ Plan execution workflow completed!")
        return result
    
    async def _fallback_execution(self, state: ExecutionState) -> ExecutionState:
        """Fallback execution implementation when LangGraph is not available"""
        print("📋 Using fallback execution (LangGraph not available)")
        
        # Execute stages sequentially
        state = await self._prepare_execution_node(state)
        
        while not state["execution_complete"]:
            # Execute current step
            state = await self._execute_step_node(state)
            
            if state["execution_complete"]:
                break
            
            # Validate the step
            state = await self._validate_step_node(state)
            
            # Check if we need to replan
            if state["needs_replan"]:
                state = await self._replan_node(state)
                
                if state["execution_complete"]:
                    break
        
        # Complete execution
        state = await self._complete_execution_node(state)
        
        return state

# Convenience function for direct use
async def execute_implementation_plan(
    plan: CodePlan,
    user_instruction: str,
    codebase_path: Optional[str] = None
) -> Dict[str, Any]:
    """Execute an implementation plan step by step"""
    
    executor = PlanExecutorGraph()
    result_state = await executor.execute_plan(plan, user_instruction, codebase_path)
    
    return {
        "success": result_state["execution_success"],
        "completed": result_state["execution_complete"],
        "steps_executed": len(result_state["step_results"]),
        "steps_validated": len(result_state["validation_results"]),
        "replan_count": result_state["replan_count"],
        "step_results": result_state["step_results"],
        "validation_results": result_state["validation_results"],
        "messages": result_state["messages"],
        "errors": result_state["errors"]
    } 