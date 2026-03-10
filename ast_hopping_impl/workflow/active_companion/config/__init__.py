"""
Configuration management for Active Companion.

This module provides configuration settings for:
- Thresholds and timing parameters
- Event collection settings
- Logging and debugging options
"""

from .settings import Settings, load_settings, save_settings

__all__ = ['Settings', 'load_settings', 'save_settings'] 