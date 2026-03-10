import json
import os
from typing import Dict, List, Any, Optional
from datetime import datetime

# Global feedback storage - single feedback object
feedback_data = {
    "timestamp": None,
    "source_file_path": None,
    "test_file_path": None,
    "test_feedback": {},
    "change_attempted": [],  # List of patches/changes that were attempted
    "change_description": None
}

def set_feedback_data(
    source_file_path: str,
    change_attempted: List[Dict[str, str]],
    test_file_path: Optional[str] = None,
    test_feedback: Optional[Dict[str, Any]] = None,
    change_description: Optional[str] = None
) -> None:
    """Set the global feedback data for the current change attempt.
    
    Args:
        source_file_path: Path to the source file that was modified
        change_attempted: List of patch dictionaries with 'id' and 'diff' keys
        test_file_path: Path to the test file that was generated/run
        test_feedback: Dictionary containing test results and feedback
        change_description: Description of the change that was attempted
    """
    global feedback_data
    
    feedback_data.update({
        "timestamp": datetime.now().isoformat(),
        "source_file_path": source_file_path,
        "test_file_path": test_file_path,
        "test_feedback": test_feedback or {},
        "change_attempted": change_attempted,
        "change_description": change_description
    })

def get_feedback_data() -> Dict[str, Any]:
    """Get the current feedback data."""
    return feedback_data

def clear_feedback_data() -> None:
    """Clear all feedback data."""
    global feedback_data
    feedback_data = {
        "timestamp": None,
        "source_file_path": None,
        "test_file_path": None,
        "test_feedback": {},
        "change_attempted": [],
        "change_description": None
    }

def save_feedback_to_json(file_path: str = "feedback_data.json") -> None:
    """Save the current feedback data to a JSON file.
    
    Args:
        file_path: Path where to save the JSON file
    """
    try:
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(feedback_data, f, indent=2, ensure_ascii=False)
        print(f"Feedback data saved to {file_path}")
    except Exception as e:
        print(f"Error saving feedback data to {file_path}: {str(e)}")

def load_feedback_from_json(file_path: str = "feedback_data.json") -> bool:
    """Load feedback data from a JSON file.
    
    Args:
        file_path: Path to the JSON file to load
        
    Returns:
        True if successful, False otherwise
    """
    global feedback_data
    
    try:
        if os.path.exists(file_path):
            with open(file_path, 'r', encoding='utf-8') as f:
                loaded_data = json.load(f)
                feedback_data = loaded_data
            print(f"Feedback data loaded from {file_path}")
            return True
        else:
            print(f"Feedback file {file_path} does not exist")
            return False
    except Exception as e:
        print(f"Error loading feedback data from {file_path}: {str(e)}")
        return False

def get_feedback_summary() -> Dict[str, Any]:
    """Get a summary of the feedback data.
    
    Returns:
        Dictionary with summary statistics
    """
    has_data = feedback_data.get("timestamp") is not None
    test_success = feedback_data.get("test_feedback", {}).get("success", False) if has_data else False
    num_changes = len(feedback_data.get("change_attempted", []))
    
    return {
        "has_feedback_data": has_data,
        "source_file": feedback_data.get("source_file_path"),
        "number_of_changes_attempted": num_changes,
        "test_success": test_success,
        "test_file_exists": feedback_data.get("test_file_path") is not None,
        "timestamp": feedback_data.get("timestamp")
    } 