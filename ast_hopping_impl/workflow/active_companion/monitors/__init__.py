"""
Event monitors for Active Companion.

This module contains monitors for different event sources:
- Keyboard monitoring (CGEventTapCreate)
- LSP text change monitoring
- Shell command monitoring (zsh hooks)
- Filesystem monitoring (FSEventsStreamCreate)
"""

# These will be implemented in separate files
# from .keyboard_monitor import KeyboardMonitor
# from .lsp_monitor import LSPMonitor
# from .shell_monitor import ShellMonitor
# from .filesystem_monitor import FilesystemMonitor

__all__ = [
    # 'KeyboardMonitor',
    # 'LSPMonitor', 
    # 'ShellMonitor',
    # 'FilesystemMonitor'
] 