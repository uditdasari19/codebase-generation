from models import call_llm, call_37_sonnet
import json
import logging
from rich.console import Console

# Import the console object or create a new one if not available
try:
    from main import console  # Import the console object from main file
except ImportError:
    console = Console()  # Create a new console if import fails

##################
# Gather User Follow-up Responses
##################

_first_followup_iteration = True

def gather_user_followup_responses(follow_up_questions, user_responses):
    """
    Asks follow-up questions, obtains user responses.
    """
    global _first_followup_iteration

    if _first_followup_iteration:
        if len(follow_up_questions) == 1:
            prompt_for_user_input = "I want to make sure I understand your request completely, so I have a follow-up question.\n"
        else:
            prompt_for_user_input = "I want to make sure I understand your request completely, so I have a couple follow-up questions.\n"
        # Use console.print instead of logging
        console.print(prompt_for_user_input)
    
    for idx, question in enumerate(follow_up_questions):
        if user_responses[idx] is not None:
            continue
            
        prompt_for_user_input = f"{question}\n\n"
        
        answer = wait_for_user_input(prompt_for_user_input)
        if answer.strip():
            user_responses[idx] = answer.strip()
        
        # Check this individual question's answer immediately
        if check_single_followup_response(question, answer.strip()):
            console.print("[bold green][DBG DEBUG] Question answered satisfactorily[/bold green]")
        else:
            console.print("[bold yellow][DBG DEBUG] Question not answered satisfactorily, but continuing[/bold yellow]")
            
    _first_followup_iteration = False

##################
# Check Individual Follow-up Responses
##################

def check_single_followup_response(question, answer):
    """
    Calls the model to see if a single question was sufficiently answered.
    Returns True if the answer is satisfactory, False otherwise.
    """
    developer_prompt = (
        """
        You are to assess whether or not the user's answer sufficiently answers the 
        question. A sufficient answer is one that:
        
        1. Addresses the main intent of the question (even if brief)
        2. Provides enough context for implementation (can be vague on specifics)
        3. Shows understanding of what's being asked
        
        Be VERY lenient in your assessment. Consider these valid responses:
        - Clear yes/no answers to yes/no questions
        - The user saying "I don't know", "idk", or "figure it out yourself" or some variation thereof
        - Answers where you propose or give multiple options and the user gives a directive related to the options
            or preference (e.g., "do everything you can" or "all of the above") or just a direct answer to the 
            preference
        - The user leaving a decision up to you
        - Brief answers that give a direction even if details are missing
        - Technical keywords or concepts relevant to the question
        
        Only mark an answer as unsatisfactory if:
        - It's completely off-topic or nonsensical
        - It's completely empty (blank response)
        - It actively contradicts itself in a way that makes implementation impossible
        
        Output only "Y" if the answer is satisfactory or "N" if it's not.
        """
    )
    
    # Format the question and answer for assessment
    qa_pair = f"Question: {question}\nAnswer: {answer}"
    
    response = call_llm(
        developer_prompt=developer_prompt,
        user_prompt=qa_pair,
        reasoning_effort="medium"
    )
    
    console.print(f"[dim][DBG DEBUG] ============= CHECK SINGLE FOLLOWUP RESPONSE =============\n{response.strip()}\n============= END CHECK SINGLE FOLLOWUP RESPONSE =============[/dim]")
    return response.strip() == "Y"

##################
# Check All Follow-up Responses
##################

def check_followup_responses(follow_up_questions, user_responses):
    """
    Checks all question-answer pairs individually.
    Returns either:
      'Y'
      or
      'N <idx> <idx2>' (0-indexed) if certain questions remain unanswered
      or
      'N <range>-<range> <idx>'
    """
    unsatisfactory_indices = []
    
    # Process each question-answer pair individually
    for i, question in enumerate(follow_up_questions):
        answer = user_responses[i] if user_responses[i] is not None else ""
        
        # Check if the answer is satisfactory
        if not check_single_followup_response(question, answer):
            unsatisfactory_indices.append(i)
    
    # Format the result
    if not unsatisfactory_indices:
        return "Y"
    
    # Convert consecutive indices to ranges
    formatted_indices = []
    start_idx = None
    
    for i, idx in enumerate(unsatisfactory_indices):
        if start_idx is None:
            start_idx = idx
            
        # Check if we're at the end or if the next index is not consecutive
        if (i == len(unsatisfactory_indices) - 1) or (unsatisfactory_indices[i + 1] != idx + 1):
            if start_idx == idx:
                formatted_indices.append(str(idx))
            else:
                formatted_indices.append(f"{start_idx}-{idx}")
            start_idx = None
    
    return "N " + " ".join(formatted_indices)

##################
# User Decides "F" or "R"
##################

