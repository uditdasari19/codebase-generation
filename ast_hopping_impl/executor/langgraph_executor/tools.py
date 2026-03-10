"""
Tool registry and wrapper functions for the LangGraph executor.

This module provides access to existing tools with enhanced parallel execution capabilities.
"""

import asyncio
from typing import List, Dict, Any, Optional
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import sys
import os

# Handle both relative and absolute imports for AST hopping tools
try:
    # Try absolute imports first (normal case)
    from ast_hopping_impl.executor.tools.get_handle import get_handle_tool
    from ast_hopping_impl.executor.tools.search_handle import search_handle_tool
    from ast_hopping_impl.executor.tools.execute_patch_request import execute_patch_request_tool
    from ast_hopping_impl.executor.tools.analyze_change_success import analyze_change_success_tool
    from ast_hopping_impl.executor.tools.create_file import create_file_tool
    from ast_hopping_impl.executor.tools.delete_file import delete_file_tool
except ImportError:
    # If running directly, add the workspace root to Python path
    workspace_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
    if workspace_root not in sys.path:
        sys.path.insert(0, workspace_root)
    try:
        from ast_hopping_impl.executor.tools.get_handle import get_handle_tool
        from ast_hopping_impl.executor.tools.search_handle import search_handle_tool
        from ast_hopping_impl.executor.tools.execute_patch_request import execute_patch_request_tool
        from ast_hopping_impl.executor.tools.analyze_change_success import analyze_change_success_tool
        from ast_hopping_impl.executor.tools.create_file import create_file_tool
        from ast_hopping_impl.executor.tools.delete_file import delete_file_tool
    except ImportError:
        # Create dummy tools if still can't import
        print("⚠️ Warning: Could not import AST hopping tools, creating dummy tools")
        
        class DummyTool:
            async def ainvoke(self, *args, **kwargs):
                return {"success": False, "error": "Tool not available - AST hopping tools not found"}
        
        get_handle_tool = DummyTool()
        search_handle_tool = DummyTool()
        execute_patch_request_tool = DummyTool()
        analyze_change_success_tool = DummyTool()
        create_file_tool = DummyTool()
        delete_file_tool = DummyTool()

# Handle imports for other utilities
try:
    # Import existing functions for codebase analysis
    from cbimport import importcb
    from utils.cbdbg.editing import pick_files_to_edit
    from utils.cbdbg.structuring import generate_codebase_structure_brief
except ImportError:
    print("⚠️ Warning: Could not import codebase analysis utilities")
    def importcb(*args, **kwargs):
        return {"dag": {}, "structure": {}}
    def pick_files_to_edit(*args, **kwargs):
        return {"files": [], "reasoning": "Utility not available"}
    def generate_codebase_structure_brief(*args, **kwargs):
        return "Structure analysis not available"

try:
    # Import hoptree and ingestion utilities
    from ast_hopping_impl.hoptree_utils.build_hoptree import build_hoptree_from_directory
    import ast_hopping_impl.globals.hoptree as hoptree_globals
    from ast_hopping_impl.globals.context import set_current_repo_id
    from ast_hopping_impl.semantic.ingest_handles import ingest_all_handles
    from ast_hopping_impl.semantic.index_utils import safe_clear_index
except ImportError:
    print("⚠️ Warning: Could not import hoptree utilities")
    def build_hoptree_from_directory(*args, **kwargs):
        class DummyHoptree:
            handles = []
        return DummyHoptree()
    
    class hoptree_globals:
        @staticmethod
        def set_hoptree(*args, **kwargs):
            pass
    
    def set_current_repo_id(*args, **kwargs):
        pass
    
    async def ingest_all_handles(*args, **kwargs):
        pass
    
    def clear_index(*args, **kwargs):
        # Use the safe version that handles Pinecone API timeouts
        return safe_clear_index(*args, **kwargs)

try:
    # Import LLM for AI-powered query generation
    from models import call_llm
except ImportError:
    print("⚠️ Warning: Could not import models")
    def call_llm(*args, **kwargs):
        return "Model not available"

# Global initialization state to prevent re-ingestion during replanning
_GLOBAL_HOPTREE_STATE = {
    "initialized": False,
    "current_codebase_path": None,
    "initialization_lock": None
}

