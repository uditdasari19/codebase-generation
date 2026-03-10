"""
Configuration settings for Active Companion.

This module provides centralized configuration management for all
Active Companion components including thresholds, timing, and behavior.
"""

from dataclasses import dataclass, field
from typing import Dict, Any, Optional
import json
import os
from pathlib import Path


@dataclass
class Settings:
    """
    Configuration settings for Active Companion.
    
    This class contains all configurable parameters for the system,
    with sensible defaults that can be overridden via configuration files
    or environment variables.
    """
    
    # ---------- Idle Detection Settings ---------- #
    
    # Idle time thresholds (seconds)
    min_idle_seconds: float = 3.0
    max_idle_seconds: float = 30.0
    idle_check_interval: float = 1.0
    
    # ---------- Acceptance Rate Settings ---------- #
    
    # Acceptance rate thresholds
    min_acceptance_rate: float = 0.25
    max_acceptance_rate: float = 0.45
    min_suggestions_for_rate: int = 10
    rate_adjustment_factor: float = 0.15
    
    # ---------- Rolling Window Settings ---------- #
    
    # Window duration and limits
    window_duration_minutes: int = 10
    max_recent_commands: int = 20
    max_recent_edits: int = 100
    
    # ---------- Event Collection Settings ---------- #
    
    # Event queue settings
    max_event_queue_size: int = 1000
    event_processing_interval: float = 0.1
    
    # ---------- Struggling Detection Settings ---------- #
    
    # Deletion-to-addition ratio threshold
    struggling_delete_ratio: float = 2.0
    
    # Failed command threshold (in last 5 minutes)
    struggling_failed_commands_threshold: int = 3
    struggling_time_window_minutes: int = 5
    
    # ---------- Logging Settings ---------- #
    
    # Logging configuration
    log_level: str = "INFO"
    log_file: Optional[str] = None
    enable_debug_logging: bool = False
    
    # ---------- Feature Flags ---------- #
    
    # Enable/disable features
    enable_keyboard_monitoring: bool = True
    enable_lsp_monitoring: bool = True
    enable_shell_monitoring: bool = True
    enable_filesystem_monitoring: bool = True
    
    # ---------- Suggestion Settings ---------- #
    
    # Suggestion behavior
    enable_interventions: bool = True
    enable_additions: bool = True
    max_suggestions_per_hour: int = 20
    
    # ---------- Performance Settings ---------- #
    
    # Performance tuning
    thread_pool_size: int = 4
    max_memory_usage_mb: int = 512
    
    # ---------- File Paths ---------- #
    
    # Configuration and data paths
    config_dir: str = "~/.active_companion"
    data_dir: str = "~/.active_companion/data"
    log_dir: str = "~/.active_companion/logs"
    
    def __post_init__(self):
        """Expand user paths after initialization."""
        self.config_dir = os.path.expanduser(self.config_dir)
        self.data_dir = os.path.expanduser(self.data_dir)
        self.log_dir = os.path.expanduser(self.log_dir)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert settings to dictionary."""
        return {
            'min_idle_seconds': self.min_idle_seconds,
            'max_idle_seconds': self.max_idle_seconds,
            'idle_check_interval': self.idle_check_interval,
            'min_acceptance_rate': self.min_acceptance_rate,
            'max_acceptance_rate': self.max_acceptance_rate,
            'min_suggestions_for_rate': self.min_suggestions_for_rate,
            'rate_adjustment_factor': self.rate_adjustment_factor,
            'window_duration_minutes': self.window_duration_minutes,
            'max_recent_commands': self.max_recent_commands,
            'max_recent_edits': self.max_recent_edits,
            'max_event_queue_size': self.max_event_queue_size,
            'event_processing_interval': self.event_processing_interval,
            'struggling_delete_ratio': self.struggling_delete_ratio,
            'struggling_failed_commands_threshold': self.struggling_failed_commands_threshold,
            'struggling_time_window_minutes': self.struggling_time_window_minutes,
            'log_level': self.log_level,
            'log_file': self.log_file,
            'enable_debug_logging': self.enable_debug_logging,
            'enable_keyboard_monitoring': self.enable_keyboard_monitoring,
            'enable_lsp_monitoring': self.enable_lsp_monitoring,
            'enable_shell_monitoring': self.enable_shell_monitoring,
            'enable_filesystem_monitoring': self.enable_filesystem_monitoring,
            'enable_interventions': self.enable_interventions,
            'enable_additions': self.enable_additions,
            'max_suggestions_per_hour': self.max_suggestions_per_hour,
            'thread_pool_size': self.thread_pool_size,
            'max_memory_usage_mb': self.max_memory_usage_mb,
            'config_dir': self.config_dir,
            'data_dir': self.data_dir,
            'log_dir': self.log_dir
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Settings':
        """Create settings from dictionary."""
        return cls(**data)
    
    def update_from_dict(self, data: Dict[str, Any]) -> None:
        """Update settings from dictionary."""
        for key, value in data.items():
            if hasattr(self, key):
                setattr(self, key, value)
    
    def validate(self) -> bool:
        """
        Validate settings for consistency.
        
        Returns:
            True if settings are valid, False otherwise
        """
        errors = []
        
        # Check idle thresholds
        if self.min_idle_seconds >= self.max_idle_seconds:
            errors.append("min_idle_seconds must be less than max_idle_seconds")
        
        if self.min_idle_seconds < 0:
            errors.append("min_idle_seconds must be non-negative")
        
        # Check acceptance rate thresholds
        if self.min_acceptance_rate >= self.max_acceptance_rate:
            errors.append("min_acceptance_rate must be less than max_acceptance_rate")
        
        if not (0 <= self.min_acceptance_rate <= 1):
            errors.append("min_acceptance_rate must be between 0 and 1")
        
        if not (0 <= self.max_acceptance_rate <= 1):
            errors.append("max_acceptance_rate must be between 0 and 1")
        
        # Check struggling thresholds
        if self.struggling_delete_ratio < 0:
            errors.append("struggling_delete_ratio must be non-negative")
        
        if self.struggling_failed_commands_threshold < 0:
            errors.append("struggling_failed_commands_threshold must be non-negative")
        
        # Check queue settings
        if self.max_event_queue_size <= 0:
            errors.append("max_event_queue_size must be positive")
        
        if self.event_processing_interval <= 0:
            errors.append("event_processing_interval must be positive")
        
        if errors:
            raise ValueError(f"Invalid settings: {'; '.join(errors)}")
        
        return True


def load_settings(config_file: Optional[str] = None) -> Settings:
    """
    Load settings from file or create default settings.
    
    Args:
        config_file: Path to configuration file (optional)
        
    Returns:
        Settings object with loaded configuration
    """
    settings = Settings()
    
    # Try to load from specified config file
    if config_file and os.path.exists(config_file):
        try:
            with open(config_file, 'r') as f:
                config_data = json.load(f)
            settings.update_from_dict(config_data)
        except Exception as e:
            print(f"Warning: Could not load config file {config_file}: {e}")
    
    # Try to load from default config location
    else:
        default_config = os.path.join(settings.config_dir, "config.json")
        if os.path.exists(default_config):
            try:
                with open(default_config, 'r') as f:
                    config_data = json.load(f)
                settings.update_from_dict(config_data)
            except Exception as e:
                print(f"Warning: Could not load default config: {e}")
    
    # Validate settings
    try:
        settings.validate()
    except ValueError as e:
        print(f"Warning: Invalid settings, using defaults: {e}")
        settings = Settings()  # Reset to defaults
    
    return settings


def save_settings(settings: Settings, config_file: Optional[str] = None) -> None:
    """
    Save settings to file.
    
    Args:
        settings: Settings object to save
        config_file: Path to configuration file (optional)
    """
    if config_file is None:
        # Create config directory if it doesn't exist
        os.makedirs(settings.config_dir, exist_ok=True)
        config_file = os.path.join(settings.config_dir, "config.json")
    
    # Create directory if it doesn't exist
    os.makedirs(os.path.dirname(config_file), exist_ok=True)
    
    try:
        with open(config_file, 'w') as f:
            json.dump(settings.to_dict(), f, indent=2)
    except Exception as e:
        raise RuntimeError(f"Could not save settings to {config_file}: {e}")


def get_default_config_path() -> str:
    """Get the default configuration file path."""
    config_dir = os.path.expanduser("~/.active_companion")
    return os.path.join(config_dir, "config.json") 