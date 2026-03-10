"""
Rolling window for tracking user activity and behavior patterns.

This module provides the core data structures for tracking:
- Typing and editing activity
- Shell command execution
- File operations and saves
- Recent activity history
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import deque
from typing import Deque, Tuple, Set, List, Optional
import time


@dataclass
class EditStats:
    """Derived from an LSP-style incremental text change."""
    added: int = 0
    deleted: int = 0


@dataclass
class ShellCmd:
    """Represents a shell command execution with its result."""
    cmd: str
    exit_code: int  # 0 = success
    timestamp: datetime


@dataclass
class Window:
    """
    Rolling window that tracks user activity and behavior patterns.
    
    This class maintains a rolling record of user activity including:
    - Typing and editing patterns
    - Shell command execution
    - File operations
    - Recent activity history
    """
    
    # Typing / editing activity
    chars: int = 0
    lines_added: int = 0
    lines_deleted: int = 0
    
    # Shell activity
    shell_cmds_success: int = 0
    shell_cmds_fail: int = 0
    
    # Saves, files, history
    saves: int = 0
    recent_commands: Deque[ShellCmd] = field(default_factory=lambda: deque(maxlen=20))
    recent_edits: Deque[Tuple[str, int, int]] = field(default_factory=lambda: deque(maxlen=100))
    recent_files: Set[str] = field(default_factory=set)
    
    # Timestamp tracking
    last_evt: datetime = field(default_factory=datetime.utcnow)
    
    # Window configuration
    window_duration: timedelta = field(default_factory=lambda: timedelta(minutes=10))
    
    def __post_init__(self):
        """Initialize the window with proper defaults."""
        self.last_evt = datetime.utcnow()
    
    # ---------- Update hooks ---------- #
    
    def on_key(self, ch: str) -> None:
        """
        Called by the keyboard monitor for every key-down event.
        
        Args:
            ch: The character typed (empty string for non-printing keys)
        """
        if ch:  # ignore non-printing control keys
            self.chars += 1
            self.last_evt = datetime.utcnow()
    
    def on_lsp_change(self, file_path: str, patch: List[dict]) -> None:
        """
        Called by the LSP monitor when the editor sends textDocument/didChange.
        
        Args:
            file_path: Path to the file being modified
            patch: LSP-style incremental text change patch
        """
        stats = self._diff_to_stats(patch)
        self.lines_added += stats.added
        self.lines_deleted += stats.deleted
        
        self.recent_edits.append((file_path, stats.added, stats.deleted))
        if stats.added or stats.deleted:
            self.recent_files.add(file_path)
        
        self.last_evt = datetime.utcnow()
    
    def on_shell_cmd(self, cmd: str, exit_code: int) -> None:
        """
        Called by the shell monitor when a command completes.
        
        Args:
            cmd: The command that was executed
            exit_code: Exit code of the command (0 = success)
        """
        if exit_code == 0:
            self.shell_cmds_success += 1
        else:
            self.shell_cmds_fail += 1
        
        self.recent_commands.append(
            ShellCmd(cmd=cmd, exit_code=exit_code, timestamp=datetime.utcnow())
        )
        self.last_evt = datetime.utcnow()
    
    def on_save(self, file_path: Optional[str] = None) -> None:
        """
        Called by the filesystem monitor when a file is saved.
        
        Args:
            file_path: Path to the file that was saved (optional)
        """
        self.saves += 1
        if file_path:
            self.recent_files.add(file_path)
        self.last_evt = datetime.utcnow()
    
    # ---------- Analytics / heuristics ---------- #
    
    def struggling(self) -> bool:
        """
        Heuristic: user is 'struggling' if they are undoing more than adding,
        OR if there have been multiple failed commands recently.
        
        Returns:
            True if the user appears to be struggling, False otherwise
        """
        # 1. deletion-to-addition ratio
        if self.lines_added == 0:
            delete_ratio = float('inf') if self.lines_deleted else 0
        else:
            delete_ratio = self.lines_deleted / self.lines_added
        
        # 2. recent failed shell commands (last 5 min)
        five_min_ago = datetime.utcnow() - timedelta(minutes=5)
        recent_failures = sum(
            1 for c in self.recent_commands
            if c.exit_code != 0 and c.timestamp > five_min_ago
        )
        
        return delete_ratio > 2 or recent_failures >= 3
    
    def is_idle(self, idle_threshold_seconds: float = 3.0) -> bool:
        """
        Check if the user has been idle for the specified threshold.
        
        Args:
            idle_threshold_seconds: Number of seconds to consider as idle
            
        Returns:
            True if user has been idle, False otherwise
        """
        time_since_last = (datetime.utcnow() - self.last_evt).total_seconds()
        return time_since_last > idle_threshold_seconds
    
    def get_activity_summary(self) -> dict:
        """
        Get a summary of current activity for analysis.
        
        Returns:
            Dictionary containing activity summary
        """
        return {
            'chars_typed': self.chars,
            'lines_added': self.lines_added,
            'lines_deleted': self.lines_deleted,
            'shell_success': self.shell_cmds_success,
            'shell_failures': self.shell_cmds_fail,
            'saves': self.saves,
            'recent_files': list(self.recent_files),
            'is_struggling': self.struggling(),
            'last_activity': self.last_evt.isoformat(),
            'recent_commands_count': len(self.recent_commands),
            'recent_edits_count': len(self.recent_edits)
        }
    
    def reset(self) -> None:
        """
        Reset the window after a suggestion is made (accepted or skipped).
        This prevents the same suggestion from being made repeatedly.
        """
        self.__init__()  # Re-initialize to defaults
    
    # ---------- Helper methods ---------- #
    
    def _diff_to_stats(self, lsp_patch: List[dict]) -> EditStats:
        """
        Convert an incremental-sync patch into line-level counts.
        
        Args:
            lsp_patch: LSP-style incremental text change patch
            
        Returns:
            EditStats object with added/deleted line counts
        """
        added = deleted = 0
        for op in lsp_patch:
            text = op.get("text", "")
            line_delta = text.count("\n")
            if op["type"] == "insert":
                added += line_delta
            elif op["type"] == "delete":
                deleted += line_delta
        return EditStats(added, deleted) 