"""
Terminal Use Agent - Integrates command translation, execution and analysis.
"""

import logging
from typing import Dict, Any, Optional, List, Union
import os
import time
import re
import sys
import subprocess  # Added subprocess import
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential
from dotenv import load_dotenv

# Add the project root directory to sys.path when run directly
if __name__ == "__main__":
    import pathlib
    # Get the absolute path to the project root (two directories up from this file)
    project_root = pathlib.Path(__file__).parent.parent.parent
    sys.path.insert(0, str(project_root))

# Import components from the terminal_use package
from utils.terminal_use.command_translator import CommandTranslator
from utils.terminal_use.output_processor import OutputProcessor
from utils.terminal_use.error_classifier import ErrorClassifier
from utils.terminal_use.llm_comparator import LLMComparator
# Uncomment terminal runner imports
from utils.terminal_runner import get_terminal_manager
# from utils.terminal_tool import terminal_tool

# Load environment variables
load_dotenv()
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

class TerminalUseAgent:
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """Initialize the Terminal Use Agent with all required components."""
        self.config = config or {
            # Output configuration
            "output_format": "detailed",
            "max_output_size": 1000000,
            
            # Error classification
            "error_types": ["type1", "type2"],
            "error_detail_level": "comprehensive",
            
            # LLM configuration
            "llm_comparison_enabled": True,
            "semantic_matching_threshold": 0.85,
            
            # Execution configuration
            "max_execution_time": 30,
        }
        
        # Initialize components
        self.command_translator = CommandTranslator()
        self.output_processor = OutputProcessor(self.config)
        self.error_classifier = ErrorClassifier(self.config)
        self.llm_comparator = LLMComparator(self.config)
        # Uncomment terminal manager initialization
        self.terminal_manager = get_terminal_manager()
        
    def handle_command(self, user_input: str) -> Dict[str, Any]:
        """
        Main method to handle user commands:
        1. Translate natural language to command
        2. Execute command
        3. Process output
        4. Analyze results
        5. Return detailed report
        """
        try:
            # 1. Translate natural language to command
            try:
                command = self.command_translator.translate(user_input)
            except Exception as e:
                return {
                    "original_query": user_input,
                    "error": f"Command translation error: {str(e)}",
                    "execution_successful": False,
                    "translated_command": "",  # Include empty fields for consistency
                    "execution_time": 0,
                    "output": "",
                    "return_code": -1
                }
                
            # 2. Execute command using terminal_runner instead of subprocess
            start_time = time.time()
            try:
                # Execute the command using terminal_runner
                terminal_result = self.terminal_manager.execute_command(
                    command=command,
                    terminal_id="default"
                )
                
                # Extract information from the result
                output = terminal_result.output
                return_code = terminal_result.return_code
                error = "" if return_code == 0 else output
                
            except Exception as e:
                return {
                    "original_query": user_input,
                    "translated_command": command,
                    "error": f"Command execution error: {str(e)}",
                    "execution_successful": False,
                    "execution_time": time.time() - start_time,
                    "output": "",
                    "return_code": -1
                }
            
            execution_time = time.time() - start_time
            
            # 3. Process output
            try:
                processed_result = self.output_processor.process({
                    "output": output,
                    "error": error,
                    "return_code": return_code,
                    "multimodal_outputs": terminal_result.multimodal_outputs if hasattr(terminal_result, 'multimodal_outputs') else []
                })
                # Extract the processed output as a string for error classification
                processed_output_str = (
                    processed_result.get("processed_output", output) 
                    if isinstance(processed_result.get("processed_output"), str) 
                    else output
                )
            except Exception as e:
                processed_result = {
                    "processed_output": output,
                    "success": return_code == 0 and not error,
                    "error_type": "processing_error",
                    "return_code": return_code,
                    "multimodal_outputs": terminal_result.multimodal_outputs if hasattr(terminal_result, 'multimodal_outputs') else []
                }
                processed_output_str = output
                print(f"Output processing error: {str(e)}")
            
            # 4. Analyze for errors
            try:
                # Create a simplified version for error classification
                error_classifier_input = {
                    "processed_output": processed_output_str,
                    "return_code": return_code,
                    "error_type": processed_result.get("error_type")
                }
                error_analysis = self.error_classifier.classify(error_classifier_input)
            except Exception as e:
                error_analysis = {"has_errors": bool(error), "error_summary": str(e)}
                print(f"Error classification error: {str(e)}")
            
            # 5. Compare with user intent
            comparison = {}
            if self.config.get("llm_comparison_enabled", True):
                try:
                    # Ensure we pass the right format
                    intent_comparison_input = {
                        "processed_output": processed_output_str,
                        "success": return_code == 0 and not error,
                        "error_type": processed_result.get("error_type"),
                        "multimodal_outputs": terminal_result.multimodal_outputs if hasattr(terminal_result, 'multimodal_outputs') else []
                    }
                    comparison = self.llm_comparator.compare(user_input, intent_comparison_input)
                    print(f"Intent comparison: {comparison}")
                except Exception as e:
                    comparison = {"comparison_successful": False, "error": str(e)}
                    print(f"Intent comparison error: {str(e)}")
            
            # 6. Generate AI explanation of errors if any
            error_explanation = {}
            if return_code != 0 or error or error_analysis.get("has_errors", False):
                try:
                    error_explanation = self._generate_error_explanation(
                        user_input, command, processed_result, error_analysis
                    )
                except Exception as e:
                    error_explanation = {
                        "explanation": f"Error analysis failed: {str(e)}",
                        "root_cause": "Error analysis system failure",
                        "fix_steps": ["Retry with a simpler command", "Check system logs for details"]
                    }
                    print(f"Error explanation error: {str(e)}")
            
            # 7. Return comprehensive report
            return {
                "original_query": user_input,
                "translated_command": command,
                "execution_successful": return_code == 0 and not error,
                "execution_time": execution_time,
                "output": processed_output_str,
                "return_code": return_code,
                "error_analysis": error_analysis,
                "intent_comparison": comparison,
                "error_explanation": error_explanation,
                "multimodal_outputs": terminal_result.multimodal_outputs if hasattr(terminal_result, 'multimodal_outputs') else [],
                "raw_result": output
            }
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                "original_query": user_input,
                "error": f"Error handling command: {str(e)}",
                "execution_successful": False
            }
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    def _generate_error_explanation(
        self, 
        user_input: str, 
        command: str, 
        result: Dict[str, Any],
        error_analysis: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Use GPT-4o to generate a detailed explanation of errors and how to fix them."""
        try:
            error_details = result.get("error_type", "unknown_error")
            output = result.get("processed_output", "")
            
            # Prepare context for LLM
            error_classifications = error_analysis.get("classifications", [])
            error_summary = error_analysis.get("error_summary", "No specific errors detected")
            
            # Truncate output for the prompt
            truncated_output = output
            
            prompt = f"""
I need a detailed analysis of a command execution error.

User's original request: "{user_input}"

Translated command: "{command}"

Command output: 
```
{truncated_output}
```

Error type: {error_details}

Error analysis: {error_summary}

Please provide:
1. A clear explanation of what went wrong
2. The likely root cause of the error
3. Step-by-step instructions to fix the issue
4. Alternative approaches if applicable
5. Any additional context or explanations that would help the user

Format your response as JSON with these keys: "explanation", "root_cause", "fix_steps", "alternatives", "additional_context"
"""

            response = client.chat.completions.create(
                model="gpt-4o",  # Using the latest GPT-4o model as requested
                messages=[
                    {"role": "system", "content": "You are an expert in system administration, command line tools, and debugging terminal errors. Provide detailed, accurate, and helpful error explanations with clear steps to fix issues."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"},
                temperature=0.1,
                max_tokens=1500
            )
            
            explanation = response.choices[0].message.content
            try:
                # Try to parse the JSON response
                import json
                return json.loads(explanation)
            except:
                # Fall back to eval if JSON parsing fails (less safe but might work)
                return dict(eval(explanation))
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                "explanation": f"Error generating explanation: {str(e)}",
                "root_cause": "Unknown - failed to analyze",
                "fix_steps": ["Try simplifying the command", "Check for syntax errors"],
                "alternatives": ["Ask for help with a more specific error message"],
                "additional_context": "The error analysis system encountered a problem."
            }

def get_terminal_use_agent() -> TerminalUseAgent:
    """Get or create a terminal use agent."""
    return TerminalUseAgent()

def execute_nl_command(user_query: str, verbose: bool = False) -> Dict[str, Any]:
    """
    High-level function to execute natural language commands and get results with error analysis.
    
    Args:
        user_query: Natural language description of what command to run
        verbose: Whether to print detailed information during execution
    
    Returns:
        Dictionary containing execution results, error analysis, and fix suggestions
    
    Example:
        ```python
        result = execute_nl_command("install tensorflow with pip")
        if result["execution_successful"]:
            print(f"Success! Output: {result['output']}")
        else:
            print(f"Failed: {result['error_explanation']['explanation']}")
            print("How to fix:")
            for step in result['error_explanation']['fix_steps']:
                print(f"- {step}")
        ```
    """
    agent = get_terminal_use_agent()
    
    if verbose:
        logging.info(f"Processing query: {user_query}")
    
    try:
        # Process the command through the agent
        result = agent.handle_command(user_query)
        
        # Print information if verbose mode
        if verbose:
            logging.info(f"\nTranslated to: {result.get('translated_command', 'Translation failed')}")
            if result.get('execution_successful', False):
                logging.info(f"Execution successful (took {result.get('execution_time', 0):.2f}s)")
            else:
                logging.info(f"Execution failed (took {result.get('execution_time', 0):.2f}s)")
                if 'error_explanation' in result:
                    logging.info(f"\nError: {result['error_explanation'].get('explanation', 'Unknown error')}")
                    logging.info("\nSuggested fixes:")
                    for step in result['error_explanation'].get('fix_steps', ['No specific fixes available']):
                        logging.info(f"- {step}")
        
        # Always show command output regardless of verbose setting
        logging.info(f"\nCommand Output:\n{result.get('output', 'No output')}")
        
        return result
    
    except Exception as e:
        error_result = {
            "original_query": user_query,
            "error": f"Error in execute_nl_command: {str(e)}",
            "execution_successful": False,
            "output": "",
            "translated_command": "",
            "error_explanation": {
                "explanation": f"Internal error: {str(e)}",
                "root_cause": "System error in the terminal use agent",
                "fix_steps": ["Report this issue to the developers", "Try a simpler command"],
                "alternatives": ["Use direct terminal commands instead of natural language"],
                "additional_context": "The terminal use agent encountered an unexpected error."
            }
        }
        
        if verbose:
            logging.info(f"\nERROR: {str(e)}")
            import traceback
            traceback.print_exc()
            
        return error_result

if __name__ == "__main__":
    # Example usage of the high-level function
    try:
        print("=== Testing system information query ===")
        # result = execute_nl_command('list all files names in the current directory', verbose=True)
        # print("\nFinal result:", result.get('output', "No output"), "\n\n", result.get('error', 'No error'))


        # result = execute_nl_command("install the oldest mcp js package", verbose=True)
        # print("\nFinal result:", result.get('output', "No output"), "\n\n", result.get('error', 'No error'))
        
        # print("\n=== Testing current directory contents ===")
        # result = execute_nl_command("list files in the current directory", verbose=True)
        # print("\nFinal result:", result.get('output', "No output"), "\n\n", result.get('error', 'No error'))

        
        # print("\n=== Testing date and time ===")
        # result = execute_nl_command("show current date and time", verbose=True)
        # print("\nFinal result:", result.get('output', "No output"), "\n\n", result.get('error', 'No error'))
        
        # print("\n=== Testing a command that might fail ===")
        # result = execute_nl_command("install a non-existent package called thisisnotarealpackage123xyz", verbose=True)
        # print("\nFinal result:", result.get('output', "No output"), "\n\n", result.get('error', 'No error'))

        print("\n=== Testing multimodal output ===")
        result = execute_nl_command("python tests/test_multimodal_graph.py", verbose=True)
        print("\nMultimodal outputs:", result.get('multimodal_outputs', "No multimodal outputs"))

    except Exception as e:
        print(f"Main script error: {str(e)}")
        import traceback
        traceback.print_exc() 