"""
Step Executor Sub-Agent for Plan Execution.

This module implements a sub-agent that can execute individual plan steps
using the available AST hopping tools.
"""

import time
import os
import asyncio
import traceback
from typing import Dict, Any, List, Optional
from datetime import datetime

# Handle both relative and absolute imports
try:
    # Try relative imports first (when run as module)
    from .states import StepResult, ExecutionStage
    from .tools import tool_registry
    from .autonomous_step_executor import execute_autonomous_step
except ImportError:
    # Fallback to absolute imports (when run directly)
    try:
        from states import StepResult, ExecutionStage
        from tools import tool_registry
        from autonomous_step_executor import execute_autonomous_step
    except ImportError:
        # If still failing, try adding current directory to path
        import sys
        sys.path.append(os.path.dirname(os.path.abspath(__file__)))
        from states import StepResult, ExecutionStage
        from tools import tool_registry
        from autonomous_step_executor import execute_autonomous_step

from models import call_llm

class StepExecutorAgent:
    """Sub-agent responsible for executing individual plan steps"""
    
    def __init__(self):
        self.tool_registry = tool_registry
    
    async def execute_step(
        self, 
        step: Dict[str, Any], 
        codebase_path: Optional[str],
        context: Dict[str, Any] = None
    ) -> StepResult:
        """Execute a single plan step"""
        
        start_time = time.time()
        step_number = step.get("step_number", 0)
        action = step.get("action", "")
        target = step.get("target", "")
        details = step.get("details", "")
        
        print(f"🔧 Executing Step {step_number}: {step.get('description', 'No description')}")
        
        try:
            if action == "search_handles":
                result = await self._execute_search_handles(target, details, codebase_path, context)
            elif action == "get_handle":
                result = await self._execute_get_handle(target, details, codebase_path, context)
            elif action == "execute_patch":
                result = await self._execute_patch(target, details, codebase_path, context)
            elif action == "create_file":
                result = await self._execute_create_file(target, details, codebase_path, context)
            elif action == "delete_file":
                result = await self._execute_delete_file(target, details, codebase_path, context)
            elif action == "execute":
                result = await execute_autonomous_step(step, codebase_path, context)
            else:
                result = StepResult(
                    step_number=step_number,
                    success=False,
                    action_taken=action,
                    target_file=target,
                    changes_made=[],
                    error_message=f"Unknown action: {action}",
                    execution_time=time.time() - start_time
                )
            
            result.execution_time = time.time() - start_time
            return result
            
        except Exception as e:
            return StepResult(
                step_number=step_number,
                success=False,
                action_taken=action,
                target_file=target,
                changes_made=[],
                error_message=f"Execution failed: {str(e)}",
                execution_time=time.time() - start_time
            )
    
    async def _execute_search_handles(
        self, 
        target: str, 
        details: str, 
        codebase_path: Optional[str],
        context: Dict[str, Any]
    ) -> StepResult:
        """Execute search_handles action using AST search tools"""
        
        print(f"🔍 Using AST search tool: search_handle_tool")
        
        # Use Claude to determine the best search strategy
        system_prompt = """You are an expert code search agent. Your task is to determine the best search strategy for finding code elements.

Given a search target and implementation details, determine:
1. What specific code elements to search for
2. What search patterns or keywords to use
3. What file types or directories to focus on

Respond with a JSON object containing your search strategy."""

        user_prompt = f"""
SEARCH TARGET: {target}
IMPLEMENTATION DETAILS: {details}
CODEBASE PATH: {codebase_path}

Please provide a search strategy to find the relevant code elements for this step.

Response format:
{{
    "search_query": "specific search query",
    "search_type": "semantic|pattern|function|class",
    "file_patterns": ["*.py", "*.js", etc.],
    "expected_results": "what we expect to find"
}}
"""
        
        try:
            print("🧠 Generating search strategy with Claude...")
            search_strategy_response = call_llm(
                developer_prompt=system_prompt,
                user_prompt=user_prompt,
                reasoning_effort="medium"
            )
            
            # Parse search strategy
            import json
            try:
                search_strategy = json.loads(search_strategy_response)
                print(f"📋 Search strategy: {search_strategy['search_query']}")
            except json.JSONDecodeError:
                search_strategy = {
                    "search_query": target,
                    "search_type": "semantic",
                    "file_patterns": ["*.py"],
                    "expected_results": "relevant code elements"
                }
                print("⚠️ Using fallback search strategy")
            
            # Execute the search using the AST search tool
            print(f"🔧 Executing AST tool: search_handle_tool.ainvoke()")
            search_tool = self.tool_registry.ast_tools.get('search_handle')
            if search_tool:
                print(f"✅ Found search_handle tool, invoking with query: '{search_strategy['search_query']}'")
                
                # Use the search handle tool properly
                search_result = await search_tool.ainvoke({
                    "query": search_strategy["search_query"],
                    "top_k": 10
                })
                
                print(f"📊 Search result type: {type(search_result)}")
                print(f"📊 Search result content: {search_result}")
                
                if isinstance(search_result, list) and search_result:
                    print(f"✅ Search successful: found {len(search_result)} handles")
                    return StepResult(
                        step_number=0,
                        success=True,
                        action_taken="search_handles",
                        target_file="multiple",
                        changes_made=[f"Found {len(search_result)} handles: {search_result[:5]}"],
                        error_message=None
                    )
                else:
                    print("❌ Search returned no results or invalid format")
                    return StepResult(
                        step_number=0,
                        success=False,
                        action_taken="search_handles",
                        target_file="multiple",
                        changes_made=[],
                        error_message="No handles found or search returned invalid result"
                    )
            else:
                print("❌ search_handle tool not found in registry")
                print(f"Available tools: {list(self.tool_registry.ast_tools.keys())}")
                return StepResult(
                    step_number=0,
                    success=False,
                    action_taken="search_handles",
                    target_file="multiple",
                    changes_made=[],
                    error_message="search_handle tool not available"
                )
                
        except Exception as e:
            print(f"❌ Search execution failed: {str(e)}")
            return StepResult(
                step_number=0,
                success=False,
                action_taken="search_handles",
                target_file="multiple",
                changes_made=[],
                error_message=f"Search execution failed: {str(e)}"
            )
    
    async def _execute_get_handle(
        self, 
        target: str, 
        details: str, 
        codebase_path: Optional[str],
        context: Dict[str, Any]
    ) -> StepResult:
        """Execute get_handle action using AST get_handle tool"""
        
        print(f"🔍 Using AST tool: get_handle_tool for handle: {target}")
        
        try:
            print(f"🔧 Executing AST tool: get_handle_tool.ainvoke()")
            get_handle_tool = self.tool_registry.ast_tools.get('get_handle')
            if get_handle_tool:
                print(f"✅ Found get_handle tool, invoking with handle_id: '{target}'")
                
                handle_result = await get_handle_tool.ainvoke({
                    "handle_id": target
                })
                
                print(f"📊 Handle result type: {type(handle_result)}")
                print(f"📊 Handle result keys: {list(handle_result.keys()) if isinstance(handle_result, dict) else 'Not a dict'}")
                
                if isinstance(handle_result, dict) and handle_result:
                    print(f"✅ Handle retrieval successful")
                    return StepResult(
                        step_number=0,
                        success=True,
                        action_taken="get_handle",
                        target_file=target,
                        changes_made=[f"Retrieved handle info for {target}"],
                        error_message=None
                    )
                else:
                    print("❌ Handle retrieval returned invalid result")
                    return StepResult(
                        step_number=0,
                        success=False,
                        action_taken="get_handle",
                        target_file=target,
                        changes_made=[],
                        error_message="Handle retrieval returned invalid result"
                    )
            else:
                print("❌ get_handle tool not found in registry")
                print(f"Available tools: {list(self.tool_registry.ast_tools.keys())}")
                return StepResult(
                    step_number=0,
                    success=False,
                    action_taken="get_handle",
                    target_file=target,
                    changes_made=[],
                    error_message="get_handle tool not available"
                )
                
        except Exception as e:
            print(f"❌ Handle retrieval failed: {str(e)}")
            return StepResult(
                step_number=0,
                success=False,
                action_taken="get_handle",
                target_file=target,
                changes_made=[],
                error_message=f"Handle retrieval failed: {str(e)}"
            )
    
    async def _execute_patch(
        self, 
        target: str, 
        details: str, 
        codebase_path: Optional[str],
        context: Dict[str, Any]
    ) -> StepResult:
        """Execute execute_patch action using AST patch tool"""
        
        print(f"🔧 Using AST tool: execute_patch_request_tool for file: {target}")
        
        # Use Claude to generate the specific patch
        system_prompt = """You are an expert code modification agent. Your task is to generate precise code patches based on implementation requirements.

You have access to AST-based patching tools that can make surgical code modifications. Generate a patch specification that can be executed by these tools.

The patch should be:
1. Precise and focused on the target file
2. Syntactically correct
3. Minimally invasive
4. Well-documented with clear intent

Respond with a JSON object containing the patch specification."""

        user_prompt = f"""
TARGET FILE: {target}
IMPLEMENTATION DETAILS: {details}
CODEBASE PATH: {codebase_path}

Please generate a patch specification for this file modification.

Response format:
{{
    "patch_type": "add_function|modify_function|add_class|modify_class|add_import|etc.",
    "target_location": "specific location in file",
    "patch_content": "the actual code to add/modify",
    "description": "what this patch does",
    "validation_hints": ["how to verify the patch worked"]
}}
"""
        
        try:
            print("🧠 Generating patch specification with Claude...")
            patch_response = call_llm(
                developer_prompt=system_prompt,
                user_prompt=user_prompt,
                reasoning_effort="high"
            )
            
            # Parse patch specification
            import json
            try:
                patch_spec = json.loads(patch_response)
                print(f"📋 Patch specification: {patch_spec.get('description', 'No description')}")
            except json.JSONDecodeError:
                # Fallback patch specification
                patch_spec = {
                    "patch_type": "modify_file",
                    "target_location": "end_of_file",
                    "patch_content": f"# {details}",
                    "description": f"Apply changes to {target}",
                    "validation_hints": ["File compiles successfully"]
                }
                print("⚠️ Using fallback patch specification")
            
            # Execute the patch using the AST patch tool
            print(f"🔧 Executing AST tool: execute_patch_request_tool.ainvoke()")
            patch_tool = self.tool_registry.ast_tools.get('execute_patch')
            if patch_tool:
                print(f"✅ Found execute_patch tool, invoking for file: '{target}'")
                
                patch_result = await patch_tool.ainvoke({
                    "file_path": target,
                    "patch_request": details,
                    "codebase_path": codebase_path
                })
                
                print(f"📊 Patch result type: {type(patch_result)}")
                print(f"📊 Patch result: {patch_result}")
                
                if isinstance(patch_result, dict) and patch_result.get("success"):
                    changes = patch_result.get("changes", [])
                    print(f"✅ Patch applied successfully")
                    return StepResult(
                        step_number=0,
                        success=True,
                        action_taken="execute_patch",
                        target_file=target,
                        changes_made=changes if isinstance(changes, list) else [str(changes)],
                        error_message=None
                    )
                else:
                    error_msg = patch_result.get("error", "Patch execution failed") if isinstance(patch_result, dict) else "Invalid patch result"
                    print(f"❌ Patch failed: {error_msg}")
                    return StepResult(
                        step_number=0,
                        success=False,
                        action_taken="execute_patch",
                        target_file=target,
                        changes_made=[],
                        error_message=error_msg
                    )
            else:
                print("❌ execute_patch tool not found in registry")
                print(f"Available tools: {list(self.tool_registry.ast_tools.keys())}")
                return StepResult(
                    step_number=0,
                    success=False,
                    action_taken="execute_patch",
                    target_file=target,
                    changes_made=[],
                    error_message="execute_patch tool not available"
                )
                
        except Exception as e:
            print(f"❌ Patch generation/execution failed: {str(e)}")
            return StepResult(
                step_number=0,
                success=False,
                action_taken="execute_patch",
                target_file=target,
                changes_made=[],
                error_message=f"Patch generation/execution failed: {str(e)}"
            )
    
    async def _execute_create_file(
        self, 
        target: str, 
        details: str, 
        codebase_path: Optional[str],
        context: Dict[str, Any]
    ) -> StepResult:
        """Execute create_file action using AST create_file tool"""
        
        print(f"🔧 Using AST tool: create_file_tool for file: {target}")
        
        # Use Claude to generate file content based on the details
        system_prompt = """You are an expert code generation agent. Your task is to create complete, well-structured code files based on specifications.

Generate clean, production-ready code that:
1. Follows best practices and conventions
2. Includes proper imports and dependencies
3. Has appropriate documentation
4. Is syntactically correct and ready to run
5. STRICTLY follows the implementation details provided

Respond with ONLY the complete file content, no additional text or formatting."""

        user_prompt = f"""
FILE TO CREATE: {target}
IMPLEMENTATION DETAILS: {details}
CODEBASE PATH: {codebase_path}

Please generate the complete content for this new file based strictly on the implementation details provided.
"""
        
        try:
            print("🧠 Generating file content with Claude...")
            file_content = call_llm(
                developer_prompt=system_prompt,
                user_prompt=user_prompt,
                reasoning_effort="medium"
            )
            
            # Use the proper AST create_file tool
            print(f"🔧 Executing AST tool: create_file_tool.ainvoke()")
            create_file_tool = self.tool_registry.ast_tools.get('create_file')
            if create_file_tool:
                print(f"✅ Found create_file tool, invoking for file: '{target}'")
                
                # Determine full file path
                if codebase_path and not os.path.isabs(target):
                    file_path = os.path.join(codebase_path, target)
                else:
                    file_path = target
                
                create_result = await create_file_tool.ainvoke({
                    "file_path": file_path,
                    "new_code": file_content
                })
                
                print(f"📊 Create result type: {type(create_result)}")
                print(f"📊 Create result: {create_result}")
                
                if isinstance(create_result, dict) and create_result.get("success"):
                    print(f"✅ File created successfully with AST tool")
                    return StepResult(
                        step_number=0,
                        success=True,
                        action_taken="create_file",
                        target_file=target,
                        changes_made=[f"Created file {target} with AST tool (includes HopTree update and indexing)"],
                        error_message=None
                    )
                else:
                    error_msg = create_result.get("error", "File creation failed") if isinstance(create_result, dict) else "Invalid create result"
                    print(f"❌ File creation failed: {error_msg}")
                    return StepResult(
                        step_number=0,
                        success=False,
                        action_taken="create_file",
                        target_file=target,
                        changes_made=[],
                        error_message=error_msg
                    )
            else:
                print("❌ create_file tool not found in registry")
                print(f"Available tools: {list(self.tool_registry.ast_tools.keys())}")
                return StepResult(
                    step_number=0,
                    success=False,
                    action_taken="create_file",
                    target_file=target,
                    changes_made=[],
                    error_message="create_file tool not available"
                )
                
        except Exception as e:
            print(f"❌ File creation failed: {str(e)}")
            return StepResult(
                step_number=0,
                success=False,
                action_taken="create_file",
                target_file=target,
                changes_made=[],
                error_message=f"File creation failed: {str(e)}"
            )
    
    async def _execute_delete_file(
        self, 
        target: str, 
        details: str, 
        codebase_path: Optional[str],
        context: Dict[str, Any]
    ) -> StepResult:
        """Execute delete_file action using AST delete_file tool"""
        
        print(f"🔧 Using AST tool: delete_file_tool for file: {target}")
        
        try:
            # Use the proper AST delete_file tool
            print(f"🔧 Executing AST tool: delete_file_tool.ainvoke()")
            delete_file_tool = self.tool_registry.ast_tools.get('delete_file')
            if delete_file_tool:
                print(f"✅ Found delete_file tool, invoking for file: '{target}'")
                
                # Determine full file path
                if codebase_path and not os.path.isabs(target):
                    file_path = os.path.join(codebase_path, target)
                else:
                    file_path = target
                
                delete_result = await delete_file_tool.ainvoke({
                    "file_path": file_path
                })
                
                print(f"📊 Delete result type: {type(delete_result)}")
                print(f"📊 Delete result: {delete_result}")
                
                if isinstance(delete_result, dict) and delete_result.get("success"):
                    print(f"✅ File deleted successfully with AST tool")
                    return StepResult(
                        step_number=0,
                        success=True,
                        action_taken="delete_file",
                        target_file=target,
                        changes_made=[f"Deleted file {target} with AST tool (includes HopTree cleanup and index removal)"],
                        error_message=None
                    )
                else:
                    error_msg = delete_result.get("error", "File deletion failed") if isinstance(delete_result, dict) else "Invalid delete result"
                    print(f"❌ File deletion failed: {error_msg}")
                    return StepResult(
                        step_number=0,
                        success=False,
                        action_taken="delete_file",
                        target_file=target,
                        changes_made=[],
                        error_message=error_msg
                    )
            else:
                print("❌ delete_file tool not found in registry")
                print(f"Available tools: {list(self.tool_registry.ast_tools.keys())}")
                return StepResult(
                    step_number=0,
                    success=False,
                    action_taken="delete_file",
                    target_file=target,
                    changes_made=[],
                    error_message="delete_file tool not available"
                )
                
        except Exception as e:
            print(f"❌ File deletion failed: {str(e)}")
            return StepResult(
                step_number=0,
                success=False,
                action_taken="delete_file",
                target_file=target,
                changes_made=[],
                error_message=f"File deletion failed: {str(e)}"
            ) 