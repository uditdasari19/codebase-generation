"""
Time machine module for codebase snapshots.

This module provides functionality to create and manage snapshots of the codebase
at different points in time, allowing for historical tracking and analysis.
"""

from utils.timemachine.snapshot import (
    get_time_machine,
    create_snapshot,
    list_snapshots,
    restore_snapshot,
    cleanup_old_snapshots,
    index_snapshot,
    index_all_snapshots,
    search_snapshot,
    TimeMachine
)

__all__ = [
    'get_time_machine',
    'create_snapshot',
    'list_snapshots',
    'restore_snapshot',
    'cleanup_old_snapshots',
    'index_snapshot',
    'index_all_snapshots',
    'search_snapshot',
    'TimeMachine'
]