class ToolRegistry:
    """Registry for all tools used in the LangGraph executor"""
    
    def __init__(self):
        self.ast_tools = {
            'get_handle': get_handle_tool,
            'search_handle': search_handle_tool,
            'execute_patch': execute_patch_request_tool,
            'analyze_changes': analyze_change_success_tool,
            'create_file': create_file_tool,
            'delete_file': delete_file_tool
        }
        # Use global state instead of instance state
        global _GLOBAL_HOPTREE_STATE
        if _GLOBAL_HOPTREE_STATE["initialization_lock"] is None:
            _GLOBAL_HOPTREE_STATE["initialization_lock"] = asyncio.Lock()
    
    def _get_flag_file(self, repo_path: str) -> str:
        """Get flag file path for ingestion tracking"""
        repo_name = os.path.basename(os.path.normpath(repo_path))
        return f".ingestion_done_{repo_name}"
    
    def _should_skip_ingestion(self, repo_path: str) -> bool:
        """Check if ingestion should be skipped for this repo"""
        flag_file = self._get_flag_file(repo_path)
        return False
    
    def _mark_ingestion_complete(self, repo_path: str):
        """Mark ingestion as complete for this repo"""
        flag_file = self._get_flag_file(repo_path)
        with open(flag_file, "w") as f:
            f.write("done")
    
    async def _ensure_hoptree_ready(self, codebase_path: str) -> bool:
        """Ensure hoptree is built and handles are ingested - ONLY ONCE per session"""
        if not codebase_path:
            print("⚠️ No codebase path provided - search tools may not work properly")
            return False
        
        if not os.path.exists(codebase_path):
            print(f"⚠️ Codebase path does not exist: {codebase_path}")
            return False
        
        global _GLOBAL_HOPTREE_STATE
        
        # Use global lock to prevent concurrent initialization across ALL instances
        async with _GLOBAL_HOPTREE_STATE["initialization_lock"]:
            # Check if already initialized globally for this codebase
            if (_GLOBAL_HOPTREE_STATE["initialized"] and 
                _GLOBAL_HOPTREE_STATE["current_codebase_path"] == codebase_path):
                print(f"✅ HopTree already initialized globally for: {codebase_path}")
                return True
        
            try:
                print(f"🚀 Initializing HopTree ONCE for session: {codebase_path}")
                
                # 1. Set current repo ID using the basename approach
                current_repo_id = os.path.basename(os.path.normpath(codebase_path))
                set_current_repo_id(current_repo_id)
                print(f"🔧 Set current repo ID: {current_repo_id}")
                
                # 2. Build HopTree from directory
                print(f"🌳 Building HopTree from: {codebase_path}")
                hoptree = build_hoptree_from_directory(codebase_path)
                hoptree_globals.set_hoptree(hoptree)
                print(f"✅ HopTree built and set in globals ({len(hoptree.handles)} handles)")
                
                # 3. Ingest handles into vector database if not already done
                if self._should_skip_ingestion(codebase_path):
                    print(f"ℹ️ Skipping ingestion (already done for {codebase_path})")
                else:
                    print(f"📥 Ingesting handles into vector database...")
                    await ingest_all_handles(current_repo_id=current_repo_id)
                    self._mark_ingestion_complete(codebase_path)
                    print("✅ Handle ingestion completed")
                
                # Mark as initialized globally
                _GLOBAL_HOPTREE_STATE["initialized"] = True
                _GLOBAL_HOPTREE_STATE["current_codebase_path"] = codebase_path
                print("🎯 Global HopTree state marked as initialized - no re-ingestion needed for replanning")
                return True
                
            except Exception as e:
                print(f"❌ Failed to initialize hoptree: {e}")
                return False
    
    async def analyze_codebase(self, codebase_path: str) -> Dict[str, Any]:
        """
        Analyze codebase using DAG intelligence.
        Uses centralized hoptree initialization.
        """
        try:
            print(f"🔍 Starting codebase analysis for: {codebase_path}")
            
            # Ensure hoptree is ready before proceeding (centralized initialization)
            hoptree_ready = await self._ensure_hoptree_ready(codebase_path)
            if not hoptree_ready:
                return {
                    "success": False,
                    "dag": {},
                    "structure": {},
                    "file_count": 0,
                    "analysis_complete": False,
                    "error": "Failed to initialize hoptree for search functionality"
                }
            
            print(f"🔍 Running DAG analysis using cbimport...")
            
            # Run cbimport for DAG analysis (separate from hoptree initialization)
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None, 
                lambda: importcb(source=codebase_path, decisive_mode=True)
            )
            
            dag = result.get("dag", {})
            structure = result.get("structure", {})
            
            return {
                "success": True,
                "dag": dag,
                "structure": structure,
                "file_count": len(dag),
                "analysis_complete": True,
                "error": None
            }
            
        except Exception as e:
            print(f"⚠️ Codebase analysis failed: {e}")
            return {
                "success": False,
                "dag": {},
                "structure": {},
                "file_count": 0,
                "analysis_complete": False,
                "error": str(e)
            }
    
    async def analyze_code_fragments(
        self, 
        instruction: str,
        max_fragments: int = 20,
        codebase_path: str = None
    ) -> Dict[str, Any]:
        """
        Analyze relevant code fragments using search and get handle tools.
        Uses centralized hoptree initialization to avoid conflicts.
        """
        try:
            print(f"🔍 Analyzing code fragments for: {instruction[:50]}...")
            
            # If codebase_path is provided, ensure hoptree is ready (centralized)
            if codebase_path:
                hoptree_ready = await self._ensure_hoptree_ready(codebase_path)
                if not hoptree_ready:
                    return {
                        "success": False,
                        "fragments": {},
                        "search_results": {},
                        "summary": "Could not initialize hoptree for code fragment analysis",
                        "error": "Hoptree initialization failed"
                    }
            elif not _GLOBAL_HOPTREE_STATE["initialized"]:
                print("⚠️ No hoptree available - code fragment analysis may be limited")
                return {
                    "success": False,
                    "fragments": {},
                    "search_results": {},
                    "summary": "No hoptree available for search functionality",
                    "error": "No codebase path provided and hoptree not initialized"
                }
            
            # Generate intelligent search queries based on instruction
            search_queries = self._generate_search_queries(instruction)
            
            # Search for relevant handles in parallel
            print(f"🔎 Searching with {len(search_queries)} queries...")
            search_results = await self.search_handles_parallel(search_queries, top_k=5)
            
            # Collect unique handle IDs (limit to avoid too much data)
            all_handle_ids = set()
            for handles in search_results.values():
                all_handle_ids.update(handles[:3])  # Top 3 from each query
                if len(all_handle_ids) >= max_fragments:
                    break
            
            handle_ids_list = list(all_handle_ids)[:max_fragments]
            
            if not handle_ids_list:
                return {
                    "success": False,
                    "fragments": {},
                    "search_results": search_results,
                    "summary": "No relevant code fragments found",
                    "error": "No handles found from search queries"
                }
            
            print(f"📖 Getting detailed info for {len(handle_ids_list)} code fragments...")
            
            # Get detailed handle information in parallel
            handle_info = await self.get_handles_parallel(handle_ids_list)
            
            print("here is the handle info: ", handle_info)
            
            # Process and summarize the code fragments
            fragments_summary = self._summarize_code_fragments(handle_info, instruction)
            
            return {
                "success": True,
                "fragments": handle_info,
                "search_results": search_results,
                "summary": fragments_summary,
                "fragment_count": len(handle_info),
                "error": None
            }
            
        except Exception as e:
            print(f"⚠️ Code fragment analysis failed: {e}")
            return {
                "success": False,
                "fragments": {},
                "search_results": {},
                "summary": f"Analysis failed: {str(e)}",
                "error": str(e)
            }
    
    def _generate_search_queries(self, instruction: str) -> List[str]:
        """
        Generate intelligent search queries using AI based on the user instruction.
        """
        try:
            system_prompt = """You are an expert code search query generator. Your task is to analyze a user's code modification request and generate optimal search queries to find relevant code elements.

Generate 5-8 diverse search queries that would help find:
1. Specific functions, classes, or variables mentioned or implied
2. Code patterns related to the request
3. Related functionality that might need modification
4. Dependencies and imports
5. Configuration or setup code
6. Test code if relevant
7. Error handling patterns if relevant

Make queries specific and technical, using programming terminology that would match actual code."""

            user_prompt = f"""
USER INSTRUCTION: {instruction}

Please generate 5-8 search queries that would help find relevant code for this request. Consider:
- What specific code elements need to be found?
- What programming patterns are involved?
- What related functionality might exist?
- What dependencies might be needed?

Respond with a JSON array of strings, each being a search query:
["query1", "query2", "query3", ...]

Focus on queries that would match actual code content, function names, class names, variable names, comments, etc.
"""

            try:
                result = call_llm(
                    developer_prompt=system_prompt,
                    user_prompt=user_prompt,
                    reasoning_effort="medium"
                )
                
                # Parse the JSON response
                import json
                queries = json.loads(result)
                
                if isinstance(queries, list) and len(queries) > 0:
                    print(f"🤖 Generated {len(queries)} AI-powered search queries")
                    print("📝 AI-Generated Search Queries:")
                    for i, query in enumerate(queries[:10], 1):
                        print(f"   {i}. {query}")
                    print()
                    return queries[:10]  # Limit to 10 queries max
                else:
                    print("⚠️ AI query generation returned invalid format, using fallback")
                    return self._fallback_query_generation(instruction)
                    
            except json.JSONDecodeError:
                print("⚠️ AI query generation failed to parse JSON, using fallback")
                return self._fallback_query_generation(instruction)
                
        except Exception as e:
            print(f"⚠️ AI query generation failed: {e}, using fallback")
            return self._fallback_query_generation(instruction)
    
    def _fallback_query_generation(self, instruction: str) -> List[str]:
        """
        Fallback query generation using keyword extraction.
        """
        # Extract key terms and concepts from instruction
        instruction_lower = instruction.lower()
        
        queries = []
        
        # Add the original instruction
        queries.append(instruction)
        
        # Extract potential function/class/variable names
        words = instruction.split()
        for word in words:
            if len(word) > 3 and word.isalnum():
                queries.append(word)
        
        # Common programming patterns
        if any(keyword in instruction_lower for keyword in ['function', 'method', 'def']):
            queries.append("function definition")
            queries.append("method")
        
        if any(keyword in instruction_lower for keyword in ['class', 'object', 'instance']):
            queries.append("class definition")
            queries.append("class")
        
        if any(keyword in instruction_lower for keyword in ['variable', 'var', 'attribute']):
            queries.append("variable")
            queries.append("attribute")
        
        if any(keyword in instruction_lower for keyword in ['import', 'module', 'package']):
            queries.append("import")
            queries.append("module")
        
        if any(keyword in instruction_lower for keyword in ['error', 'exception', 'try', 'catch']):
            queries.append("error handling")
            queries.append("exception")
        
        if any(keyword in instruction_lower for keyword in ['test', 'testing', 'unittest']):
            queries.append("test")
            queries.append("testing")
        
        if any(keyword in instruction_lower for keyword in ['config', 'settings', 'configuration']):
            queries.append("configuration")
            queries.append("settings")
        
        # API and web related
        if any(keyword in instruction_lower for keyword in ['api', 'endpoint', 'route', 'request']):
            queries.append("api")
            queries.append("endpoint")
            queries.append("request")
        
        # Database related
        if any(keyword in instruction_lower for keyword in ['database', 'db', 'query', 'sql']):
            queries.append("database")
            queries.append("query")
        
        # Remove duplicates and limit
        unique_queries = list(dict.fromkeys(queries))
        print(f"🔄 Using fallback query generation ({len(unique_queries[:8])} queries):")
        print("📝 Fallback Search Queries:")
        for i, query in enumerate(unique_queries[:8], 1):
            print(f"   {i}. {query}")
        print()
        return unique_queries[:8]  # Limit to 8 queries for fallback
    
    def _summarize_code_fragments(
        self, 
        handle_info: Dict[str, Dict[str, Any]], 
        instruction: str
    ) -> str:
        """
        Create a summary of the analyzed code fragments.
        """
        if not handle_info:
            return "No code fragments found"
        
        summary_parts = []
        summary_parts.append(f"📊 ANALYZED {len(handle_info)} CODE FRAGMENTS")
        summary_parts.append("")
        
        # Categorize fragments
        functions = []
        classes = []
        variables = []
        imports = []
        others = []
        
        for handle_id, info in handle_info.items():
            fragment_type = info.get('type', 'unknown')
            name = info.get('name', handle_id)
            file_path = info.get('file_path', 'unknown')
            
            fragment_summary = f"- {name} ({fragment_type}) in {file_path}"
            
            if 'function' in fragment_type.lower() or 'method' in fragment_type.lower():
                functions.append(fragment_summary)
            elif 'class' in fragment_type.lower():
                classes.append(fragment_summary)
            elif 'variable' in fragment_type.lower() or 'attribute' in fragment_type.lower():
                variables.append(fragment_summary)
            elif 'import' in fragment_type.lower():
                imports.append(fragment_summary)
            else:
                others.append(fragment_summary)
        
        # Add categorized summaries
        if functions:
            summary_parts.append("🔧 FUNCTIONS/METHODS:")
            summary_parts.extend(functions[:5])  # Top 5
            if len(functions) > 5:
                summary_parts.append(f"... and {len(functions) - 5} more")
            summary_parts.append("")
        
        if classes:
            summary_parts.append("🏗️ CLASSES:")
            summary_parts.extend(classes[:3])  # Top 3
            if len(classes) > 3:
                summary_parts.append(f"... and {len(classes) - 3} more")
            summary_parts.append("")
        
        if variables:
            summary_parts.append("📝 VARIABLES/ATTRIBUTES:")
            summary_parts.extend(variables[:3])  # Top 3
            if len(variables) > 3:
                summary_parts.append(f"... and {len(variables) - 3} more")
            summary_parts.append("")
        
        if imports:
            summary_parts.append("📦 IMPORTS:")
            summary_parts.extend(imports[:3])  # Top 3
            summary_parts.append("")
        
        if others:
            summary_parts.append("🔍 OTHER ELEMENTS:")
            summary_parts.extend(others[:3])  # Top 3
            summary_parts.append("")
        
        summary_parts.append("💡 These fragments provide context for understanding the codebase structure and implementing the requested changes.")
        
        return "\n".join(summary_parts)
    
    async def generate_structure_brief(self, structure: Dict[str, Any]) -> str:
        """
        Generate codebase structure brief.
        Uses existing structuring function.
        """
        try:
            loop = asyncio.get_event_loop()
            brief = await loop.run_in_executor(
                None,
                lambda: generate_codebase_structure_brief(structure)
            )
            return brief
        except Exception as e:
            return f"Could not generate structure brief: {e}"
    
    async def select_relevant_files(
        self, 
        structure: Dict[str, Any], 
        instruction: str
    ) -> Dict[str, Any]:
        """
        Select relevant files using editcb-style intelligence.
        Uses existing pick_files_to_edit function.
        """
        try:
            loop = asyncio.get_event_loop()
            files_and_deps = await loop.run_in_executor(
                None,
                lambda: pick_files_to_edit(
                    codebase_structure=structure,
                    user_edit_prompt=instruction
                )
            )
            
            return {
                "success": True,
                "files": files_and_deps.get('files', []),
                "dependencies": files_and_deps.get('dependencies', {}),
                "reasoning": "Files selected based on semantic analysis and dependency mapping"
            }
            
        except Exception as e:
            return {
                "success": False,
                "files": [],
                "dependencies": {},
                "reasoning": f"File selection failed: {e}"
            }
    
    async def search_handles_parallel(
        self, 
        queries: List[str], 
        top_k: int = 10
    ) -> Dict[str, List[str]]:
        """
        Search for handles in parallel for multiple queries.
        """
        async def search_single(query: str) -> tuple[str, List[str]]:
            try:
                # Use the existing search_handle_tool with proper async call
                result = await search_handle_tool.ainvoke({"query": query, "top_k": top_k})
                return query, result if isinstance(result, list) else []
            except Exception as e:
                print(f"Search failed for query '{query}': {e}")
                return query, []
        
        # Execute searches in parallel
        tasks = [search_single(query) for query in queries]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        search_results = {}
        for result in results:
            if isinstance(result, Exception):
                print(f"Search task failed: {result}")
                continue
            query, handles = result
            search_results[query] = handles
        
        return search_results
    
    async def get_handles_parallel(
        self, 
        handle_ids: List[str]
    ) -> Dict[str, Dict[str, Any]]:
        """
        Get handle information in parallel for multiple handles.
        """
        async def get_single(handle_id: str) -> tuple[str, Dict[str, Any]]:
            try:
                result = await get_handle_tool.ainvoke({"handle_id": handle_id})
                return handle_id, result if isinstance(result, dict) else {}
            except Exception as e:
                print(f"Get handle failed for '{handle_id}': {e}")
                return handle_id, {}
        
        # Execute gets in parallel
        tasks = [get_single(handle_id) for handle_id in handle_ids]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        handle_info = {}
        for result in results:
            if isinstance(result, Exception):
                print(f"Get handle task failed: {result}")
                continue
            handle_id, info = result
            handle_info[handle_id] = info
        
        return handle_info
    
    async def analyze_codebase_parallel(
        self, 
        codebase_path: str, 
        instruction: str
    ) -> Dict[str, Any]:
        """
        Perform comprehensive codebase analysis including DAG structure and code fragments.
        Uses centralized initialization to avoid conflicts.
        """
        print("🚀 Starting comprehensive codebase analysis...")
        
        # First, ensure hoptree is ready ONCE for both analyses
        print("🔧 Ensuring hoptree initialization...")
        hoptree_ready = await self._ensure_hoptree_ready(codebase_path)
        
        if not hoptree_ready:
            return {
                "success": False,
                "dag": {},
                "structure": {},
                "file_count": 0,
                "analysis_complete": False,
                "code_fragments": {
                    "success": False,
                    "error": "Hoptree initialization failed"
                },
                "structure_brief": "Analysis failed - hoptree not ready",
                "file_selection": {"success": False, "reasoning": "Hoptree initialization required"}
            }
        
        # Now both analyses can run in parallel since hoptree is ready
        print("📊 Starting parallel DAG and fragment analysis...")
        
        # Task 1: Analyze codebase structure (hoptree already ready)
        dag_analysis_task = asyncio.create_task(
            self.analyze_codebase(codebase_path)
        )
        
        # Task 2: Analyze code fragments (hoptree already ready)
        fragment_analysis_task = asyncio.create_task(
            self.analyze_code_fragments(instruction, codebase_path=codebase_path)
        )
        
        # Wait for both analyses to complete
        dag_result, fragment_result = await asyncio.gather(
            dag_analysis_task, 
            fragment_analysis_task
        )
        
        if not dag_result["success"]:
            # If DAG analysis failed, return with fragment analysis only
            return {
                **dag_result,
                "code_fragments": fragment_result,
                "structure_brief": "DAG analysis failed",
                "file_selection": {"success": False, "reasoning": "DAG analysis required for file selection"}
            }
        
        structure = dag_result["structure"]
        
        # Task 3 & 4: Generate structure brief and select files in parallel
        print("📋 Generating structure brief and selecting files...")
        brief_task = asyncio.create_task(
            self.generate_structure_brief(structure)
        )
        
        selection_task = asyncio.create_task(
            self.select_relevant_files(structure, instruction)
        )
        
        # Wait for both to complete
        structure_brief, file_selection = await asyncio.gather(
            brief_task, selection_task
        )
        
        print("✅ Comprehensive analysis complete!")
        
        return {
            **dag_result,
            "code_fragments": fragment_result,
            "structure_brief": structure_brief,
            "file_selection": file_selection
        }

