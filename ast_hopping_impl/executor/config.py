"""
Configuration settings for the Executor Agent.

This file contains all configurable parameters for the executor agent,
allowing easy adjustment of behavior without modifying the core code.
"""

# Executor Agent Configuration
EXECUTOR_CONFIG = {
    # Maximum number of iterations the agent will run before stopping
    # Increase this if your agent is stopping too early
    # Decrease this if your agent is running too long
    "max_iterations": 50,  # Increased from 25 to handle complex tasks
    
    # Maximum execution time in seconds (None for no limit)
    # Set this to prevent agents from running indefinitely
    "max_execution_time": 600,  # Increased to 10 minutes timeout
    
    # LLM Configuration
    "llm_model": "o3",
    
    # Verbose output (True to see detailed execution steps)
    "verbose": True,
    
    # Error handling configuration
    "handle_parsing_errors": True,
    
    # Early stopping configuration
    "early_stopping_method": "force",  # Options: "force", "generate"
    
    # Additional execution parameters
    "return_intermediate_steps": True,
}

# AutoTester Configuration (related to executor usage)
AUTOTESTER_CONFIG = {
    # Maximum retry attempts for AutoTesterAgent
    "max_retry_attempts": 3,
    
    # Timeout for individual test runs
    "test_timeout": 60,  # seconds
}

def get_executor_config() -> dict:
    """Get the current executor configuration."""
    return EXECUTOR_CONFIG.copy()

def get_autotester_config() -> dict:
    """Get the current autotester configuration."""
    return AUTOTESTER_CONFIG.copy()

def update_executor_config(**kwargs) -> None:
    """Update executor configuration parameters.
    
    Args:
        **kwargs: Configuration parameters to update
        
    Example:
        update_executor_config(max_iterations=50, max_execution_time=600)
    """
    for key, value in kwargs.items():
        if key in EXECUTOR_CONFIG:
            EXECUTOR_CONFIG[key] = value
            print(f"Updated executor config: {key} = {value}")
        else:
            print(f"Warning: Unknown config parameter: {key}")

def reset_executor_config() -> None:
    """Reset executor configuration to default values."""
    global EXECUTOR_CONFIG
    EXECUTOR_CONFIG = {
        "max_iterations": 50,
        "max_execution_time": 600,
        "llm_model": "o3",
        "verbose": True,
        "handle_parsing_errors": True,
        "early_stopping_method": "force",
        "return_intermediate_steps": True,
    }
    print("Executor configuration reset to defaults")

# Quick configuration presets
PRESETS = {
    "quick": {
        "max_iterations": 20,  # Increased from 10
        "max_execution_time": 240,  # Increased from 120 (4 minutes)
        "verbose": False
    },
    "standard": {
        "max_iterations": 50,  # Increased from 25
        "max_execution_time": 600,  # Increased from 300 (10 minutes)
        "verbose": True
    },
    "extended": {
        "max_iterations": 100,  # Increased from 50
        "max_execution_time": 1200,  # Increased from 600 (20 minutes)
        "verbose": True
    },
    "unlimited": {
        "max_iterations": 200,  # Increased from 100
        "max_execution_time": None,
        "verbose": True
    }
}

def apply_preset(preset_name: str) -> None:
    """Apply a configuration preset.
    
    Args:
        preset_name: Name of the preset to apply ('quick', 'standard', 'extended', 'unlimited')
    """
    if preset_name in PRESETS:
        update_executor_config(**PRESETS[preset_name])
        print(f"Applied preset: {preset_name}")
    else:
        print(f"Unknown preset: {preset_name}. Available presets: {list(PRESETS.keys())}")

def print_current_config() -> None:
    """Print the current configuration settings."""
    print("Current Executor Configuration:")
    print("=" * 40)
    for key, value in EXECUTOR_CONFIG.items():
        print(f"{key:25}: {value}")
    print("=" * 40) 