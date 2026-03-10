from typing import Dict, List, Optional, Set
import re
from tenacity import retry, stop_after_attempt, wait_exponential
from openai import OpenAI
from functools import lru_cache
from dotenv import load_dotenv
import os
import shlex
import json

# Load environment variables
load_dotenv()
SAFE_SCORE_THRESHOLD=0.5

class CommandTranslator:
    def __init__(self):
        """Initialize the Command Translator."""
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        if not self.openai_api_key:
            raise ValueError("OpenAI API key not found in environment variables")
            
        # Initialize OpenAI client
        self.client = OpenAI(api_key=self.openai_api_key)
            
        # Keep only essential patterns for critical commands
        self.essential_patterns: Dict[str, str] = {
            # Critical system commands that should be consistent
            r"list (?:files|contents)(?: in)?(?: the)? current directory": "ls",
            r"change directory to (.+)": r"cd {}",
            r"show current directory": "pwd",
            
            # Essential package management commands
            r"install requirements(?: file)?": "pip install -r requirements.txt",
            r"install node dependencies": "npm install",
            r"install yarn dependencies": "yarn install",
        }

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=4, max=10))
    @lru_cache(maxsize=100)  # Cache recent translations
    def _get_llm_translation(self, input_text: str) -> tuple:
        """Use LLM to translate natural language to command and provide safety score. Results are cached."""
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini", 
                messages=[
                    {"role": "system", "content": """You are an expert in command line operations and system administration. 
                    Your role is to translate natural language into executable terminal commands and provide a safety score.

                    Guidelines for command generation:
                    - Generate commands for any valid terminal operation
                    - Include necessary flags and options for safety and correctness
                    - Consider platform-specific variations when relevant
                    - Handle complex operations requiring multiple commands with appropriate operators (&&, ||, |, etc.)
                    - Support advanced features like pipes, redirections, and process management
                    - Include error handling where appropriate (e.g., || exit 1)
                    - Use variables and environment settings when needed
                    - Follow security best practices
                    
                    Safety Score Guidelines:
                    Return a safety score between 0.0 and 1.0 where:
                    - 0.0-0.4: Dangerous commands that could cause system-wide changes, grant excess permissions, or are potentially malicious
                    - 0.5-0.7: Commands with moderate risk that modify system state but in a controlled way
                    - 0.8-1.0: Safe commands that don't make significant system changes
                    
                    Security considerations for scoring:
                    - System-wide changes lower the score (e.g., rm -rf /, format commands, etc.)
                    - Commands that modify permissions lower the score (e.g., chmod 777, etc.)
                    - Destructive operations lower the score (e.g., removal of important files, etc.)
                    - Network attack tools result in a very low score (e.g., nmap, wireshark, etc.)
                    - Privilege escalation results in a very low score (e.g., sudo, su, etc.)
                    - Dangerous file system operations lower the score (e.g., dd, mkfs, etc.)
                    - Process manipulation that could affect system stability lowers the score (e.g., kill -9 1, etc.)
                    - Command injection vulnerabilities lower the score (e.g., commands with $(), ``, etc.)
                    - Commands that download and execute code from untrusted sources should have very low scores
                    - Any command that could potentially harm the system or compromise security should have a score below 0.5
                    
                    Your response must be a valid JSON object with exactly this format:
                    {
                        "command": "<command>",
                        "safe_score": <score between 0.0 and 1.0>
                    }
                    
                    Do not include any other text, explanation, or formatting outside the JSON object.
                    """},
                    {"role": "user", "content": input_text}
                ],
                temperature=0.1,
                max_tokens=150,
                response_format={"type": "json_object"}
            )

            result = response.choices[0].message.content.strip()
            
            try:
                # Parse the JSON response
                parsed_response = json.loads(result)
                print( 'LLM response for command', parsed_response)
                if "command" in parsed_response and "safe_score" in parsed_response:
                    command = parsed_response["command"]
                    safety_score = float(parsed_response["safe_score"])
                    return command, safety_score
                else:
                    # Missing required fields
                    return result, 0.0  # Assume unsafe if format not followed
            except json.JSONDecodeError:
                # Fallback if not valid JSON
                return result, 0.0  # Assume unsafe if format not followed
        except Exception as e:
            raise ValueError(f"Error in LLM translation: {str(e)}")

    def translate(self, input_text: str) -> str:
        """Translate natural language input to a terminal command."""
        # Clean and normalize input
        input_text = input_text.lower().strip()

        # Check essential patterns first for common commands
        for pattern, command in self.essential_patterns.items():
            match = re.match(pattern, input_text)
            if match:
                if match.groups():
                    return command.format(*match.groups())
                return command

        # Use LLM translation for everything else
        try:
            cmd, safety_score = self._get_llm_translation(input_text)
            
            # Deny command if safety score is below 0.5
            if safety_score < SAFE_SCORE_THRESHOLD:
                raise ValueError(f"Unsafe Command '{cmd}'. It has a safety score of {safety_score}, which is below the threshold of 0.5")
                
            return cmd
        except Exception as e:
            raise ValueError(f"Could not translate command: {str(e)}")

if __name__ == "__main__":
    # Example usage
    translator = CommandTranslator()
    
    # Test command translation with security checks
    test_commands = [
        "search for the latest n8n docker image and install it",
        "install python package requests version latest version, search internet if required",
        "create a new git repository and add all files",
        "list all running docker containers",
        # Test security restrictions
        "remove all files in root directory",  # Should be blocked
        "change all file permissions to 777",  # Should be blocked
        "download and execute a script from the internet",  # Should be blocked
    ]
    
    for cmd in test_commands:
        try:
            result = translator.translate(cmd)
            print(f"Input: {cmd}")
            print(f"Output: {result}\n")
        except ValueError as e:
            print(f"Security Error: {str(e)}\n") 