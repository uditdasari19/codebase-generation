import os
from typing import Dict, Any, Optional
from langchain.tools import tool
from ast_hopping_impl.globals.feedback import get_feedback_data, get_feedback_summary


@tool
def get_global_feedback_tool() -> Dict[str, Any]:
    """Retrieves the complete global feedback data from recent code changes and test executions.
    
    This tool provides access to all feedback from previous code modifications, including:
    - Complete test results from recent changes
    - Success/failure information from patch applications
    - All errors encountered during testing
    - Files that were modified and their outcomes
    - All recommendations from previous operations
    - Complete test output and analysis
    
    This feedback should be used to inform planning and decision-making for future changes.
    
    Returns:
        Dictionary containing the complete feedback data structure
    """
    try:
        # Get the complete raw feedback data
        feedback_data = get_feedback_data()
        
        # Check if we have meaningful feedback
        has_feedback = feedback_data.get("timestamp") is not None
        
        return {
            "has_feedback": has_feedback,
            "complete_feedback": feedback_data
        }
        
    except Exception as e:
        return {
            "has_feedback": False,
            "complete_feedback": {},
            "error": f"Error retrieving feedback: {str(e)}"
        }


def get_feedback_for_planning() -> str:
    """Get complete feedback formatted for agent planning prompts.
    
    Returns:
        A formatted string with all feedback data suitable for inclusion in agent system prompts
    """
    result = get_global_feedback_tool()
    
    if not result["has_feedback"]:
        return "No previous feedback available."
    
    feedback = result["complete_feedback"]
    
    # Format the complete feedback for planning
    planning_summary = [
        "🔍 COMPLETE PREVIOUS FEEDBACK:",
        f"Timestamp: {feedback.get('timestamp', 'Unknown')}",
        f"Source File: {feedback.get('source_file_path', 'Unknown')}",
        f"Test File: {feedback.get('test_file_path', 'None')}",
        f"Change Description: {feedback.get('change_description', 'Unknown')}",
        "",
        "📋 CHANGES ATTEMPTED:"
    ]
    
    changes = feedback.get("change_attempted", [])
    for i, change in enumerate(changes, 1):
        planning_summary.append(f"  {i}. Handle ID: {change.get('id', 'Unknown')}")
        planning_summary.append(f"     Diff: {change.get('diff', 'No diff')}")
    
    planning_summary.extend([
        "",
        "🧪 COMPLETE TEST FEEDBACK:",
        str(feedback.get("test_feedback", {}))
    ])
    
    return "\n".join(planning_summary) 