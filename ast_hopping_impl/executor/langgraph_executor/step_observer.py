"""
Independent Step Observer Agent for Plan Execution Validation.

This module implements an independent agent that validates step executions by directly
reading files and using LLM analysis to judge if intended changes were correctly made.
"""

import os
import json
import asyncio
from typing import Dict, Any, List, Optional, Union
from datetime import datetime
from pathlib import Path

# Handle both relative and absolute imports
try:
    # Try relative imports first (when run as module)
    from .states import StepResult, ValidationResult
except ImportError:
    # Fallback to absolute imports (when run directly)
    try:
        from states import StepResult, ValidationResult
    except ImportError:
        # If still failing, try adding current directory to path
        import sys
        sys.path.append(os.path.dirname(os.path.abspath(__file__)))
        from states import StepResult, ValidationResult

# Import call_llm from the root models.py
try:
    from models import call_llm
except ImportError:
    # Add the root directory to path for models import
    import sys
    current_dir = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.join(current_dir, "..", "..", "..")  # Go up 3 levels to reach root
    root_dir = os.path.abspath(root_dir)
    if root_dir not in sys.path:
        sys.path.insert(0, root_dir)
    try:
        from models import call_llm
    except ImportError as e:
        print(f"⚠️ Could not import call_llm from models: {e}")
        # Create a placeholder function
        def call_llm(developer_prompt: str, user_prompt: str, reasoning_effort: str = "high", model: str = "o3") -> str:
            return "LLM call not available"

