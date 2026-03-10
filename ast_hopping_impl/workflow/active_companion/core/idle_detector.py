"""
Idle detection and suggestion timing logic.

This module combines idle time detection with struggling pattern recognition
to determine optimal moments for making suggestions to the user.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from .rolling_window import Window
from .acceptance_tracker import AcceptanceTracker


@dataclass
class IdleDetector:
    """
    Detects when the user is idle and potentially ready for suggestions.
    
    This class combines idle time detection with struggling pattern recognition
    and adaptive thresholds to determine optimal suggestion timing.
    """
    
    window: Window
    acceptance_tracker: AcceptanceTracker
    
    # Configuration
    min_idle_seconds: float = 3.0
    max_idle_seconds: float = 30.0  # Don't suggest if idle too long
    check_interval_seconds: float = 1.0
    
    def __post_init__(self):
        """Initialize the detector with default values."""
        self.last_check = datetime.utcnow()
    
    def should_suggest(self) -> bool:
        """
        Determine if a suggestion should be made based on current state.
        
        Returns:
            True if a suggestion should be made, False otherwise
        """
        # Check if user is idle
        is_idle = self._is_user_idle()
        
        # Check if user is struggling
        is_struggling = self.window.struggling()
        
        # Use acceptance tracker to determine if we should suggest
        return self.acceptance_tracker.should_make_suggestion(is_idle, is_struggling)
    
    def get_suggestion_context(self) -> Dict[str, Any]:
        """
        Get context information for making suggestions.
        
        Returns:
            Dictionary with context information for suggestion generation
        """
        return {
            'is_idle': self._is_user_idle(),
            'is_struggling': self.window.struggling(),
            'idle_duration': self._get_idle_duration(),
            'activity_summary': self.window.get_activity_summary(),
            'acceptance_rate': self.acceptance_tracker.get_acceptance_rate(),
            'current_thresholds': self.acceptance_tracker.get_current_thresholds(),
            'recent_activity': self._get_recent_activity_summary()
        }
    
    def get_idle_status(self) -> Dict[str, Any]:
        """
        Get detailed idle status information.
        
        Returns:
            Dictionary with idle status details
        """
        idle_duration = self._get_idle_duration()
        is_idle = self._is_user_idle()
        is_struggling = self.window.struggling()
        
        return {
            'is_idle': is_idle,
            'idle_duration_seconds': idle_duration,
            'is_struggling': is_struggling,
            'last_activity': self.window.last_evt.isoformat(),
            'time_since_last_activity': idle_duration,
            'should_suggest': self.should_suggest(),
            'acceptance_rate': self.acceptance_tracker.get_acceptance_rate(),
            'current_thresholds': self.acceptance_tracker.get_current_thresholds()
        }
    
    def update_last_check(self) -> None:
        """Update the last check timestamp."""
        self.last_check = datetime.utcnow()
    
    def get_detection_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the detection system.
        
        Returns:
            Dictionary with detection statistics
        """
        return {
            'idle_status': self.get_idle_status(),
            'window_stats': self.window.get_activity_summary(),
            'acceptance_stats': self.acceptance_tracker.get_suggestion_stats(),
            'configuration': {
                'min_idle_seconds': self.min_idle_seconds,
                'max_idle_seconds': self.max_idle_seconds,
                'check_interval_seconds': self.check_interval_seconds
            }
        }
    
    # ---------- Private methods ---------- #
    
    def _is_user_idle(self) -> bool:
        """
        Check if the user is currently idle.
        
        Returns:
            True if user is idle, False otherwise
        """
        idle_duration = self._get_idle_duration()
        
        # User is idle if they've been inactive for the minimum threshold
        # but not for too long (they might have walked away)
        return self.min_idle_seconds <= idle_duration <= self.max_idle_seconds
    
    def _get_idle_duration(self) -> float:
        """
        Get the duration since the last user activity.
        
        Returns:
            Duration in seconds since last activity
        """
        time_since_last = (datetime.utcnow() - self.window.last_evt).total_seconds()
        return time_since_last
    
    def _get_recent_activity_summary(self) -> Dict[str, Any]:
        """
        Get a summary of recent activity for context.
        
        Returns:
            Dictionary with recent activity summary
        """
        # Get recent commands (last 5 minutes)
        five_min_ago = datetime.utcnow() - timedelta(minutes=5)
        recent_commands = [
            cmd for cmd in self.window.recent_commands
            if cmd.timestamp > five_min_ago
        ]
        
        # Get recent edits (last 5 minutes)
        recent_edits = [
            edit for edit in self.window.recent_edits
            if len(edit) >= 3  # Ensure we have the timestamp
        ]
        
        return {
            'recent_commands': [
                {
                    'cmd': cmd.cmd,
                    'exit_code': cmd.exit_code,
                    'timestamp': cmd.timestamp.isoformat()
                }
                for cmd in recent_commands
            ],
            'recent_edits': [
                {
                    'file': edit[0],
                    'lines_added': edit[1],
                    'lines_deleted': edit[2]
                }
                for edit in recent_edits
            ],
            'recent_files': list(self.window.recent_files),
            'total_activity': {
                'chars_typed': self.window.chars,
                'lines_added': self.window.lines_added,
                'lines_deleted': self.window.lines_deleted,
                'shell_success': self.window.shell_cmds_success,
                'shell_failures': self.window.shell_cmds_fail,
                'saves': self.window.saves
            }
        } 