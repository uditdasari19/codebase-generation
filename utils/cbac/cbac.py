"""
CBAC (Code Base Auto Complete) - A code auto-completion tool

This module provides a lightweight code auto-completion service that
predicts what code comes next based on the current code context.
It focuses on single-file context only, not the entire codebase.
"""

import re
from typing import Tuple, Optional
import logging
from .models import call_olympic_coder, call_qwen_coder


def get_completion(
    code_context: str, file_summary: str, codebase_summary: str, max_tokens: int = 1024
) -> Tuple[str, float]:
    """
    Get code auto-completion based on the current code context.

    Args:
        code_context: The code up to the cursor position
        file_summary: Summary of the current file
        codebase_summary: Summary of the entire codebase
        max_tokens: Maximum number of tokens to generate

    Returns:
        Tuple of (completion_text, confidence_score)
    """

    logging.info(f"Code context: {code_context}")
    logging.info(f"File summary: {file_summary}")
    logging.info(f"Codebase summary: {codebase_summary}")

    # Detect language from code context
    language = _detect_language(code_context)
    logging.info(f"Detected language: {language}")

    # Create prompt for the model
    system_prompt = _create_system_prompt(language, file_summary, codebase_summary)
    logging.info(f"Created system prompt, length: {len(system_prompt)}")

    # Call the model to get completion

    try:
        logging.info(f"Calling Qwen Coder 2.5")
        result = call_qwen_coder(
            system_prompt=system_prompt, user_prompt=code_context, max_tokens=max_tokens
        )
        logging.info(f"Result of call_qwen_coder: {result}")
    except Exception as e:
        logging.exception(f"Error calling model: {str(e)}")
        return "/* Error: Failed to call model */"
    return result


def _detect_language(code_context: str) -> Optional[str]:
    """
    Detect the programming language from the code context.

    Args:
        code_context: The code up to the cursor position

    Returns:
        String representing the detected language, or None if unknown
    """
    # Simple detection based on file extensions or language markers
    if re.search(r"\b(def|class|import|from .* import)\b", code_context):
        return "python"
    elif re.search(r"\b(function|const|let|var|import .* from)\b", code_context):
        return "javascript"
    elif re.search(r"\b(func|package|import|type|struct)\b", code_context):
        return "go"
    elif re.search(r"\b(public|private|class|void|interface)\b", code_context):
        return "java"
    elif re.search(r"(#include|int main|std::)", code_context):
        return "cpp"

    # Default to generic code if can't detect
    return None


def _create_system_prompt(
    language: Optional[str], file_summary: str, codebase_summary: str
) -> str:
    """
    Create a system prompt for the model based on the detected language.

    Args:
        language: The detected programming language
        file_summary: Summary of the current file
        codebase_summary: Summary of the entire codebase

    Returns:
        System prompt string
    """
    base_prompt = """
    You are a highly skilled code auto-completion system.
    Your task is to complete the given code snippet in a way that:
    1. Matches the syntax, style, and patterns in the existing code
    2. Is syntactically correct and follows language conventions
    3. Does not introduce security vulnerabilities
    4. Is the most likely continuation based on context
    
    Only provide the code continuation, nothing else. Do not explain or comment on the code.
    Do not repeat any part of the input code.
    """

    if language:
        base_prompt += f"\n\nYou are completing code in {language}."

    if file_summary:
        base_prompt += (
            f"\n\nFile Summary of the current file you are completing: {file_summary}"
        )
    if codebase_summary:
        base_prompt += (
            f"\n\nCodebase Summary of the entire codebase: {codebase_summary}"
        )

        # Add language-specific security guidance
        if language == "python":
            base_prompt += """
            Avoid eval(), exec(), os.system() or subprocess.call() with untrusted input.
            Prefer parameterized SQL queries over string concatenation.
            """
        elif language in ["javascript", "typescript"]:
            base_prompt += """
            Avoid eval(), new Function(), or document.write() with untrusted input.
            Prefer parameterized queries over string concatenation for database operations.
            """
        elif language == "java":
            base_prompt += """
            Avoid Runtime.exec() with untrusted input.
            Use PreparedStatement for SQL queries.
            """

    return base_prompt.strip()
