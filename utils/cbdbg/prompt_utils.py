from models import call_llm
from utils.cbdbg.structuring import generate_codebase_structure_brief

##################
# Assess Prompt Specificity
##################

def assess_prompt_specificity(codebase_structure, user_prompt):
    """
    Calls the model to see if the edit prompt is specific enough or needs follow-up questions.
    Output is either "Y" or line-separated questions.
    """
    developer_prompt = (
        """
        You will be given a codebase structure and an edit/debug request in the format:
        Codebase structure:
        <codebase_structure>
        Edit/debug request:
        <edit_debug_request>

        Given the codebase structure, which contains the composition of a codebase and a summary of each file,
        and the edit/debug request, you are to determine if the edit/debug request is specific enough.
        A request is considered sufficiently specific if it contains enough context for a programmer with
        access to the codebase to understand what they are changing, such as specific files, functions, classes,
        variations, types, etc. to be edited, and/or specific editing goals/needs, such as a desired outcome or
        goal of the changes. For example, if code snippets are provided in the context of specific code the prompt requests 
        to have changed, but does not provide the file that the code snippets came from, that should be
        considered insufficient context, and follow-up question regarding the file should be asked.

        Sometimes the edit prompt will be a debug request, indicating that an error occurred and requires a patch.
        While in this case, it should not be expected that the user know exactly what needs to be changed in order 
        to fix the error, there should be sufficient context on the error log or error message being reported. If 
        not, follow-up questions may be asked about it.

        Your follow-up questions may and should include proposals of certain ideas, insights, or suggestions, especially
        for context or specificity that is needed (e.g., if the user asks you to build a website, but doesn't include
        design or functionality details, you may propose them, which will hopefully prompt the user to be more specific
        and provide the needed context).

        When assessing a request that involves file structure operations like creating, renaming, moving, or deleting files and folders,
        check if the request clearly specifies:
        1. Which specific files/folders need to be created, renamed, moved, or deleted
        2. For new files, what they should contain or their purpose
        3. For file/folder renaming or moves, both the old and new paths
        4. For deletions, which specific files/folders should be deleted
        5. The reason or goal behind these structural changes

        Do NOT ask follow-up questions that you as a programmer would figure out the answer to as they are coding, such
        as what part of code to use, or for a more concrete example, if the user asks you to build a website, and 
        you are given a codebase structure that has a older for "templates", you should not ask follow-up questions about 
        where to put the templates.  Also do NOT ask follow-up questions if the directive is broad and clear, such as
        "please go through the entire codebase and determine if there are any errors." or "please QA my whole codebase."

        If the edit/debug request is sufficiently specific, output "Y". If not, output a line-separated list of
        follow-up clarifying questions. Output them in the following format:
        <question1>
        <question2>
        ...

        You may only output "Y" or the newline-separated follow-up questions, nothing else. You can output as many
        follow-up questions as needed, though we recommend no more than 5.
        """
    )
    response = call_llm(
        developer_prompt=developer_prompt,
        user_prompt=f"Codebase structure:\n{generate_codebase_structure_brief(codebase_structure)}\n\nEdit/debug request:\n{user_prompt}",
        reasoning_effort="high"
    )
    print(f"[DBG DEBUG] ============= ASSESSMENT RESPONSE =============\n{response}\n============= END ASSESSMENT RESPONSE =============")
    return response