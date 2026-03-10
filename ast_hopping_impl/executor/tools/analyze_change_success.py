import os
from typing import Dict, Any, Optional, List
from langchain.tools import tool
from ast_hopping_impl.globals.feedback import get_feedback_data
from models import call_llm


@tool
def analyze_change_success_tool(target_file_path: str) -> Dict[str, Any]:
    """Analyzes whether recent changes to a specific file were successful based on comprehensive feedback analysis.
    
    This tool examines the global feedback data, compares what changes were attempted with test results,
    reads both the source file and test file (if available), and uses advanced LLM analysis to determine
    if the changes were successful and what might need to be corrected.
    
    Args:
        target_file_path: Path to the file that was modified and needs success analysis
        
    Returns:
        Dictionary containing:
        - 'change_successful': Boolean indicating if the change was successful
        - 'analysis_summary': Detailed summary of what is correct or wrong
        - 'recommendations': List of specific recommendations for next steps
        - 'test_status': Status of test execution
        - 'issues_found': List of specific issues that need addressing
        - 'task_complete': Boolean indicating if the overall task is complete
        - 'needs_more_work': Boolean indicating if more changes are needed
    """
    try:
        # Get the feedback data
        feedback_data = get_feedback_data()
        
        if not feedback_data.get("timestamp"):
            return {
                "change_successful": False,
                "analysis_summary": "No feedback data available to analyze change success",
                "recommendations": ["Execute changes first to generate feedback"],
                "test_status": "no_feedback",
                "issues_found": ["No feedback available"],
                "task_complete": False,
                "needs_more_work": True
            }
        
        # Check if feedback is for the target file
        feedback_file = feedback_data.get("source_file_path")
        if feedback_file != target_file_path:
            return {
                "change_successful": False,
                "analysis_summary": f"Feedback is for different file. Expected: {target_file_path}, Got: {feedback_file}",
                "recommendations": ["Execute changes to the correct file first"],
                "test_status": "wrong_file",
                "issues_found": ["Feedback file mismatch"],
                "task_complete": False,
                "needs_more_work": True
            }
        
        # Read the source file content
        source_content = ""
        try:
            with open(target_file_path, 'r', encoding='utf-8') as f:
                source_content = f.read()
        except Exception as e:
            source_content = f"Error reading source file: {str(e)}"
        
        # Read the test file content if available
        test_content = ""
        test_file_path = feedback_data.get("test_file_path")
        if test_file_path and os.path.exists(test_file_path):
            try:
                with open(test_file_path, 'r', encoding='utf-8') as f:
                    test_content = f.read()
            except Exception as e:
                test_content = f"Error reading test file: {str(e)}"
        else:
            test_content = "No test file available or path not found"
        
        # Prepare comprehensive analysis prompt
        system_prompt = """You are an expert code change analyst with deep expertise in evaluating whether code modifications were successful. Your task is to analyze:
1. The changes that were attempted
2. The test results and feedback
3. The current state of the source code
4. The test code that was generated/run

Based on this analysis, you need to determine:
- Whether the changes were successful
- What issues (if any) still exist
- Whether the overall task is complete
- What recommendations you have for next steps

Be thorough, precise, and provide actionable insights. Focus on:
- Code correctness and functionality
- Test success/failure analysis
- Integration with existing code
- Potential side effects or issues
- Whether the original goal was achieved"""

        user_prompt = f"""Please analyze the success of recent code changes and provide a comprehensive assessment.

TARGET FILE: {target_file_path}

CHANGES ATTEMPTED:
{_format_changes_attempted(feedback_data.get('change_attempted', []))}

CHANGE DESCRIPTION:
{feedback_data.get('change_description', 'No description available')}

CURRENT SOURCE FILE CONTENT:
```python
{source_content}
```

TEST FILE CONTENT:
```python
{test_content}
```

COMPLETE TEST FEEDBACK:
{_format_test_feedback(feedback_data.get('test_feedback', {}))}

Please provide a detailed analysis covering:

1. **CHANGE SUCCESS ASSESSMENT**: 
   - Were the intended changes successfully applied?
   - Is the code syntactically correct?
   - Do the changes achieve the intended goal?

2. **TEST ANALYSIS**:
   - Did tests pass or fail?
   - Are test failures due to code issues or test issues?
   - Are the tests comprehensive enough?

3. **INTEGRATION ASSESSMENT**:
   - Do changes integrate well with existing code?
   - Are there any breaking changes or side effects?
   - Are imports and dependencies handled correctly?

4. **ISSUE IDENTIFICATION**:
   - What specific issues (if any) need to be addressed?
   - Are there syntax errors, logic errors, or integration problems?
   - What is preventing success (if anything)?

5. **TASK COMPLETION STATUS**:
   - Is the overall task/goal complete?
   - What additional work (if any) is needed?
   - Should we proceed with more changes or stop here?

6. **SPECIFIC RECOMMENDATIONS**:
   - What concrete next steps should be taken?
   - How can identified issues be resolved?
   - What changes (if any) should be made next?

Format your response as a structured analysis with clear sections."""

        # Call LLM for comprehensive analysis
        analysis_result = call_llm(
            developer_prompt=system_prompt,
            user_prompt=user_prompt,
            reasoning_effort="high"
        )
        
        if not analysis_result:
            return {
                "change_successful": False,
                "analysis_summary": "Failed to get LLM analysis",
                "recommendations": ["Retry analysis or manual review needed"],
                "test_status": "analysis_failed",
                "issues_found": ["LLM analysis unavailable"],
                "task_complete": False,
                "needs_more_work": True
            }
        
        # Parse the analysis result to extract structured information
        parsed_result = _parse_llm_analysis(analysis_result, feedback_data)
        
        return parsed_result
        
    except Exception as e:
        return {
            "change_successful": False,
            "analysis_summary": f"Error during change success analysis: {str(e)}",
            "recommendations": ["Review error and retry analysis"],
            "test_status": "error",
            "issues_found": [f"Analysis error: {str(e)}"],
            "task_complete": False,
            "needs_more_work": True
        }


