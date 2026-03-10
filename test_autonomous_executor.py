#!/usr/bin/env python3
"""Test script for the LangGraph-based Autonomous Step Executor with HopTree initialization"""

import asyncio
import sys
import os
from dotenv import load_dotenv

# Add the current directory to Python path to import the executor
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, current_dir)

# Import required modules for initialization
from ast_hopping_impl.hoptree_utils.build_hoptree import build_hoptree_from_directory
import ast_hopping_impl.globals.hoptree as hoptree_globals
from ast_hopping_impl.globals.context import set_current_repo_id
from ast_hopping_impl.semantic.ingest_handles import ingest_all_handles
from ast_hopping_impl.semantic.index_utils import clear_index
from ast_hopping_impl.executor.langgraph_executor.autonomous_step_executor import execute_autonomous_step

def get_flag_file(repo_path: str) -> str:
    """Get the flag file path to track ingestion completion"""
    repo_name = os.path.basename(os.path.normpath(repo_path))
    return f".ingestion_done_{repo_name}"

def should_skip_ingestion(repo_path: str) -> bool:
    """Check if ingestion should be skipped (already done)"""
    return False

def mark_ingestion_complete(repo_path: str):
    """Mark ingestion as complete by creating flag file"""
    with open(get_flag_file(repo_path), "w") as f:
        f.write("done")

async def initialize_hoptree_and_pinecone(codebase_path: str):
    """Initialize HopTree and ingest to Pinecone"""
    
    print("🔧 INITIALIZING HOPTREE AND PINECONE")
    print("=" * 50)
    
    # Load environment variables
    load_dotenv()
    if not os.getenv("OPENAI_API_KEY"):
        raise ValueError("Missing OPENAI_API_KEY in environment")
    if not os.getenv("PINECONE_API_KEY"):
        raise ValueError("Missing PINECONE_API_KEY in environment")
    
    # Set current repo ID
    repo_name = os.path.basename(os.path.normpath(codebase_path))
    current_repo_id = f"test_{repo_name}"
    set_current_repo_id(current_repo_id)
    print(f"📋 Set repo ID: {current_repo_id}")
    
    # 1. Build HopTree and set in globals
    print(f"🌳 Building HopTree from: {codebase_path}")
    hoptree = build_hoptree_from_directory(codebase_path)
    hoptree_globals.set_hoptree(hoptree)
    print(f"✅ HopTree built and set in globals ({len(hoptree.handles)} handles)")
    
    # 2. Ingest all handles into Pinecone
    if should_skip_ingestion(codebase_path):
        print(f"⏭️  Skipping ingestion (already done for {codebase_path})")
    else:
        print(f"📤 Ingesting handles into Pinecone for {codebase_path}...")
        # Note: Uncomment the line below if you want to clear the index first
        # clear_index(current_repo_id)
        await ingest_all_handles(current_repo_id=current_repo_id)
        mark_ingestion_complete(codebase_path)
        print("✅ Semantic vector ingestion completed")
    
    print("🎯 HopTree and Pinecone initialization complete!")
    print()

async def test_step_executor():
    """Test the autonomous step executor with a real step"""
    
    # Define the codebase path 
    codebase_path = "/mnt/c/codebase-generation/ast_hopping_impl/executor/langgraph_executor/codebase_c8693edf"
    
    # Convert Windows path if needed
    if codebase_path.startswith("/mnt/c/"):
        windows_path = codebase_path.replace("/mnt/c/", "C:/").replace("/", "\\")
        if os.path.exists(windows_path):
            codebase_path = windows_path
    
    print("🧪 Testing LangGraph Autonomous Step Executor")
    print("=" * 60)
    print(f"📂 Codebase Path: {codebase_path}")
    print(f"⚙️  Max Actions Config: 100 (preventing premature termination)")
    
    # Initialize HopTree and Pinecone first
    try:
        await initialize_hoptree_and_pinecone(codebase_path)
    except Exception as e:
        print(f"❌ Initialization failed: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # Define the first step from the execution plan
    step = {
    "step_number": 1,
    "description": "Remove the exponential method from the Calculator class",
    "action": "execute",
    "target": "calculator.py",
    "details": "Remove the entire exponential method from the Calculator class, including its signature, docstring, and implementation. This is the method that starts with 'def exponential(self, base: Union[int, float], exponent: Union[int, float]) -> Union[int, float]:' and includes all its implementation code with validation and error handling.",
    "success_criteria": "The Calculator class no longer contains an exponential method",
    "rationale": "Remove the core exponential functionality first. This will break the CLI temporarily but keeps the calculator class clean."
  }
    
    print(f"🎯 Step: {step['description']}")
    print("=" * 60)
    
    try:
        # Execute the step with increased action limit
        result = await execute_autonomous_step(
            step=step,
            codebase_path=codebase_path,
            context={},
            max_actions=100  # Allow up to 100 actions for complex operations
        )
        
        print(f"\n✅ Execution Complete!")
        print(f"   📊 Success: {result.success}")
        print(f"   🎯 Action: {result.action_taken}")
        print(f"   📄 Target: {result.target_file}")
        print(f"   ⏱️  Time: {result.execution_time:.2f}s")
        
        if result.changes_made:
            print(f"   📝 Changes:")
            for change in result.changes_made:
                print(f"      • {change}")
        
        if result.error_message:
            print(f"   ❌ Error: {result.error_message}")
        
        # If successful, let's also test a simpler step
        if result.success:
            print("\n" + "=" * 60)
            print("🔍 Testing a simpler exploration step...")
            
            simple_step = {
                "step_number": 2,
                "description": "Explore the calculator.py file structure",
                "action": "analyze",
                "target": "calculator.py",
                "details": "Use exploration tools to understand the current structure of calculator.py file, count methods, and identify the exponential method location.",
                "success_criteria": "Successfully analyze the file structure and provide information about its contents",
                "rationale": "Test the exploration capabilities of the autonomous executor"
            }
            
            simple_result = await execute_autonomous_step(
                step=simple_step,
                codebase_path=codebase_path,
                context={},
                max_actions=100
            )
            
            print(f"📊 Simple Step Success: {simple_result.success}")
            if simple_result.changes_made:
                for change in simple_result.changes_made:
                    print(f"   • {change}")
            if simple_result.error_message:
                print(f"   ❌ Error: {simple_result.error_message}")
            
    except Exception as e:
        print(f"💥 Test failed with exception: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_step_executor()) 