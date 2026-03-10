"""
Shared codebase exploration tools for LangGraph executors

This module provides command-line style tools (ls, cat, grep, find, etc.) 
for exploring codebases that can be used by both the planning agent 
and autonomous step executor.
"""

import os
import platform
import subprocess
from dataclasses import dataclass
from typing import Optional, Dict, Any, List
from pathlib import Path


@dataclass 
class ToolResult:
    """Result from a tool execution"""
    success: bool
    output: str
    error: str = ""
    exit_code: int = 0


class CodebaseTools:
    """Command-line style tools for codebase exploration"""
    
    def __init__(self, codebase_path: str):
        self.codebase_path = codebase_path
        self.is_windows = platform.system() == "Windows"
        
    async def ls(self, path: str = "", options: str = "") -> ToolResult:
        """List directory contents"""
        target_path = os.path.join(self.codebase_path, path) if path else self.codebase_path
        
        try:
            if self.is_windows:
                cmd = ["dir"]
                if "/a" not in options:
                    cmd.append("/b")  # Bare format by default
                if options:
                    cmd.append(options)
                cmd.append(target_path)
            else:
                cmd = ["ls"]
                # Parse options properly
                if options:
                    for opt in options.split():
                        if opt.startswith('-'):
                            cmd.append(opt)
                cmd.append(target_path)
                
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            return ToolResult(
                success=result.returncode == 0,
                output=result.stdout,
                error=result.stderr,
                exit_code=result.returncode
            )
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))
    
    async def grep(self, pattern: str, path: str = ".", options: str = "-r") -> ToolResult:
        """Search for patterns in files"""
        target_path = os.path.join(self.codebase_path, path) if path != "." else self.codebase_path
        
        try:
            if self.is_windows:
                # Use findstr on Windows with proper option translation
                cmd = ["findstr"]
                
                # Translate Unix grep options to Windows findstr options
                show_line_numbers = False
                case_insensitive = False
                recursive = True  # Default recursive
                
                if options:
                    if "-n" in options:
                        show_line_numbers = True
                    if "-i" in options:
                        case_insensitive = True
                    if "-r" in options or "-R" in options:
                        recursive = True
                
                # Add Windows-specific options
                if show_line_numbers:
                    cmd.append("/n")
                if case_insensitive:
                    cmd.append("/i")
                if recursive:
                    cmd.append("/s")
                
                # Add pattern and search path
                cmd.extend([pattern, f"{target_path}\\*.*"])
                
            else:
                cmd = ["grep"]
                # Parse options correctly - split on spaces and add each option
                if options:
                    for opt in options.split():
                        if opt.startswith('-'):
                            cmd.append(opt)
                cmd.append(pattern)
                cmd.append(target_path)
                
            print(f"   🔍 Executing: {' '.join(cmd)}")
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            
            # Handle the case where pattern is not found (exit code 1 is normal for grep/findstr)
            if result.returncode == 1 and not result.stderr:
                return ToolResult(
                    success=True,
                    output="No matches found",
                    error="",
                    exit_code=result.returncode
                )
            
            return ToolResult(
                success=result.returncode == 0,
                output=result.stdout,
                error=result.stderr,
                exit_code=result.returncode
            )
        except Exception as e:
            print(f"   ⚠️ External command failed: {e}, falling back to Python implementation")
            # Fallback to Python-based search
            return await self._python_grep_fallback(pattern, target_path, options)
    
    async def cat(self, file_path: str, lines: Optional[int] = None) -> ToolResult:
        """Read file contents - intelligently handles file size and line limits"""
        target_path = os.path.join(self.codebase_path, file_path)
        
        try:
            # Check file size first
            file_size = os.path.getsize(target_path)
            is_large_file = file_size > 50000  # 50KB threshold
            
            with open(target_path, 'r', encoding='utf-8', errors='ignore') as f:
                if lines:
                    # Explicitly requested line limit
                    content = []
                    for i, line in enumerate(f):
                        if i >= lines:
                            break
                        content.append(line)
                    output = ''.join(content)
                    print(f"   📄 Read first {lines} lines of {file_path}")
                elif is_large_file:
                    # Auto-limit large files to prevent overwhelming output
                    content = []
                    for i, line in enumerate(f):
                        if i >= 200:  # Default limit for large files
                            content.append(f"\n... [File truncated at 200 lines. Use 'cat {file_path} 500' for more lines] ...")
                            break
                        content.append(line)
                    output = ''.join(content)
                    print(f"   📄 Read first 200 lines of large file {file_path} (auto-truncated)")
                else:
                    # Read full small file
                    output = f.read()
                    print(f"   📄 Read full content of {file_path} ({file_size} bytes)")
            
            return ToolResult(success=True, output=output)
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))
    
    async def find(self, name_pattern: str = "", file_type: str = "", path: str = ".") -> ToolResult:
        """Find files by name or type"""
        target_path = os.path.join(self.codebase_path, path) if path and path != "." else self.codebase_path
        
        # Ensure target path exists
        if not os.path.exists(target_path):
            return ToolResult(success=False, output="", error=f"Path does not exist: {target_path}")
        
        try:
            if self.is_windows:
                cmd = ["dir", "/s", "/b"]
                if name_pattern:
                    # Handle wildcards properly for Windows
                    if not name_pattern.startswith('*') and not name_pattern.endswith('*'):
                        name_pattern = f"*{name_pattern}*"
                    cmd.append(name_pattern)
                cmd.append(target_path)
            else:
                cmd = ["find", target_path]
                if name_pattern:
                    # Ensure name pattern has wildcards for proper matching
                    if not name_pattern.startswith('*') and not name_pattern.endswith('*'):
                        name_pattern = f"*{name_pattern}*"
                    cmd.extend(["-name", name_pattern])
                if file_type:
                    cmd.extend(["-type", file_type])
                    
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
            return ToolResult(
                success=result.returncode == 0,
                output=result.stdout,
                error=result.stderr,
                exit_code=result.returncode
            )
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))
    
    async def head(self, file_path: str, lines: int = 10) -> ToolResult:
        """Get first N lines of a file"""
        return await self.cat(file_path, lines=lines)
    
    async def wc(self, file_path: str, options: str = "-l") -> ToolResult:
        """Count lines, words, or characters in file"""
        target_path = os.path.join(self.codebase_path, file_path)
        
        try:
            with open(target_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                
            if "-l" in options:
                count = len(content.splitlines())
                output = f"{count} {file_path}"
            elif "-w" in options:
                count = len(content.split())
                output = f"{count} {file_path}"
            elif "-c" in options:
                count = len(content)
                output = f"{count} {file_path}"
            else:
                lines = len(content.splitlines())
                words = len(content.split())
                chars = len(content)
                output = f"{lines} {words} {chars} {file_path}"
                
            return ToolResult(success=True, output=output)
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))
            
    async def tree(self, path: str = ".", max_depth: int = 3) -> ToolResult:
        """Show directory tree structure (custom implementation)"""
        target_path = os.path.join(self.codebase_path, path) if path and path != "." else self.codebase_path
        
        try:
            output_lines = []
            
            def _tree_recursive(dir_path: str, prefix: str = "", depth: int = 0):
                if depth > max_depth:
                    return
                    
                try:
                    items = sorted(os.listdir(dir_path))
                    dirs = [item for item in items if os.path.isdir(os.path.join(dir_path, item))]
                    files = [item for item in items if os.path.isfile(os.path.join(dir_path, item))]
                    
                    # Show directories first
                    for i, dirname in enumerate(dirs):
                        is_last = (i == len(dirs) - 1) and len(files) == 0
                        connector = "└── " if is_last else "├── "
                        output_lines.append(f"{prefix}{connector}{dirname}/")
                        
                        new_prefix = prefix + ("    " if is_last else "│   ")
                        _tree_recursive(os.path.join(dir_path, dirname), new_prefix, depth + 1)
                    
                    # Show files
                    for i, filename in enumerate(files):
                        is_last = i == len(files) - 1
                        connector = "└── " if is_last else "├── "
                        output_lines.append(f"{prefix}{connector}{filename}")
                        
                except PermissionError:
                    output_lines.append(f"{prefix}└── [Permission Denied]")
            
            output_lines.append(os.path.basename(target_path) + "/")
            _tree_recursive(target_path)
            
            return ToolResult(success=True, output="\n".join(output_lines))
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))
    
    async def _python_grep_fallback(self, pattern: str, target_path: str, options: str) -> ToolResult:
        """Python-based grep fallback when external commands fail"""
        try:
            matches = []
            show_line_numbers = "-n" in options
            case_insensitive = "-i" in options
            
            # Prepare pattern for matching
            search_pattern = pattern.lower() if case_insensitive else pattern
            
            # Walk through directory recursively
            for root, dirs, files in os.walk(target_path):
                for file in files:
                    # Only search in text files (simple heuristic)
                    if file.endswith(('.py', '.txt', '.md', '.json', '.yaml', '.yml', '.js', '.ts', '.html', '.css')):
                        file_path = os.path.join(root, file)
                        try:
                            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                                for line_num, line in enumerate(f, 1):
                                    search_line = line.lower() if case_insensitive else line
                                    if search_pattern in search_line:
                                        # Format output similar to grep
                                        relative_path = os.path.relpath(file_path, self.codebase_path)
                                        if show_line_numbers:
                                            matches.append(f"{relative_path}:{line_num}:{line.rstrip()}")
                                        else:
                                            matches.append(f"{relative_path}:{line.rstrip()}")
                        except Exception:
                            # Skip files that can't be read
                            continue
            
            output = "\n".join(matches) if matches else "No matches found"
            return ToolResult(
                success=True,
                output=output,
                error="",
                exit_code=0
            )
        except Exception as e:
            return ToolResult(success=False, output="", error=f"Python grep fallback failed: {str(e)}")
    
    def extract_files_from_output(self, output: str, tool_name: str) -> List[str]:
        """Extract file paths from tool output"""
        files = []
        if not output:
            return files
            
        lines = output.strip().split('\n')
        
        if tool_name == "ls":
            for line in lines:
                line = line.strip()
                if line and not line.startswith('total'):
                    # Remove ls -la prefixes (permissions, etc.)
                    parts = line.split()
                    if len(parts) > 0:
                        filename = parts[-1]  # Last part is filename
                        if filename not in ['.', '..']:
                            files.append(filename)
        elif tool_name == "find":
            for line in lines:
                line = line.strip()
                if line and os.path.isfile(os.path.join(self.codebase_path, line)):
                    files.append(line)
        elif tool_name == "tree":
            for line in lines:
                # Extract filenames from tree output
                if "──" in line and not line.endswith("/"):
                    filename = line.split("──")[-1].strip()
                    if filename:
                        files.append(filename)
                        
        return files 