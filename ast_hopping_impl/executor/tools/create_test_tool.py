from typing import Dict, Any
from langchain.tools import tool
import os
import sys
import json
from pathlib import Path

# Import the focused change tester
from .focused_change_tester import test_focused_changes


# Global feedback storage - maps change_id to feedback
GLOBAL_FEEDBACK_MAP: Dict[str, Dict[str, Any]] = {}


def get_static_test_source_mapping() -> Dict[str, str]:
    """
    Returns a static mapping between test files and source files.
    This should be customized based on your project structure.
    """
    # Example mapping - customize this based on your project
    return {
        "test_utils.py": "utils.py",
        "test_math.py": "math.py", 
        "test_calculator.py": "calculator.py",
        "test_models.py": "models.py",
        "test_main.py": "main.py",
        # Add more mappings as needed
    }


@tool
def create_test_tool(
    source_file_path: str,
    test_file_path: str, 
    what_changed: str,
    change_id: str = None
) -> Dict[str, Any]:
    """Creates and runs focused tests for a source file using the AutoTesterAgent.
    
    This tool creates appropriate tests based on what changed in the source file,
    focusing specifically on testing the changed parts while ensuring all functions
    remain callable. It uses the AutoTesterAgent for robust test generation and execution.
    
    Args:
        source_file_path: Path to the source file that was modified
        test_file_path: Path to the test file (can be existing or new)
        what_changed: Description of what was changed in the source file
        change_id: Optional unique identifier for this change (auto-generated if not provided)
        
    Returns:
        Dictionary containing:
        - 'success': Boolean indicating if test creation/execution succeeded
        - 'message': Description of the operation result
        - 'test_results': Results from running the tests
        - 'feedback': Structured feedback about the testing
        - 'change_id': Identifier for this change (for future reference)
    """
    try:
        # Generate change_id if not provided
        if not change_id:
            import uuid
            change_id = f"change_{uuid.uuid4().hex[:8]}"
        
        # Verify source file exists
        if not os.path.exists(source_file_path):
            return {
                "success": False,
                "message": f"Source file not found: {source_file_path}",
                "test_results": None,
                "feedback": None,
                "change_id": change_id
            }
        
        print(f"🧪 Creating focused tests for: {source_file_path}")
        print(f"📝 Changes to test: {what_changed}")
        print(f"📁 Test file: {test_file_path}")
        
        # Use the focused change tester directly with AutoTesterAgent
        test_results = test_focused_changes(
            source_file_path=source_file_path,
            what_changed=what_changed,
            test_file_path=test_file_path
        )
        
        # Process and structure the feedback
        feedback = {
            "testing_performed": True,
            "testing_available": True,
            "source_file": source_file_path,
            "test_file": test_file_path,
            "what_changed": what_changed,
            "test_results": test_results,
            "focused_testing": True,
            "changes_tested": test_results["summary"].get("changes_tested", False),
            "timestamp": __import__('datetime').datetime.now().isoformat()
        }
        
        # Determine if testing was successful
        success = test_results.get("success", False)
        
        # Extract summary information
        if success:
            message = f"Focused tests created and executed successfully for changes in {source_file_path}"
            if test_results["summary"].get("changes_tested"):
                message += " - Changes are working correctly"
        else:
            message = f"Focused test execution had issues for {source_file_path}: {test_results.get('message', 'Unknown error')}"
            if test_results["summary"].get("code_bugs_detected"):
                message += f" - Found {len(test_results['summary']['code_bugs_detected'])} potential bugs"
        
        # Store feedback in global map
        GLOBAL_FEEDBACK_MAP[change_id] = feedback
        
        return {
            "success": success,
            "message": message,
            "test_results": test_results,
            "feedback": feedback,
            "change_id": change_id
        }
        
    except Exception as e:
        error_feedback = {
            "testing_performed": False,
            "testing_available": False,
            "error": str(e),
            "source_file": source_file_path,
            "test_file": test_file_path,
            "what_changed": what_changed,
            "focused_testing": True,
            "timestamp": __import__('datetime').datetime.now().isoformat()
        }
        
        # Store error feedback
        if change_id:
            GLOBAL_FEEDBACK_MAP[change_id] = error_feedback
        
        return {
            "success": False,
            "message": f"Error creating/running focused tests: {str(e)}",
            "test_results": None,
            "feedback": error_feedback,
            "change_id": change_id
        }


@tool
def get_feedback_tool(change_id: str) -> Dict[str, Any]:
    """Retrieves feedback for a specific change by its ID.
    
    Args:
        change_id: The unique identifier for the change
        
    Returns:
        Dictionary containing the feedback for the specified change,
        or an error message if the change_id is not found
    """
    if change_id in GLOBAL_FEEDBACK_MAP:
        return {
            "success": True,
            "feedback": GLOBAL_FEEDBACK_MAP[change_id],
            "change_id": change_id
        }
    else:
        return {
            "success": False,
            "message": f"No feedback found for change_id: {change_id}",
            "feedback": None,
            "change_id": change_id
        }


def get_all_feedback() -> Dict[str, Dict[str, Any]]:
    """Returns all feedback stored in the global feedback map."""
    return GLOBAL_FEEDBACK_MAP.copy()


def get_feedback_summary() -> str:
    """Returns a summary of all feedback for use in agent prompts."""
    if not GLOBAL_FEEDBACK_MAP:
        return "No previous test feedback available."
    
    summary_parts = []
    summary_parts.append(f"Previous Test Feedback Summary ({len(GLOBAL_FEEDBACK_MAP)} changes):")
    
    for change_id, feedback in GLOBAL_FEEDBACK_MAP.items():
        # Determine status based on test results
        status = "✅ PASSED"
        test_results = feedback.get("test_results", {})
        if test_results.get("success"):
            if feedback.get("changes_tested"):
                status = "✅ CHANGES TESTED"
            else:
                status = "✅ PASSED"
        else:
            status = "❌ FAILED"
        
        source_file = feedback.get("source_file", "unknown")
        what_changed = feedback.get("what_changed", "unknown changes")[:100]
        
        summary_parts.append(f"  {change_id}: {status} - {source_file} - {what_changed}")
        
        # Include specific error info if failed
        if not test_results.get("success"):
            if test_results.get("summary", {}).get("code_bugs_detected"):
                bugs = test_results["summary"]["code_bugs_detected"]
                summary_parts.append(f"    Bugs detected: {', '.join(bugs[:3])}{'...' if len(bugs) > 3 else ''}")
            
            error_msg = test_results.get("message", "")
            if error_msg:
                summary_parts.append(f"    Error: {error_msg[:200]}")
    
    summary_parts.append("\n🎯 Key Insights:")
    summary_parts.append("- Focus on testing the specific changes made to each file")
    summary_parts.append("- Learn from previous test failures to improve mocking")
    summary_parts.append("- Ensure external dependencies are properly mocked")
    
    return "\n".join(summary_parts) 