"""
Example usage of the LangGraph Code Planner with Enhanced Intelligence

This demonstrates how to use the enhanced planner that combines:
1. DAG-based codebase analysis
2. Code fragment analysis using AST tools
3. Claude Advanced reasoning
4. Multi-stage planning workflow
5. Step-by-step execution with validation
"""

import asyncio
import sys
import os

# Add the project root to the Python path so we can import from ast_hopping_impl
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from ast_hopping_impl.executor.langgraph_executor.planner import create_implementation_plan, CodePlannerGraph
from ast_hopping_impl.executor.langgraph_executor.unified_executor import execute_code_request, UnifiedLangGraphExecutor

async def example_tool_demonstration():
    """Example: Demonstrate AST tool usage clearly"""
    
    print("\n🚀 Example: AST Tool Usage Demonstration")
    print("=" * 60)
    
    # Simple request that will clearly show tool usage
    instruction = "Add a simple print statement to any Python file"
    codebase_path = "/mnt/c/codebase-generation/ast_hopping_impl/testing/test_data_1"
    
    print(f"📝 Instruction: {instruction}")
    print(f"📁 Codebase: {codebase_path}")
    print()
    
    try:
        # Create executor to show tool registry
        from ast_hopping_impl.executor.langgraph_executor.step_executor import StepExecutorAgent
        from ast_hopping_impl.executor.langgraph_executor.tools import tool_registry
        
        executor = StepExecutorAgent()
        
        print("🔧 AVAILABLE AST TOOLS:")
        for tool_name, tool_obj in executor.tool_registry.ast_tools.items():
            print(f"  ✅ {tool_name}: {tool_obj.__class__.__name__}")
        print()
        
        # Test search functionality
        print("🔍 TESTING SEARCH TOOL:")
        search_step = {
            "step_number": 1,
            "description": "Search for Python files",
            "action": "search_handles",
            "target": "python file class function",
            "details": "Find Python files and classes to modify"
        }
        
        search_result = await executor.execute_step(search_step, codebase_path)
        print(f"📊 Search Result: {search_result.success}")
        print(f"📊 Changes: {search_result.changes_made}")
        if search_result.error_message:
            print(f"❌ Error: {search_result.error_message}")
        print()
        
        # Test patch functionality if we have a specific file
        print("🔧 TESTING PATCH TOOL:")
        patch_step = {
            "step_number": 2,
            "description": "Add print statement",
            "action": "execute_patch",
            "target": "hello_world.py",  # Common test file
            "details": "Add a simple print statement at the end of the file: print('Hello from AST tools!')"
        }
        
        patch_result = await executor.execute_step(patch_step, codebase_path)
        print(f"📊 Patch Result: {patch_result.success}")
        print(f"📊 Changes: {patch_result.changes_made}")
        if patch_result.error_message:
            print(f"❌ Error: {patch_result.error_message}")
        print()
        
        return {
            "search_result": search_result,
            "patch_result": patch_result,
            "tools_available": list(executor.tool_registry.ast_tools.keys())
        }
        
    except Exception as e:
        print(f"❌ Tool demonstration failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

async def example_simple_execution():
    """Example: Simple end-to-end execution with a basic request"""
    
    print("🚀 Example 1: Simple End-to-End Execution")
    print("=" * 60)
    
    # Simple request that should work without a large codebase
    instruction = "Create a simple calculator class with add, subtract, multiply, and divide methods"
    codebase_path = "/mnt/c/codebase-generation/ast_hopping_impl/testing/test_data_1"
    
    try:
        # Execute the full workflow (planning + execution)
        result = await execute_code_request(instruction, codebase_path)
        
        # Create executor to get summary
        executor = UnifiedLangGraphExecutor()
        summary = executor.get_execution_summary(result)
        
        print(summary)
        
        # Show detailed results
        planning = result.get("planning_phase", {})
        execution = result.get("execution_phase", {})
        
        print(f"\n📋 PLANNING DETAILS:")
        print(f"  Success: {planning.get('success', False)}")
        if planning.get('plan'):
            print(f"  Steps Created: {len(planning['plan'].steps)}")
            print(f"  Estimated Complexity: {planning['plan'].estimated_complexity}")
        
        print(f"\n🔧 EXECUTION DETAILS:")
        print(f"  Success: {execution.get('success', False)}")
        print(f"  Steps Executed: {execution.get('steps_executed', 0)}")
        print(f"  Steps Validated: {execution.get('steps_validated', 0)}")
        print(f"  Replan Count: {execution.get('replan_count', 0)}")
        
        return result
        
    except Exception as e:
        print(f"❌ Simple execution failed: {str(e)}")
        return None

async def example_with_codebase():
    """Example: Planning with full codebase analysis"""
    
    print("\n🚀 Example 2: Full Codebase Analysis + Planning + Execution")
    print("=" * 60)
    
    instruction = "Add a simple health check method to the Animal class that returns the animal's current status"
    codebase_path = "/mnt/c/codebase-generation/ast_hopping_impl/testing/test_data_1"  # Replace with actual path
    
    try:
        # Execute the full workflow
        result = await execute_code_request(instruction, codebase_path)
        
        # Show results
        executor = UnifiedLangGraphExecutor()
        summary = executor.get_execution_summary(result)
        print(summary)
        
        return result
        
    except Exception as e:
        print(f"❌ Codebase execution failed: {str(e)}")
        return None

async def example_planning_only():
    """Example: Planning only (original functionality)"""
    
    print("\n🚀 Example 3: Planning Only (No Execution)")
    print("=" * 60)
    
    instruction = "Add logging functionality to track all animal activities"
    codebase_path = "/mnt/c/codebase-generation/ast_hopping_impl/testing/test_data_1"
    
    try:
        result = await create_implementation_plan(
            user_instruction=instruction,
            codebase_path=codebase_path
        )
        
        print(f"✅ Success: {result['success']}")
        print(f"📋 Plan Description: {result['plan'].description}")
        print(f"🔧 Steps Count: {len(result['plan'].steps)}")
        print(f"📁 Files to Modify: {result['file_selection'].files_to_modify}")
        print(f"📊 File Count: {result.get('codebase_analysis', {}).file_count}")
        
        # Print first few steps to show the single-file constraint
        print(f"\n📋 PLAN STEPS (showing single-file focus):")
        for i, step in enumerate(result['plan'].steps[:5]):
            print(f"\nStep {i+1}: {step.get('description', 'No description')}")
            print(f"  Action: {step.get('action', 'unknown')}")
            print(f"  Target: {step.get('target', 'unknown')}")
            print(f"  Details: {step.get('details', 'No details')[:100]}...")
        
        if len(result['plan'].steps) > 5:
            print(f"\n... and {len(result['plan'].steps) - 5} more steps")
        
        return result
        
    except Exception as e:
        print(f"❌ Planning failed: {str(e)}")
        return None

async def example_step_by_step():
    """Example: Step-by-step planning process"""
    
    print("\n🚀 Example 4: Step-by-Step Planning Process")
    print("=" * 60)
    
    planner = CodePlannerGraph()
    
    instruction = "Add authentication middleware to the API endpoints"
    
    try:
        # Run the full planning workflow
        state = await planner.plan(instruction, None)
        
        print(f"✅ Planning Complete: {state['completed']}")
        print(f"📝 Messages: {len(state['messages'])}")
        print(f"⚠️ Errors: {len(state['errors'])}")
        
        # Show the planning stages
        print("\n📋 Planning Process:")
        for message in state['messages']:
            print(f"  {message}")
        
        if state['errors']:
            print("\n⚠️ Errors:")
            for error in state['errors']:
                print(f"  {error}")
        
        # Show final plan
        plan = state['plan']
        print(f"\n📋 Final Plan:")
        print(f"  ID: {plan.plan_id}")
        print(f"  Description: {plan.description}")
        print(f"  Complexity: {plan.estimated_complexity}")
        print(f"  Steps: {len(plan.steps)}")
        print(f"  Risks: {len(plan.risks)}")
        
        return state
        
    except Exception as e:
        print(f"❌ Step-by-step planning failed: {str(e)}")
        return None

async def main():
    """Run all examples"""
    
    print("🎯 LangGraph Code Planner & Executor Examples")
    print("=" * 80)
    
    # Example 0: Tool demonstration (new)
    try:
        print("🔧 Running Tool Demonstration...")
        result0 = await example_tool_demonstration()
        if result0:
            print("✅ Tool demonstration completed successfully!")
            print(f"Available tools: {result0['tools_available']}")
        else:
            print("⚠️ Tool demonstration had issues")
    except Exception as e:
        print(f"❌ Tool demonstration failed: {e}")
    
    print("\n" + "="*80 + "\n")
    
    # Example 1: Simple end-to-end execution
    try:
        result1 = await example_simple_execution()
        if result1 and result1.get("success"):
            print("✅ Example 1: Simple execution completed successfully!")
        else:
            print("⚠️ Example 1: Simple execution had issues")
    except Exception as e:
        print(f"❌ Example 1 failed: {e}")
    
    # Example 2: Full codebase execution
    try:
        result2 = await example_with_codebase()
        if result2 and result2.get("success"):
            print("✅ Example 2: Codebase execution completed successfully!")
        else:
            print("⚠️ Example 2: Codebase execution had issues")
    except Exception as e:
        print(f"❌ Example 2 failed: {e}")
    
    # Example 3: Planning only
    try:
        result3 = await example_planning_only()
        if result3 and result3.get("success"):
            print("✅ Example 3: Planning completed successfully!")
        else:
            print("⚠️ Example 3: Planning had issues")
    except Exception as e:
        print(f"❌ Example 3 failed: {e}")
    
    # Example 4: Step-by-step process
    try:
        result4 = await example_step_by_step()
        if result4 and result4.get("completed"):
            print("✅ Example 4: Step-by-step process completed!")
        else:
            print("⚠️ Example 4: Step-by-step process had issues")
    except Exception as e:
        print(f"❌ Example 4 failed: {e}")
    
    print("\n✅ All examples completed!")
    print("\n💡 KEY IMPROVEMENTS:")
    print("   🎯 HopTree initialization happens ONCE per session (no re-ingestion during replanning)")
    print("   🔧 AST tools are clearly demonstrated with detailed logging")
    print("   📋 Single-file constraint breaks changes into atomic steps")
    print("   🔄 Replanning reuses existing codebase analysis")
    print("\n💡 TIP: The unified executor combines planning and execution automatically.")
    print("   Use execute_code_request() for full end-to-end workflows.")

if __name__ == "__main__":
    asyncio.run(main()) 