def user_decides_figure_out_or_reanswer(missing_info, follow_up_questions, user_responses):
    """
    Shows the user which questions are missing or not answered properly,
    asks user if we should figure them out or let them reanswer.
    Returns True if user picked "F" (figure out) or if eventually
    we have the full reanswers. Returns False only if there's a new loop.
    """
    # Convert indices or index-ranges into a list of separate ints
    unresolved_indices = parse_missing_info(missing_info)
    if not unresolved_indices:
        return True

    speak_indexes = []
    for idx in unresolved_indices:
        speak_indexes.append(f"{to_ordinal(idx)}")

    if len(speak_indexes) == 1:
        message = f"You didn't answer my {speak_indexes[0]} question sufficiently. "
    elif len(speak_indexes) == 2:
        message = f"You didn't answer my {speak_indexes[0]} or {speak_indexes[1]} questions sufficiently. "
    else:
        all_but_last = speak_indexes[:-1]
        last = speak_indexes[-1]
        message = f"You didn't answer my {', '.join(all_but_last)}, or {last} questions sufficiently. "

    missed_questions_list = []
    for idx in unresolved_indices:
        missed_questions_list.append(f"({idx}) {follow_up_questions[idx]}")

    message += (
        "Would you like me to figure out those details myself, or do you want to reanswer them? "
        f"For reference, the questions were:\n" + "\n".join(missed_questions_list) +
        '\nType "F" for me to figure it out, or "R" to reanswer: '
    )

    decision = wait_for_user_input(message).strip().upper()
    if decision == "F":
        return True
    elif decision == "R":
        for idx in unresolved_indices:
            prompt_for_user_input = (
                f"{follow_up_questions[idx]}\n\n"
            )
            answer = wait_for_user_input(prompt_for_user_input)
            if answer.strip():
                user_responses[idx] = answer.strip()
        return False
    else:
        # Treat any other response as "F" (figure it out) for better UX
        console.print("[italic]I'll figure it out for you.[/italic]")
        return True

##################
# Create Implementation Overview
##################

def create_implementation_overview(follow_up_questions, user_responses, user_edit_prompt, codebase_structure=None):
    """
    Creates a detailed implementation overview, synthesizing 
    user responses and filling in details where needed.
    
    Args:
        follow_up_questions: List of follow-up questions
        user_responses: List of user responses to the questions
        user_edit_prompt: The original edit prompt
        codebase_structure: Optional codebase structure for context
        
    Returns:
        str: A detailed implementation overview
    """
    # Prepare the QA data
    qa_data = []
    for i, question in enumerate(follow_up_questions):
        answer = user_responses[i] if i < len(user_responses) and user_responses[i] is not None else "FIGURE_IT_OUT"
        qa_data.append({
            "question": question,
            "answer": answer
        })
    
    # Get the codebase structure if provided
    codebase_brief = ""
    if codebase_structure is not None:
        from utils.cbdbg.structuring import generate_codebase_structure_brief
        codebase_brief = generate_codebase_structure_brief(codebase_structure)
    
    # Create the prompt for the implementation overview
    system_prompt = """
    You are a senior software architect tasked with creating a detailed implementation plan 
    for code edits. You'll be given:
    
    1. The original edit request
    2. A series of follow-up questions and answers to clarify implementation details
    3. The codebase structure with file summaries (if available)
    
    Your task is to create a comprehensive implementation overview that:
    
    1. Incorporates all the specific details provided in the answers
    2. Makes informed, expert decisions for any questions marked with "FIGURE_IT_OUT"
    3. Ensures the implementation approach is coherent, practical, and adheres to best practices
    4. Provides a level of detail that would guide an experienced developer to implement the changes
    5. Maintains consistency with the existing architecture and design patterns
    6. Specifically references relevant files and components from the codebase where applicable
    
    For "FIGURE_IT_OUT" responses, apply your expertise to make reasonable assumptions based on:
    - The nature of the original edit request
    - Context from other answered questions
    - Standard best practices for the technology involved
    - The codebase structure and file summaries if provided
    
    Be technically precise, thorough, and provide a complete roadmap for implementation.
    """
    
    user_prompt = f"""
    # Original Edit Request
    {user_edit_prompt}
    
    # Clarification Questions and Answers
    {json.dumps(qa_data, indent=2)}
    """
    
    # Add codebase structure if available
    if codebase_brief:
        user_prompt += f"""
    # Codebase Structure
    {codebase_brief}
    """
    
    user_prompt += """
    Based on the above information, please create a detailed implementation overview that 
    incorporates all specified details and makes expert decisions for any "FIGURE_IT_OUT" responses.
    Be specific about which files will need to be modified and how they should be changed.
    """
    
    # Generate the implementation overview
    implementation_overview = call_37_sonnet(
        system_prompt=system_prompt,
        user_prompt=user_prompt
    )
    
    console.print(f"[dim][DBG DEBUG] ============= IMPLEMENTATION OVERVIEW =============\n{implementation_overview}\n============= END IMPLEMENTATION OVERVIEW =============[/dim]")
    
    return implementation_overview

##################
# Parse Missing Info
##################

def parse_missing_info(missing_info):
    """
    Takes in a list like ['0-2','4'] and returns a list of indices [0,1,2,4].
    """
    indices = []
    for item in missing_info:
        if '-' in item:
            a, b = item.split('-')
            start = int(a)
            end = int(b)
            for i in range(start, end+1):
                indices.append(i)
        else:
            indices.append(int(item))
    return sorted(indices)

##################
# Ordinal Helper
##################

def to_ordinal(n):
    """
    Returns the ordinal representation of n, e.g. 0 -> 'first', 1 -> 'second'
    """
    # We assume 0-based indexing, so let's offset for human-friendly ordinal
    offset = n + 1
    if offset % 10 == 1 and offset % 100 != 11:
        return f"{offset}st"
    elif offset % 10 == 2 and offset % 100 != 12:
        return f"{offset}nd"
    elif offset % 10 == 3 and offset % 100 != 13:
        return f"{offset}rd"
    else:
        return f"{offset}th"

##################
# Wait for User Input
##################

import sys

def wait_for_user_input(prompt_text):
    """
    Ensure the prompt is visible and get user input
    """
    # Use direct stdout to bypass any capture
    sys.__stdout__.write(prompt_text)
    sys.__stdout__.flush()
    return input()