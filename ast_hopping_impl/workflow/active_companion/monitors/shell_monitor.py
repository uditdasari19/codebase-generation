"""
Shell command monitor that tracks command execution and integrates with the event collector.

This module provides monitoring capabilities for shell command execution,
including command tracking, exit code monitoring, and integration with
the central event collector.
"""

import asyncio
import subprocess
import threading
import time
import logging
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass, field
from datetime import datetime

from ..core.event_collector import EventCollector, EventType


@dataclass
class ShellCommand:
    """Represents a shell command execution."""
    cmd: str
    args: List[str]
    working_dir: Optional[str]
    timestamp: datetime
    pid: Optional[int] = None
    exit_code: Optional[int] = None
    stdout: Optional[str] = None
    stderr: Optional[str] = None
    duration: Optional[float] = None


class ShellMonitor:
    """
    Monitors shell command execution and reports to the event collector.
    
    This class provides capabilities to:
    - Execute shell commands and monitor their progress
    - Track command execution history
    - Report command events to the event collector
    - Handle long-running commands
    """
    
    def __init__(self, event_collector: EventCollector):
        """
        Initialize the shell monitor.
        
        Args:
            event_collector: Event collector instance to report to
        """
        self.event_collector = event_collector
        self.logger = logging.getLogger(__name__)
        
        # Command tracking
        self.active_commands: Dict[int, ShellCommand] = {}
        self.command_history: List[ShellCommand] = []
        self.max_history_size = 100
        
        # Configuration
        self.default_timeout = 30.0  # seconds
        self.enable_logging = True
        
        # Threading
        self.monitor_thread: Optional[threading.Thread] = None
        self.is_running = False
        
        # Callbacks
        self.on_command_start: Optional[Callable[[ShellCommand], None]] = None
        self.on_command_complete: Optional[Callable[[ShellCommand], None]] = None
        self.on_command_error: Optional[Callable[[ShellCommand, Exception], None]] = None
    
    def start(self) -> None:
        """Start the shell monitor."""
        if self.is_running:
            self.logger.warning("Shell monitor is already running")
            return
        
        self.is_running = True
        self.monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True
        )
        self.monitor_thread.start()
        self.logger.info("Shell monitor started")
    
    def stop(self) -> None:
        """Stop the shell monitor."""
        self.is_running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5.0)
        self.logger.info("Shell monitor stopped")
    
    def execute_command(
        self,
        cmd: str,
        args: Optional[List[str]] = None,
        working_dir: Optional[str] = None,
        timeout: Optional[float] = None,
        capture_output: bool = True
    ) -> ShellCommand:
        """
        Execute a shell command and monitor it.
        
        Args:
            cmd: Command to execute
            args: Command arguments
            working_dir: Working directory for command
            timeout: Command timeout in seconds
            capture_output: Whether to capture stdout/stderr
            
        Returns:
            ShellCommand instance representing the execution
        """
        if args is None:
            args = []
        
        if timeout is None:
            timeout = self.default_timeout
        
        # Create command record
        command = ShellCommand(
            cmd=cmd,
            args=args,
            working_dir=working_dir,
            timestamp=datetime.utcnow()
        )
        
        # Execute command
        try:
            if capture_output:
                process = subprocess.Popen(
                    [cmd] + args,
                    cwd=working_dir,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
            else:
                process = subprocess.Popen(
                    [cmd] + args,
                    cwd=working_dir
                )
            
            command.pid = process.pid
            self.active_commands[process.pid] = command
            
            # Report command start
            self.event_collector.on_shell_command(
                f"{cmd} {' '.join(args)}",
                0,  # Exit code 0 for start
                "shell_monitor"
            )
            
            if self.on_command_start:
                self.on_command_start(command)
            
            # Wait for completion
            start_time = time.time()
            stdout, stderr = process.communicate(timeout=timeout)
            end_time = time.time()
            
            command.exit_code = process.returncode
            command.stdout = stdout
            command.stderr = stderr
            command.duration = end_time - start_time
            
            # Report command completion
            self.event_collector.on_shell_command(
                f"{cmd} {' '.join(args)}",
                process.returncode,
                "shell_monitor"
            )
            
            if self.on_command_complete:
                self.on_command_complete(command)
            
            # Log command details
            if self.enable_logging:
                self.logger.info(
                    f"Command completed: {cmd} {' '.join(args)} "
                    f"(exit: {process.returncode}, duration: {command.duration:.2f}s)"
                )
            
        except subprocess.TimeoutExpired:
            command.exit_code = -1
            command.duration = timeout
            command.stderr = "Command timed out"
            
            self.logger.warning(f"Command timed out: {cmd} {' '.join(args)}")
            if self.on_command_error:
                self.on_command_error(command, Exception("Command timed out"))
                
        except Exception as e:
            command.exit_code = -1
            command.stderr = str(e)
            
            self.logger.error(f"Command failed: {cmd} {' '.join(args)} - {e}")
            if self.on_command_error:
                self.on_command_error(command, e)
        
        finally:
            # Clean up
            if command.pid in self.active_commands:
                del self.active_commands[command.pid]
            
            # Add to history
            self._add_to_history(command)
        
        return command
    
    def execute_command_async(
        self,
        cmd: str,
        args: Optional[List[str]] = None,
        working_dir: Optional[str] = None,
        timeout: Optional[float] = None
    ) -> asyncio.Task:
        """
        Execute a shell command asynchronously.
        
        Args:
            cmd: Command to execute
            args: Command arguments
            working_dir: Working directory for command
            timeout: Command timeout in seconds
            
        Returns:
            asyncio.Task for the command execution
        """
        loop = asyncio.get_event_loop()
        return loop.run_in_executor(
            None,
            self.execute_command,
            cmd,
            args,
            working_dir,
            timeout
        )
    
    def get_active_commands(self) -> List[ShellCommand]:
        """Get list of currently active commands."""
        return list(self.active_commands.values())
    
    def get_command_history(self, limit: Optional[int] = None) -> List[ShellCommand]:
        """
        Get command execution history.
        
        Args:
            limit: Maximum number of commands to return
            
        Returns:
            List of recent commands
        """
        if limit is None:
            limit = self.max_history_size
        
        return self.command_history[-limit:]
    
    def clear_history(self) -> None:
        """Clear command execution history."""
        self.command_history.clear()
        self.logger.info("Command history cleared")
    
    def set_callbacks(
        self,
        on_start: Optional[Callable[[ShellCommand], None]] = None,
        on_complete: Optional[Callable[[ShellCommand], None]] = None,
        on_error: Optional[Callable[[ShellCommand, Exception], None]] = None
    ) -> None:
        """
        Set callback functions for command events.
        
        Args:
            on_start: Called when command starts
            on_complete: Called when command completes
            on_error: Called when command fails
        """
        self.on_command_start = on_start
        self.on_command_complete = on_complete
        self.on_command_error = on_error
    
    def _monitor_loop(self) -> None:
        """Main monitoring loop for active commands."""
        while self.is_running:
            try:
                # Check for completed commands
                completed_pids = []
                for pid, command in self.active_commands.items():
                    try:
                        # Check if process is still running
                        process = subprocess.Popen([], stdin=subprocess.PIPE)
                        process.pid = pid
                        process.poll()
                        
                        if process.returncode is not None:
                            completed_pids.append(pid)
                    except (OSError, ValueError):
                        # Process no longer exists
                        completed_pids.append(pid)
                
                # Clean up completed commands
                for pid in completed_pids:
                    if pid in self.active_commands:
                        command = self.active_commands[pid]
                        command.exit_code = -1
                        command.stderr = "Process terminated unexpectedly"
                        
                        self._add_to_history(command)
                        del self.active_commands[pid]
                        
                        self.logger.warning(f"Command terminated unexpectedly: {command.cmd}")
                
                time.sleep(0.1)  # Small delay to prevent busy waiting
                
            except Exception as e:
                self.logger.error(f"Error in monitor loop: {e}")
                time.sleep(1.0)  # Longer delay on error
    
    def _add_to_history(self, command: ShellCommand) -> None:
        """Add command to history, maintaining size limit."""
        self.command_history.append(command)
        
        if len(self.command_history) > self.max_history_size:
            self.command_history.pop(0)
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the shell monitor.
        
        Returns:
            Dictionary with shell monitor statistics
        """
        return {
            'is_running': self.is_running,
            'active_commands': len(self.active_commands),
            'history_size': len(self.command_history),
            'max_history_size': self.max_history_size,
            'default_timeout': self.default_timeout,
            'enable_logging': self.enable_logging
        } 