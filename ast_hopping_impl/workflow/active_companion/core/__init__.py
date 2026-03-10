"""
Core components for Active Companion.

This module contains the fundamental data structures and logic for:
- Rolling window activity tracking
- Idle detection
- Acceptance rate tracking
- Event collection and processing
"""

from .rolling_window import Window, EditStats, ShellCmd
from .idle_detector import IdleDetector
from .acceptance_tracker import AcceptanceTracker
from .event_collector import EventCollector

__all__ = [
    'Window',
    'EditStats', 
    'ShellCmd',
    'IdleDetector',
    'AcceptanceTracker',
    'EventCollector'
] 