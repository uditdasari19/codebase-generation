"""
Unified LangGraph Executor combining Planning and Execution.

This module provides a single interface that combines the planning phase
and the step-by-step execution phase with validation and replanning.
"""

import asyncio
from typing import Dict, Any, Optional
from datetime import datetime

from .planner import create_implementation_plan
from .plan_executor import execute_implementation_plan
from .states import CodePlan

class UnifiedLangGraphExecutor:
    """Unified executor that handles both planning and execution phases"""
    
    def __init__(self):
        pass
    
    async def execute_request(
        self,
        user_instruction: str,
        codebase_path: Optional[str] = None,
        max_replan_attempts: int = 3
    ) -> Dict[str, Any]:
        """
        Execute a user request from start to finish.
        
        This method:
        1. Creates an implementation plan using the LangGraph planner
        2. Executes the plan step by step using the plan executor
        3. Validates each step and replans if necessary
        4. Returns comprehensive results
        
        Args:
            user_instruction: The user's request/instruction
            codebase_path: Optional path to the codebase
            max_replan_attempts: Maximum number of replanning attempts
            
        Returns:
            Dictionary containing execution results and metadata
        """
        
        print(f"🚀 Starting Unified Execution for: {user_instruction[:100]}...")
        
        execution_start = datetime.now()
        result = {
            "success": False,
            "completed": False,
            "user_instruction": user_instruction,
            "codebase_path": codebase_path,
            "execution_start": execution_start.isoformat(),
            "execution_end": None,
            "planning_phase": {},
            "execution_phase": {},
            "overall_messages": [],
            "overall_errors": []
        }
        
        try:
            # Phase 1: Planning
            print("📋 Phase 1: Creating Implementation Plan...")
            result["overall_messages"].append("Starting planning phase")
            
            planning_result = await create_implementation_plan(
                user_instruction, 
                codebase_path
            )
            
            result["planning_phase"] = planning_result
            
            if not planning_result["success"]:
                result["overall_errors"].append("Planning phase failed")
                result["completed"] = True
                return result
            
            print(f"✅ Planning completed: {len(planning_result['plan'].steps)} steps created")
            result["overall_messages"].append(f"Planning successful: {len(planning_result['plan'].steps)} steps")
            
            # Phase 2: Execution
            print("🔧 Phase 2: Executing Implementation Plan...")
            result["overall_messages"].append("Starting execution phase")
            
            execution_result = await execute_implementation_plan(
                planning_result["plan"],
                user_instruction,
                codebase_path
            )
            
            result["execution_phase"] = execution_result
            
            # Determine overall success
            result["success"] = execution_result["success"]
            result["completed"] = execution_result["completed"]
            
            if result["success"]:
                print("✅ Unified execution completed successfully!")
                result["overall_messages"].append("Execution completed successfully")
            else:
                print("⚠️ Unified execution completed with issues")
                result["overall_messages"].append("Execution completed with issues")
                
        except Exception as e:
            print(f"💥 Unified execution failed: {str(e)}")
            result["overall_errors"].append(f"Unified execution exception: {str(e)}")
            result["completed"] = True
            
        finally:
            result["execution_end"] = datetime.now().isoformat()
            execution_duration = datetime.now() - execution_start
            result["execution_duration_seconds"] = execution_duration.total_seconds()
            
            print(f"⏱️ Total execution time: {execution_duration.total_seconds():.2f} seconds")
        
        return result
    
    async def execute_with_custom_plan(
        self,
        plan: CodePlan,
        user_instruction: str,
        codebase_path: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Execute a custom plan (skip planning phase).
        
        Args:
            plan: Pre-created CodePlan to execute
            user_instruction: Original user instruction for context
            codebase_path: Optional path to the codebase
            
        Returns:
            Dictionary containing execution results
        """
        
        print(f"🚀 Starting Execution with Custom Plan: {plan.description}")
        
        execution_start = datetime.now()
        result = {
            "success": False,
            "completed": False,
            "user_instruction": user_instruction,
            "codebase_path": codebase_path,
            "execution_start": execution_start.isoformat(),
            "execution_end": None,
            "planning_phase": {"success": True, "plan": plan, "messages": ["Using custom plan"]},
            "execution_phase": {},
            "overall_messages": ["Using custom plan"],
            "overall_errors": []
        }
        
        try:
            # Execute the custom plan
            execution_result = await execute_implementation_plan(
                plan,
                user_instruction,
                codebase_path
            )
            
            result["execution_phase"] = execution_result
            result["success"] = execution_result["success"]
            result["completed"] = execution_result["completed"]
            
            if result["success"]:
                print("✅ Custom plan execution completed successfully!")
                result["overall_messages"].append("Custom plan execution successful")
            else:
                print("⚠️ Custom plan execution completed with issues")
                result["overall_messages"].append("Custom plan execution had issues")
                
        except Exception as e:
            print(f"💥 Custom plan execution failed: {str(e)}")
            result["overall_errors"].append(f"Custom plan execution exception: {str(e)}")
            result["completed"] = True
            
        finally:
            result["execution_end"] = datetime.now().isoformat()
            execution_duration = datetime.now() - execution_start
            result["execution_duration_seconds"] = execution_duration.total_seconds()
        
        return result
    
    def get_execution_summary(self, result: Dict[str, Any]) -> str:
        """Generate a human-readable summary of execution results"""
        
        lines = []
        lines.append("=" * 60)
        lines.append("UNIFIED LANGGRAPH EXECUTION SUMMARY")
        lines.append("=" * 60)
        
        # Basic info
        lines.append(f"Request: {result['user_instruction'][:100]}...")
        lines.append(f"Codebase: {result['codebase_path'] or 'None specified'}")
        lines.append(f"Duration: {result.get('execution_duration_seconds', 0):.2f} seconds")
        lines.append("")
        
        # Planning phase
        planning = result.get("planning_phase", {})
        lines.append("PLANNING PHASE:")
        if planning.get("success"):
            plan_steps = len(planning.get("plan", {}).get("steps", []))
            lines.append(f"  ✅ Success: {plan_steps} steps created")
        else:
            lines.append(f"  ❌ Failed: {'; '.join(planning.get('errors', []))}")
        lines.append("")
        
        # Execution phase
        execution = result.get("execution_phase", {})
        lines.append("EXECUTION PHASE:")
        if execution.get("success"):
            steps_executed = execution.get("steps_executed", 0)
            steps_validated = execution.get("steps_validated", 0)
            replan_count = execution.get("replan_count", 0)
            lines.append(f"  ✅ Success: {steps_executed} steps executed, {steps_validated} validated")
            if replan_count > 0:
                lines.append(f"  🔄 Replanning: {replan_count} attempts")
        else:
            lines.append(f"  ❌ Failed or incomplete")
            if execution.get("errors"):
                lines.append(f"     Errors: {'; '.join(execution['errors'][:3])}")
        lines.append("")
        
        # Overall result
        lines.append("OVERALL RESULT:")
        if result["success"]:
            lines.append("  ✅ SUCCESS - Request completed successfully")
        elif result["completed"]:
            lines.append("  ⚠️  COMPLETED WITH ISSUES - Request finished but had problems")
        else:
            lines.append("  ❌ FAILED - Request could not be completed")
        
        if result.get("overall_errors"):
            lines.append("  Errors:")
            for error in result["overall_errors"][:5]:  # Show first 5 errors
                lines.append(f"    - {error}")
        
        lines.append("=" * 60)
        
        return "\n".join(lines)

# Convenience function for direct use
async def execute_code_request(
    user_instruction: str,
    codebase_path: Optional[str] = None
) -> Dict[str, Any]:
    """
    Execute a code modification request from start to finish.
    
    This is the main entry point for the unified LangGraph executor.
    """
    executor = UnifiedLangGraphExecutor()
    return await executor.execute_request(user_instruction, codebase_path)

# Example usage function
async def example_usage():
    """Example of how to use the unified executor"""
    
    # Example 1: Simple request
    result = await execute_code_request(
        "Add a health monitoring system to the zoo application",
        codebase_path="/path/to/zoo/codebase"
    )
    
    # Print summary
    executor = UnifiedLangGraphExecutor()
    print(executor.get_execution_summary(result))
    
    # Example 2: Using the class directly for more control
    executor = UnifiedLangGraphExecutor()
    result = await executor.execute_request(
        "Implement user authentication with JWT tokens",
        codebase_path="/path/to/web/app"
    )
    
    return result

if __name__ == "__main__":
    # Run example if this file is executed directly
    asyncio.run(example_usage()) 