# Global tool registry instance
tool_registry = ToolRegistry()

# Enhanced convenience functions
async def analyze_codebase_with_intelligence(
    codebase_path: str, 
    instruction: str
) -> Dict[str, Any]:
    """Analyze codebase with full intelligence including code fragments"""
    return await tool_registry.analyze_codebase_parallel(codebase_path, instruction)

async def analyze_code_fragments_only(
    instruction: str,
    max_fragments: int = 20,
    codebase_path: str = None
) -> Dict[str, Any]:
    """Analyze only code fragments without DAG analysis"""
    return await tool_registry.analyze_code_fragments(instruction, max_fragments, codebase_path)

async def search_and_get_handles(
    search_queries: List[str], 
    top_k: int = 10
) -> Dict[str, Any]:
    """Search for handles and get their information in parallel"""
    
    # First, search for handles
    search_results = await tool_registry.search_handles_parallel(search_queries, top_k)
    
    # Collect all unique handle IDs
    all_handle_ids = set()
    for handles in search_results.values():
        all_handle_ids.update(handles)
    
    # Get handle information in parallel
    handle_info = await tool_registry.get_handles_parallel(list(all_handle_ids))
    
    return {
        "search_results": search_results,
        "handle_info": handle_info,
        "total_handles_found": len(all_handle_ids)
    } 