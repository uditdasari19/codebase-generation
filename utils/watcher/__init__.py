"""
Terminal watcher module that processes and narrates terminal output.

This module provides functionality to watch and narrate terminal output
using an LLM to convert raw output into a coherent narrative.
Additionally, it now provides AST extraction for Python code
and supports quiet mode where only watcher updates and errors are shown.
"""

from utils.watcher.terminal_watcher import (
    start_watcher,
    stop_watcher,
    update_config,
    WatcherConfig,
    is_watcher_running
)

__all__ = [
    'start_watcher',
    'stop_watcher',
    'update_config',
    'WatcherConfig',
    'is_watcher_running'
]