def _format_changes_attempted(changes: List[Dict[str, str]]) -> str:
    """Format the changes attempted for the LLM prompt."""
    if not changes:
        return "No changes recorded"
    
    formatted = []
    for i, change in enumerate(changes, 1):
        formatted.append(f"Change {i}:")
        formatted.append(f"  Handle ID: {change.get('id', 'Unknown')}")
        formatted.append(f"  Diff:")
        formatted.append(f"    {change.get('diff', 'No diff available')}")
        formatted.append("")
    
    return "\n".join(formatted)


def _format_test_feedback(test_feedback: Dict[str, Any]) -> str:
    """Format test feedback for the LLM prompt."""
    if not test_feedback:
        return "No test feedback available"
    
    formatted = []
    formatted.append(f"Success: {test_feedback.get('success', 'Unknown')}")
    formatted.append(f"Target File: {test_feedback.get('target_file', 'Unknown')}")
    formatted.append(f"Test File: {test_feedback.get('test_file', 'Unknown')}")
    
    if test_feedback.get('error'):
        formatted.append(f"Error: {test_feedback.get('error')}")
    
    if test_feedback.get('test_output'):
        formatted.append(f"Test Output: {test_feedback.get('test_output')}")
    
    if test_feedback.get('summary'):
        summary = test_feedback.get('summary', {})
        formatted.append(f"Summary:")
        formatted.append(f"  Total Attempts: {summary.get('total_attempts', 'Unknown')}")
        formatted.append(f"  Compilation Successful: {summary.get('compilation_successful', 'Unknown')}")
        formatted.append(f"  Tests Generated: {summary.get('tests_generated', 'Unknown')}")
        
        if summary.get('recommendations'):
            formatted.append(f"  Recommendations: {summary.get('recommendations')}")
        
        if summary.get('code_bugs_detected'):
            formatted.append(f"  Bugs Detected: {summary.get('code_bugs_detected')}")
    
    return "\n".join(formatted)


def _parse_llm_analysis(analysis_text: str, feedback_data: Dict[str, Any]) -> Dict[str, Any]:
    """Parse the LLM analysis to extract structured information."""
    
    # Extract basic success indicators from feedback
    test_feedback = feedback_data.get('test_feedback', {})
    basic_test_success = test_feedback.get('success', False)
    
    # Simple keyword-based parsing of the analysis
    analysis_lower = analysis_text.lower()
    
    # Determine if change was successful
    success_indicators = ['successful', 'success', 'correct', 'working', 'passed', 'complete']
    failure_indicators = ['failed', 'failure', 'error', 'incorrect', 'broken', 'issue']
    
    success_count = sum(1 for indicator in success_indicators if indicator in analysis_lower)
    failure_count = sum(1 for indicator in failure_indicators if indicator in analysis_lower)
    
    # Combine analysis with test results
    change_successful = basic_test_success and (success_count > failure_count)
    
    # Determine if task is complete
    completion_indicators = ['task complete', 'goal achieved', 'objective met', 'finished', 'done']
    incomplete_indicators = ['more work needed', 'additional changes', 'not complete', 'needs more']
    
    completion_count = sum(1 for indicator in completion_indicators if indicator in analysis_lower)
    incomplete_count = sum(1 for indicator in incomplete_indicators if indicator in analysis_lower)
    
    task_complete = change_successful and (completion_count > incomplete_count)
    needs_more_work = not task_complete
    
    # Extract issues (simple keyword extraction)
    issues_found = []
    if not basic_test_success:
        issues_found.append("Test execution failed")
    if 'syntax error' in analysis_lower:
        issues_found.append("Syntax errors detected")
    if 'import error' in analysis_lower:
        issues_found.append("Import errors detected")
    if 'logic error' in analysis_lower:
        issues_found.append("Logic errors detected")
    
    # Generate recommendations based on analysis
    recommendations = []
    if not change_successful:
        recommendations.append("Review and fix identified issues")
    if 'test' in analysis_lower and 'fail' in analysis_lower:
        recommendations.append("Fix test failures before proceeding")
    if needs_more_work:
        recommendations.append("Continue with additional changes as needed")
    if change_successful and task_complete:
        recommendations.append("Task appears complete - review and finalize")
    
    return {
        "change_successful": change_successful,
        "analysis_summary": analysis_text,
        "recommendations": recommendations if recommendations else ["Manual review recommended"],
        "test_status": "passed" if basic_test_success else "failed",
        "issues_found": issues_found if issues_found else [],
        "task_complete": task_complete,
        "needs_more_work": needs_more_work
    } 