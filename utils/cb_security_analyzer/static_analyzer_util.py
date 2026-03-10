#!/usr/bin/env python3
"""
semgrep_claude_analyzer.py - A utility that combines Semgrep and Claude for enhanced code analysis.
"""

import argparse
import json
import os
import subprocess
import sys
from typing import Dict, List, Optional, Any

from anthropic import Anthropic  # Using Anthropic's Claude API
import logging

# Configuration
DEFAULT_SEMGREP_CONFIG = "p/security-audit"  # A good starting point for security analysis
DEFAULT_MODEL = "claude-3-opus-20240229"  # You can use other Claude models like claude-3-sonnet or claude-3-haiku

class SemgrepClaudeAnalyzer:
    def __init__(
        self, 
        api_key: str, 
        model: str = DEFAULT_MODEL,
        semgrep_config: str = DEFAULT_SEMGREP_CONFIG,
        max_tokens: int = 4000
    ):
        self.semgrep_config = semgrep_config
        self.model = model
        self.max_tokens = max_tokens
        
        # Setup Claude client
        self.client = Anthropic(api_key=api_key)

    def run_semgrep(self, file_path: str) -> Dict:
        """Run semgrep on the provided file and return the results as a dictionary."""
        try:
            cmd = [
                "semgrep",
                "--config", self.semgrep_config,
                "--json",
                file_path
            ]
            
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
            return json.loads(result.stdout)
        except subprocess.CalledProcessError as e:
            print(f"Error running semgrep: {e}")
            print(f"stderr: {e.stderr}")
            return {"results": []}
        except json.JSONDecodeError:
            print("Error parsing semgrep output")
            return {"results": []}

    def read_file_content(self, file_path: str) -> str:
        """Read and return the content of the specified file."""
        try:
            with open(file_path, 'r') as f:
                return f.read()
        except Exception as e:
            print(f"Error reading file {file_path}: {e}")
            sys.exit(1)

    def analyze_with_claude(self, code: str, semgrep_results: Dict, file_extension: str) -> str:
        """
        Send the code and semgrep results to Claude for enhanced analysis.
        """
        # Format semgrep findings for better Claude understanding
        formatted_findings = self._format_semgrep_findings(semgrep_results)
        
        # Determine language based on file extension
        language = self._determine_language(file_extension)
        
        prompt = f"""<analysis_request>
You are a senior security engineer and code reviewer. Analyze the following {language} code and the Semgrep findings.
Provide an enhanced security and code quality analysis that:

1. Explains each Semgrep finding in detail (severity, potential impact, and how to fix it)
2. Identifies any additional security vulnerabilities or code quality issues that Semgrep might have missed
3. Suggests improvements for code readability, maintainability, and performance
4. Provides a summary of all findings categorized by severity (Critical, High, Medium, Low)

CODE:
```{language}
{code}
```

SEMGREP FINDINGS:
{formatted_findings}
</analysis_request>

<response_format>
Please structure your analysis with the following sections:
1. Executive Summary
2. Semgrep Findings Explained
3. Additional Issues Identified
4. Improvement Recommendations
5. Severity-Based Summary
</response_format>
"""

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            return response.content[0].text
        except Exception as e:
            return f"Error getting analysis from Claude: {str(e)}"

    def _determine_language(self, file_extension: str) -> str:
        """Determine the programming language based on file extension."""
        extension_map = {
            ".py": "python",
            ".js": "javascript",
            ".ts": "typescript",
            ".java": "java",
            ".c": "c",
            ".cpp": "cpp",
            ".go": "go",
            ".rb": "ruby",
            ".php": "php",
            ".cs": "csharp",
            ".swift": "swift",
            ".kt": "kotlin",
            ".rs": "rust",
            ".html": "html",
            ".css": "css",
            ".sh": "bash",
        }
        return extension_map.get(file_extension.lower(), "code")

    def _format_semgrep_findings(self, semgrep_results: Dict) -> str:
        """Format semgrep findings for better Claude consumption."""
        if not semgrep_results.get("results"):
            return "No issues found by Semgrep."
        
        formatted = []
        for idx, finding in enumerate(semgrep_results["results"], 1):
            formatted.append(f"Finding #{idx}:")
            formatted.append(f"  Rule ID: {finding.get('check_id', 'N/A')}")
            formatted.append(f"  Message: {finding.get('extra', {}).get('message', 'N/A')}")
            formatted.append(f"  Severity: {finding.get('extra', {}).get('severity', 'N/A')}")
            formatted.append(f"  Line: {finding.get('start', {}).get('line', 'N/A')}")
            formatted.append(f"  Column: {finding.get('start', {}).get('col', 'N/A')}")
            formatted.append(f"  Code: {finding.get('extra', {}).get('lines', 'N/A')}")
            if 'metadata' in finding.get('extra', {}):
                formatted.append(f"  References:")
                for key, value in finding.get('extra', {}).get('metadata', {}).items():
                    if key.startswith('cwe') or key.startswith('owasp'):
                        formatted.append(f"    - {key}: {value}")
            formatted.append("")
        
        return "\n".join(formatted)

    def analyze_file(self, file_path: str) -> str:
        """
        Main method to analyze a file using both semgrep and Claude.
        """
        # Check if file exists
        if not os.path.isfile(file_path):
            return f"Error: File not found: {file_path}"
        
        # Read file content
        code = self.read_file_content(file_path)
        
        # Get file extension
        _, file_extension = os.path.splitext(file_path)
        
        # Run semgrep analysis
        logging.info(f"Running semgrep analysis on {file_path}...")
        semgrep_results = self.run_semgrep(file_path)
        
        # Run Claude analysis
        logging.info(f"Performing analysis with Claude {self.model}...")
        claude_analysis = self.analyze_with_claude(code, semgrep_results, file_extension)
        
        return claude_analysis

def main():
    parser = argparse.ArgumentParser(description="Analyze code files using Semgrep and Claude")
    parser.add_argument("file", help="Path to the code file to analyze")
    parser.add_argument("--api-key", help="Anthropic API key for Claude", required=True)
    parser.add_argument("--model", help="Claude model to use", default=DEFAULT_MODEL,
                        choices=["claude-3-opus-20240229", "claude-3-sonnet-20240229", 
                                 "claude-3-haiku-20240307", "claude-3-5-sonnet-20240620", 
                                 "claude-3-7-sonnet-20250219"])
    parser.add_argument("--semgrep-config", help="Semgrep ruleset to use", default=DEFAULT_SEMGREP_CONFIG)
    parser.add_argument("--max-tokens", help="Maximum tokens for Claude response", type=int, default=4000)
    parser.add_argument("--output", help="Output file path (default: print to stdout)")
    args = parser.parse_args()

    # Check if ANTHROPIC_API_KEY environment variable is set when API key is not provided
    if not args.api_key and "ANTHROPIC_API_KEY" in os.environ:
        args.api_key = os.environ["ANTHROPIC_API_KEY"]
    
    if not args.api_key:
        print("Error: Anthropic API key is required. Please provide it using --api-key or set the ANTHROPIC_API_KEY environment variable.")
        sys.exit(1)

    analyzer = SemgrepClaudeAnalyzer(
        api_key=args.api_key,
        model=args.model,
        semgrep_config=args.semgrep_config,
        max_tokens=args.max_tokens
    )
    
    analysis = analyzer.analyze_file(args.file)
    print(analysis)
    
    if args.output:
        with open(args.output, 'w') as f:
            f.write(analysis)
        print(f"Analysis written to {args.output}")
    else:
        print("\n===== ANALYSIS RESULTS =====\n")
        print(analysis)

if __name__ == "__main__":
    main()