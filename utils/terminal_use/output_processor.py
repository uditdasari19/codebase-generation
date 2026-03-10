from typing import Dict, Any, Optional
from rich.console import Console
from rich.syntax import Syntax
import re

class OutputProcessor:
    def __init__(self, config: Dict[str, Any]):
        """Initialize the Output Processor."""
        self.config = config
        self.console = Console()
        
        # Common error patterns
        self.error_patterns = {
            "permission_denied": r"permission denied|not permitted",
            "not_found": r"no such file|not found|does not exist",
            "syntax_error": r"syntax error|invalid syntax|invalid option",
            "resource_error": r"resource temporarily unavailable|resource busy",
        }

    def process(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Process command output and format it according to configuration."""
        output = result.get("output", "")
        error = result.get("error", "")
        return_code = result.get("return_code", -1)

        # Truncate output if it exceeds max size
        if len(output) > self.config['max_output_size']:
            output = output[:self.config['max_output_size']] + "\n... (output truncated)"

        # Process based on output format preference
        if self.config['output_format'] == "brief":
            processed_output = self._process_brief(output, error, return_code)
        else:  # detailed
            processed_output = self._process_detailed(output, error, return_code)

        return {
            "success": return_code == 0,
            "processed_output": processed_output,
            "error_type": self._classify_error(error) if error else None,
            "return_code": return_code
        }

    def _process_brief(self, output: str, error: str, return_code: int) -> str:
        """Process output in brief format."""
        if return_code == 0:
            # Success case - show concise output
            lines = output.strip().split("\n")
            if len(lines) > 5:
                return "\n".join(lines[:5]) + f"\n... ({len(lines)-5} more lines)"
            return output.strip()
        else:
            # Error case - show relevant error message
            error_type = self._classify_error(error)
            return f"Error ({error_type}): {error.split(chr(10))[0]}"

    def _process_detailed(self, output: str, error: str, return_code: int) -> Dict[str, Any]:
        """Process output in detailed format."""
        return {
            "full_output": output,
            "error_message": error,
            "return_code": return_code,
            "error_type": self._classify_error(error) if error else None,
            "output_lines": len(output.split("\n")),
            "has_error": bool(error),
            "formatted_output": self._format_output(output)
        }

    def _classify_error(self, error: str) -> Optional[str]:
        """Classify the type of error based on error patterns."""
        if not error:
            return None
            
        error_lower = error.lower()
        for error_type, pattern in self.error_patterns.items():
            if re.search(pattern, error_lower):
                return error_type
        return "unknown_error"

    def _format_output(self, output: str) -> str:
        """Format output with syntax highlighting if applicable."""
        # Try to detect if output is a listing
        if re.match(r"^total \d+\n", output):
            return str(Syntax(output, "bash", theme="monokai"))
        # Try to detect if output is JSON
        elif output.strip().startswith("{") or output.strip().startswith("["):
            return str(Syntax(output, "json", theme="monokai"))
        # Default formatting
        return output

if __name__ == "__main__":
    # Example usage
    config = {"output_format": "brief", "max_output_size": 1000000}
    processor = OutputProcessor(config)
    result = {
        "output": "file1.txt\nfile2.txt\nfile3.txt",
        "error": "",
        "return_code": 0
    }
    processed = processor.process(result)
    print(processed) 