def read_file_tool(file_path: str, codebase_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Tool for reading file contents for validation purposes.
    
    Args:
        file_path: Path to the file to read
        codebase_path: Base path for resolving relative paths
        
    Returns:
        Dict with success status, content, and metadata
    """
    try:
        # Resolve the full path
        if codebase_path and not os.path.isabs(file_path):
            full_path = os.path.join(codebase_path, file_path)
        else:
            full_path = file_path
        
        # Check if file exists
        if not os.path.exists(full_path):
            return {
                "success": False,
                "error": f"File does not exist: {full_path}",
                "file_path": file_path,
                "exists": False
            }
        
        # Check if it's actually a file
        if not os.path.isfile(full_path):
            return {
                "success": False,
                "error": f"Path is not a file: {full_path}",
                "file_path": file_path,
                "exists": True,
                "is_file": False
            }
        
        # Read file content
        try:
            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()
        except UnicodeDecodeError:
            # Try reading as binary if UTF-8 fails
            with open(full_path, 'rb') as f:
                content = f.read()
                content = f"<binary file: {len(content)} bytes>"
        
        # Get file metadata
        file_stats = os.stat(full_path)
        
        return {
            "success": True,
            "content": content,
            "file_path": file_path,
            "full_path": full_path,
            "exists": True,
            "is_file": True,
            "size_bytes": file_stats.st_size,
            "line_count": content.count('\n') if isinstance(content, str) else 0,
            "modified_time": datetime.fromtimestamp(file_stats.st_mtime).isoformat(),
            "is_empty": len(content.strip()) == 0 if isinstance(content, str) else False
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": f"Failed to read file {file_path}: {str(e)}",
            "file_path": file_path,
            "exists": None
        }

def list_directory_tool(dir_path: str, codebase_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Tool for listing directory contents for validation purposes.
    
    Args:
        dir_path: Path to the directory to list
        codebase_path: Base path for resolving relative paths
        
    Returns:
        Dict with success status and directory contents
    """
    try:
        # Resolve the full path
        if codebase_path and not os.path.isabs(dir_path):
            full_path = os.path.join(codebase_path, dir_path)
        else:
            full_path = dir_path
        
        # Check if directory exists
        if not os.path.exists(full_path):
            return {
                "success": False,
                "error": f"Directory does not exist: {full_path}",
                "dir_path": dir_path,
                "exists": False
            }
        
        # Check if it's actually a directory
        if not os.path.isdir(full_path):
            return {
                "success": False,
                "error": f"Path is not a directory: {full_path}",
                "dir_path": dir_path,
                "exists": True,
                "is_directory": False
            }
        
        # List directory contents
        contents = []
        for item in os.listdir(full_path):
            item_path = os.path.join(full_path, item)
            item_info = {
                "name": item,
                "is_file": os.path.isfile(item_path),
                "is_directory": os.path.isdir(item_path),
                "size": os.path.getsize(item_path) if os.path.isfile(item_path) else None
            }
            contents.append(item_info)
        
        return {
            "success": True,
            "dir_path": dir_path,
            "full_path": full_path,
            "exists": True,
            "is_directory": True,
            "contents": contents,
            "file_count": sum(1 for item in contents if item["is_file"]),
            "directory_count": sum(1 for item in contents if item["is_directory"])
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": f"Failed to list directory {dir_path}: {str(e)}",
            "dir_path": dir_path,
            "exists": None
        }

def search_in_file_tool(file_path: str, search_patterns: List[str], codebase_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Tool for searching specific patterns in a file for validation purposes.
    
    Args:
        file_path: Path to the file to search in
        search_patterns: List of patterns/strings to search for
        codebase_path: Base path for resolving relative paths
        
    Returns:
        Dict with search results
    """
    # First read the file
    file_result = read_file_tool(file_path, codebase_path)
    
    if not file_result["success"]:
        return {
            "success": False,
            "error": file_result["error"],
            "file_path": file_path
        }
    
    content = file_result["content"]
    if not isinstance(content, str):
        return {
            "success": False,
            "error": f"File {file_path} is not a text file",
            "file_path": file_path
        }
    
    # Search for patterns
    search_results = {}
    for pattern in search_patterns:
        lines_with_pattern = []
        lines = content.split('\n')
        
        for line_num, line in enumerate(lines, 1):
            if pattern.lower() in line.lower():
                lines_with_pattern.append({
                    "line_number": line_num,
                    "line_content": line.strip(),
                    "match_found": True
                })
        
        search_results[pattern] = {
            "found": len(lines_with_pattern) > 0,
            "occurrences": len(lines_with_pattern),
            "matches": lines_with_pattern[:5]  # Limit to first 5 matches
        }
    
    return {
        "success": True,
        "file_path": file_path,
        "search_results": search_results,
        "total_patterns": len(search_patterns),
        "patterns_found": sum(1 for result in search_results.values() if result["found"])
    }

class IndependentStepObserver:
    """
    Independent agent that validates step execution by directly reading files
    and using LLM analysis to judge if intended changes were correctly made.
    
    No dependency on step executor - purely independent validation.
    """
    
    def __init__(self):
        self.validation_tools = {
            "read_file": read_file_tool,
            "list_directory": list_directory_tool,
            "search_in_file": search_in_file_tool
        }
    
    async def validate_step_execution(
        self,
        step: Dict[str, Any],
        step_result: StepResult,
        codebase_path: Optional[str]
    ) -> ValidationResult:
        """
        Independently validate that a step execution actually achieved its intended changes
        by reading files directly and using LLM analysis to judge correctness.
        """
        
        print(f"🔍 Independent validation of Step {step_result.step_number}: {step.get('description', 'No description')}")
        
        try:
            # Step 1: Gather actual evidence from the file system
            evidence = await self._gather_validation_evidence(step, step_result, codebase_path)
            
            # Step 2: Use LLM to analyze evidence and make validation judgment
            validation_judgment = await self._analyze_validation_evidence(
                step, step_result, evidence, codebase_path
            )
            
            return ValidationResult(
                step_number=step_result.step_number,
                validated=validation_judgment["validated"],
                actual_changes=validation_judgment.get("actual_changes", []),
                expected_changes=validation_judgment.get("expected_changes", []),
                validation_message=validation_judgment["message"],
                needs_replan=validation_judgment["needs_replan"]
            )
            
        except Exception as e:
            print(f"💥 Independent validation failed: {str(e)}")
            return ValidationResult(
                step_number=step_result.step_number,
                validated=False,
                actual_changes=[],
                expected_changes=[],
                validation_message=f"Independent validation failed: {str(e)}",
                needs_replan=True
            )
    
    async def _gather_validation_evidence(
        self,
        step: Dict[str, Any],
        step_result: StepResult,
        codebase_path: Optional[str]
    ) -> Dict[str, Any]:
        """
        Gather actual evidence from the file system about what happened.
        """
        
        action = step.get("action", "").lower()
        target = step.get("target", "")
        evidence = {
            "action": action,
            "target": target,
            "target_file_info": None,
            "target_directory_info": None,
            "search_results": None,
            "related_files": []
        }
        
        # Gather evidence based on action type
        if action in ["create_file", "execute", "execute_patch", "delete_file"] and target:
            # Check target file
            evidence["target_file_info"] = read_file_tool(target, codebase_path)
            
            # If target is a directory path, also check the directory
            target_dir = os.path.dirname(target) if '/' in target or '\\' in target else '.'
            if target_dir and target_dir != '.':
                evidence["target_directory_info"] = list_directory_tool(target_dir, codebase_path)
        
        # For execution actions, try to search for specific patterns mentioned in details
        if action in ["execute", "execute_patch"] and evidence["target_file_info"]["success"]:
            # Extract search patterns from step details
            search_patterns = self._extract_search_patterns_from_step(step)
            if search_patterns:
                evidence["search_results"] = search_in_file_tool(target, search_patterns, codebase_path)
        
        # Check for related files mentioned in step details
        related_files = self._extract_related_files_from_step(step)
        for related_file in related_files:
            file_info = read_file_tool(related_file, codebase_path)
            evidence["related_files"].append({
                "file_path": related_file,
                "file_info": file_info
            })
        
        return evidence
    
    def _extract_search_patterns_from_step(self, step: Dict[str, Any]) -> List[str]:
        """
        Extract potential search patterns from step details to look for in files.
        """
        patterns = []
        details = step.get("details", "").lower()
        
        # Look for function names, class names, and other code patterns
        import re
        
        # Find function patterns: "def functionname", "function functionname", etc.
        function_matches = re.findall(r'(?:def|function|method)\s+(\w+)', details)
        patterns.extend(function_matches)
        
        # Find class patterns: "class ClassName", etc.
        class_matches = re.findall(r'class\s+(\w+)', details)
        patterns.extend(class_matches)
        
        # Find import patterns: "import modulename", "from module import", etc.
        import_matches = re.findall(r'(?:import|from)\s+(\w+)', details)
        patterns.extend(import_matches)
        
        # Find quoted strings that might be important
        quoted_matches = re.findall(r'"([^"]+)"', details)
        patterns.extend(quoted_matches)
        
        quoted_matches = re.findall(r"'([^']+)'", details)
        patterns.extend(quoted_matches)
        
        # Remove duplicates and filter out very short patterns
        patterns = list(set([p for p in patterns if len(p) > 2]))
        
        return patterns[:10]  # Limit to 10 patterns to avoid overwhelming
    
    def _extract_related_files_from_step(self, step: Dict[str, Any]) -> List[str]:
        """
        Extract paths to related files mentioned in the step.
        """
        related_files = []
        details = step.get("details", "")
        
        # Look for file paths in the details
        import re
        
        # Find patterns like: file.py, path/to/file.py, etc.
        file_patterns = re.findall(r'(\w+(?:/\w+)*\.\w+)', details)
        related_files.extend(file_patterns)
        
        # Look for specific file extensions mentioned
        extension_patterns = re.findall(r'(\w+\.(?:py|js|ts|jsx|tsx|java|cpp|c|h|json|yaml|yml|xml|html|css))', details)
        related_files.extend(extension_patterns)
        
        # Remove duplicates and the target file itself
        target = step.get("target", "")
        related_files = list(set([f for f in related_files if f != target and len(f) > 3]))
        
        return related_files[:5]  # Limit to 5 related files
    
    async def _analyze_validation_evidence(
        self,
        step: Dict[str, Any],
        step_result: StepResult,
        evidence: Dict[str, Any],
        codebase_path: Optional[str]
    ) -> Dict[str, Any]:
        """
        Use LLM to analyze the gathered evidence and make a validation judgment.
        """
        
        system_prompt = """You are an expert code validation analyst. Your job is to analyze evidence gathered from the file system and determine if a code modification step was successfully executed.

You will be given:
1. The intended step (what was supposed to happen)
2. The reported step result (what the system claimed happened)
3. Actual evidence gathered by reading files and searching content

Your task is to make an independent judgment about whether the step actually achieved its intended goal.

VALIDATION CRITERIA BY ACTION TYPE:

For "create_file" actions:
- File must exist at the target path
- File must contain meaningful content (not empty)
- Content should be relevant to what was requested

For "execute" or "execute_patch" actions:
- Target file must exist
- File should contain evidence of the requested changes
- Look for specific functions, classes, or patterns mentioned in the step details
- Content should align with the modification requirements

For "delete_file" actions:
- Target file must NOT exist
- Directory listing should confirm absence

ANALYSIS APPROACH:
1. Compare what was intended vs what actually exists
2. Look for specific evidence that supports or contradicts success
3. Consider whether the changes are meaningful and complete
4. Determine if any issues require replanning

Respond with a JSON object containing your validation judgment."""

        user_prompt = f"""
STEP TO VALIDATE:
- Step Number: {step_result.step_number}
- Description: {step.get('description', 'No description')}
- Action: {step.get('action', 'unknown')}
- Target: {step.get('target', 'unknown')}
- Details: {step.get('details', '')}
- Success Criteria: {step.get('success_criteria', '')}

REPORTED STEP RESULT:
- Claimed Success: {step_result.success}
- Error Message: {step_result.error_message or 'None'}
- Claimed Changes: {step_result.changes_made}

ACTUAL EVIDENCE GATHERED:
- Action: {evidence['action']}
- Target: {evidence['target']}

Target File Evidence:
{json.dumps(evidence['target_file_info'], indent=2)}

Target Directory Evidence:
{json.dumps(evidence['target_directory_info'], indent=2) if evidence['target_directory_info'] else 'No directory info gathered'}

Search Results in Target File:
{json.dumps(evidence['search_results'], indent=2) if evidence['search_results'] else 'No search performed'}

Related Files Evidence:
{json.dumps(evidence['related_files'], indent=2) if evidence['related_files'] else 'No related files checked'}

VALIDATION TASK:
Based on this evidence, determine if the step actually achieved its intended goal. 
Look for concrete evidence that supports or contradicts the claimed success.

Provide your analysis in this exact JSON format:
{{
    "validated": true/false,
    "needs_replan": true/false,
    "message": "detailed explanation of your validation findings",
    "actual_changes": ["list of actual changes you can verify from evidence"],
    "expected_changes": ["list of what was supposed to happen"],
    "evidence_summary": "summary of key evidence that led to your conclusion",
    "confidence": 0.0-1.0
}}
"""

        try:
            analysis_response = call_llm(
                developer_prompt=system_prompt,
                user_prompt=user_prompt,
                reasoning_effort="high",
                model="claude_advanced"
            )
            
            # Parse the LLM response
            try:
                analysis_result = json.loads(analysis_response)
                
                # Validate the response structure
                required_fields = ["validated", "needs_replan", "message"]
                if all(field in analysis_result for field in required_fields):
                    return analysis_result
                else:
                    print(f"⚠️ LLM response missing required fields: {analysis_response[:200]}...")
                    
            except json.JSONDecodeError:
                # Try to extract JSON if wrapped in text
                import re
                json_match = re.search(r'\{.*\}', analysis_response, re.DOTALL)
                if json_match:
                    try:
                        analysis_result = json.loads(json_match.group())
                        return analysis_result
                    except json.JSONDecodeError:
                        pass
                
                print(f"⚠️ Could not parse LLM validation response: {analysis_response[:200]}...")
            
            # Fallback analysis based on evidence
            return self._fallback_evidence_analysis(step, step_result, evidence)
            
        except Exception as e:
            print(f"⚠️ LLM validation analysis failed: {str(e)}")
            return self._fallback_evidence_analysis(step, step_result, evidence)
    
    def _fallback_evidence_analysis(
        self,
        step: Dict[str, Any],
        step_result: StepResult,
        evidence: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Fallback validation analysis when LLM analysis fails.
        """
        
        action = evidence["action"]
        target_file_info = evidence["target_file_info"]
        
        if action == "create_file":
            if target_file_info and target_file_info["success"] and not target_file_info["is_empty"]:
                return {
                    "validated": True,
                    "needs_replan": False,
                    "message": f"File created successfully with {target_file_info['line_count']} lines",
                    "actual_changes": [f"Created file: {evidence['target']}"],
                    "expected_changes": [f"Create file: {evidence['target']}"],
                    "confidence": 0.8
                }
            else:
                return {
                    "validated": False,
                    "needs_replan": True,
                    "message": "File creation failed or file is empty",
                    "actual_changes": [],
                    "expected_changes": [f"Create file: {evidence['target']}"],
                    "confidence": 0.9
                }
        
        elif action == "delete_file":
            if target_file_info and not target_file_info["success"] and "does not exist" in target_file_info.get("error", ""):
                return {
                    "validated": True,
                    "needs_replan": False,
                    "message": "File successfully deleted",
                    "actual_changes": [f"Deleted file: {evidence['target']}"],
                    "expected_changes": [f"Delete file: {evidence['target']}"],
                    "confidence": 0.9
                }
            else:
                return {
                    "validated": False,
                    "needs_replan": True,
                    "message": "File deletion failed - file still exists",
                    "actual_changes": [],
                    "expected_changes": [f"Delete file: {evidence['target']}"],
                    "confidence": 0.9
                }
        
        elif action in ["execute", "execute_patch"]:
            if target_file_info and target_file_info["success"] and not target_file_info["is_empty"]:
                # Basic validation - file exists and has content
                confidence = 0.6  # Lower confidence for basic check
                search_results = evidence.get("search_results")
                if search_results and search_results["patterns_found"] > 0:
                    confidence = 0.8  # Higher confidence if we found expected patterns
                
                return {
                    "validated": True,
                    "needs_replan": False,
                    "message": f"File exists with content ({target_file_info['line_count']} lines) - basic validation passed",
                    "actual_changes": [f"Modified file: {evidence['target']}"],
                    "expected_changes": [f"Modify file: {evidence['target']}"],
                    "confidence": confidence
                }
            else:
                return {
                    "validated": False,
                    "needs_replan": True,
                    "message": "Target file missing or empty after execution",
                    "actual_changes": [],
                    "expected_changes": [f"Modify file: {evidence['target']}"],
                    "confidence": 0.9
                }
        
        # Default fallback
        return {
            "validated": False,
            "needs_replan": True,
            "message": "Unable to validate step - insufficient evidence",
            "actual_changes": [],
            "expected_changes": [step.get("description", "Unknown step")],
            "confidence": 0.3
        }

# Legacy compatibility - keep the old class names
class AutonomousStepObserver(IndependentStepObserver):
    """Legacy compatibility wrapper for IndependentStepObserver"""
    pass

class StepObserver(IndependentStepObserver):
    """Legacy compatibility wrapper for IndependentStepObserver"""
    pass 