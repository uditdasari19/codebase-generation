"""
Helper utilities for Active Companion.

This module provides common utility functions used across
the Active Companion system.
"""

import json
import logging
import os
from datetime import datetime, timedelta
from typing import Any, Dict, Optional


def setup_logging(
    level: str = "INFO",
    log_file: Optional[str] = None,
    enable_debug: bool = False
) -> logging.Logger:
    """
    Set up logging configuration for Active Companion.
    
    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR)
        log_file: Path to log file (optional)
        enable_debug: Whether to enable debug logging
        
    Returns:
        Configured logger instance
    """
    # Create logger
    logger = logging.getLogger("active_companion")
    logger.setLevel(logging.DEBUG if enable_debug else getattr(logging, level.upper()))
    
    # Clear existing handlers
    logger.handlers.clear()
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # File handler (if specified)
    if log_file:
        try:
            # Create log directory if it doesn't exist
            os.makedirs(os.path.dirname(log_file), exist_ok=True)
            
            file_handler = logging.FileHandler(log_file)
            file_handler.setLevel(logging.DEBUG if enable_debug else logging.INFO)
            file_handler.setFormatter(formatter)
            logger.addHandler(file_handler)
        except Exception as e:
            logger.warning(f"Could not set up file logging to {log_file}: {e}")
    
    return logger


def format_duration(seconds: float) -> str:
    """
    Format a duration in seconds to a human-readable string.
    
    Args:
        seconds: Duration in seconds
        
    Returns:
        Formatted duration string
    """
    if seconds < 60:
        return f"{seconds:.1f}s"
    elif seconds < 3600:
        minutes = seconds / 60
        return f"{minutes:.1f}m"
    else:
        hours = seconds / 3600
        return f"{hours:.1f}h"


def safe_json_dumps(obj: Any, default: Any = None) -> str:
    """
    Safely serialize an object to JSON, handling non-serializable types.
    
    Args:
        obj: Object to serialize
        default: Default value for non-serializable objects
        
    Returns:
        JSON string representation
    """
    def json_serializer(obj):
        if isinstance(obj, datetime):
            return obj.isoformat()
        elif isinstance(obj, timedelta):
            return obj.total_seconds()
        elif hasattr(obj, '__dict__'):
            return obj.__dict__
        else:
            return str(obj)
    
    try:
        return json.dumps(obj, default=json_serializer, indent=2)
    except Exception as e:
        return f"Error serializing object: {e}"


def ensure_directory(path: str) -> None:
    """
    Ensure a directory exists, creating it if necessary.
    
    Args:
        path: Directory path to ensure exists
    """
    os.makedirs(path, exist_ok=True)


def get_timestamp() -> str:
    """
    Get current timestamp in ISO format.
    
    Returns:
        Current timestamp as ISO string
    """
    return datetime.utcnow().isoformat()


def parse_timestamp(timestamp_str: str) -> datetime:
    """
    Parse an ISO timestamp string.
    
    Args:
        timestamp_str: ISO timestamp string
        
    Returns:
        Parsed datetime object
    """
    return datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))


def is_valid_file_path(path: str) -> bool:
    """
    Check if a file path is valid.
    
    Args:
        path: File path to validate
        
    Returns:
        True if path is valid, False otherwise
    """
    try:
        # Check if path is absolute or relative
        if os.path.isabs(path):
            # For absolute paths, check if parent directory exists
            parent = os.path.dirname(path)
            return os.path.exists(parent) or os.access(parent, os.W_OK)
        else:
            # For relative paths, assume they're valid
            return True
    except Exception:
        return False 