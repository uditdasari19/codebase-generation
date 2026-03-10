"""
Central event collector that aggregates events from multiple sources.

This module provides a central aggregator that collects events from:
- Keyboard monitoring
- LSP text changes
- Shell command execution
- File system operations

It then feeds these events to the rolling window for analysis.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Callable, Dict, Any, List
from enum import Enum
import asyncio
import threading
import queue
import logging

from .rolling_window import Window


class EventType(Enum):
    """Types of events that can be collected."""
    KEYBOARD = "keyboard"
    LSP_CHANGE = "lsp_change"
    SHELL_CMD = "shell_cmd"
    FILE_SAVE = "file_save"
    IDLE_CHECK = "idle_check"


@dataclass
class Event:
    """Represents a single event from any source."""
    type: EventType
    timestamp: datetime
    data: Dict[str, Any]
    source: str


@dataclass
class EventCollector:
    """
    Central event collector that aggregates events from multiple sources.
    
    This class provides a central point for collecting events from various
    monitoring sources and feeding them to the rolling window for analysis.
    """
    
    window: Window
    
    # Event processing
    event_queue: queue.Queue = field(default_factory=queue.Queue)
    processing_thread: Optional[threading.Thread] = None
    is_running: bool = False
    
    # Event handlers
    event_handlers: Dict[EventType, List[Callable]] = field(default_factory=dict)
    
    # Configuration
    max_queue_size: int = 1000
    processing_interval: float = 0.1  # seconds
    
    # Logging
    logger: Optional[logging.Logger] = None
    
    def __post_init__(self):
        """Initialize the event collector."""
        self.logger = logging.getLogger(__name__)
        self._setup_event_handlers()
    
    def start(self) -> None:
        """Start the event collector processing thread."""
        if self.is_running:
            self.logger.warning("Event collector is already running")
            return
        
        self.is_running = True
        self.processing_thread = threading.Thread(
            target=self._process_events,
            daemon=True
        )
        self.processing_thread.start()
        self.logger.info("Event collector started")
    
    def stop(self) -> None:
        """Stop the event collector processing thread."""
        self.is_running = False
        if self.processing_thread:
            self.processing_thread.join(timeout=5.0)
        self.logger.info("Event collector stopped")
    
    def add_event(self, event_type: EventType, data: Dict[str, Any], source: str = "unknown") -> None:
        """
        Add an event to the processing queue.
        
        Args:
            event_type: Type of event
            data: Event data
            source: Source of the event
        """
        if self.event_queue.qsize() >= self.max_queue_size:
            self.logger.warning("Event queue is full, dropping oldest event")
            try:
                self.event_queue.get_nowait()  # Remove oldest event
            except queue.Empty:
                pass
        
        event = Event(
            type=event_type,
            timestamp=datetime.utcnow(),
            data=data,
            source=source
        )
        
        self.event_queue.put(event)
    
    def register_handler(self, event_type: EventType, handler: Callable) -> None:
        """
        Register a handler for a specific event type.
        
        Args:
            event_type: Type of event to handle
            handler: Function to call when event is received
        """
        if event_type not in self.event_handlers:
            self.event_handlers[event_type] = []
        self.event_handlers[event_type].append(handler)
    
    # ---------- Convenience methods for different event types ---------- #
    
    def on_keyboard_event(self, char: str, source: str = "keyboard") -> None:
        """
        Handle keyboard events.
        
        Args:
            char: Character typed (empty string for non-printing keys)
            source: Source of the keyboard event
        """
        self.add_event(
            EventType.KEYBOARD,
            {'char': char},
            source
        )
    
    def on_lsp_change(self, file_path: str, patch: List[Dict[str, Any]], source: str = "lsp") -> None:
        """
        Handle LSP text change events.
        
        Args:
            file_path: Path to the file being modified
            patch: LSP-style incremental text change patch
            source: Source of the LSP event
        """
        self.add_event(
            EventType.LSP_CHANGE,
            {'file_path': file_path, 'patch': patch},
            source
        )
    
    def on_shell_command(self, cmd: str, exit_code: int, source: str = "shell") -> None:
        """
        Handle shell command execution events.
        
        Args:
            cmd: Command that was executed
            exit_code: Exit code of the command
            source: Source of the shell event
        """
        self.add_event(
            EventType.SHELL_CMD,
            {'cmd': cmd, 'exit_code': exit_code},
            source
        )
    
    def on_file_save(self, file_path: Optional[str] = None, source: str = "filesystem") -> None:
        """
        Handle file save events.
        
        Args:
            file_path: Path to the file that was saved (optional)
            source: Source of the filesystem event
        """
        self.add_event(
            EventType.FILE_SAVE,
            {'file_path': file_path},
            source
        )
    
    def on_idle_check(self, idle_duration: float, source: str = "idle_detector") -> None:
        """
        Handle idle check events.
        
        Args:
            idle_duration: Duration of idle time in seconds
            source: Source of the idle check
        """
        self.add_event(
            EventType.IDLE_CHECK,
            {'idle_duration': idle_duration},
            source
        )
    
    # ---------- Private methods ---------- #
    
    def _setup_event_handlers(self) -> None:
        """Set up default event handlers."""
        # Register default handlers for each event type
        self.register_handler(EventType.KEYBOARD, self._handle_keyboard_event)
        self.register_handler(EventType.LSP_CHANGE, self._handle_lsp_change)
        self.register_handler(EventType.SHELL_CMD, self._handle_shell_command)
        self.register_handler(EventType.FILE_SAVE, self._handle_file_save)
        self.register_handler(EventType.IDLE_CHECK, self._handle_idle_check)
    
    def _process_events(self) -> None:
        """Process events from the queue."""
        while self.is_running:
            try:
                # Get event with timeout to allow checking is_running
                event = self.event_queue.get(timeout=self.processing_interval)
                self._handle_event(event)
            except queue.Empty:
                continue
            except Exception as e:
                self.logger.error(f"Error processing event: {e}")
    
    def _handle_event(self, event: Event) -> None:
        """
        Handle a single event by calling registered handlers.
        
        Args:
            event: Event to handle
        """
        handlers = self.event_handlers.get(event.type, [])
        for handler in handlers:
            try:
                handler(event)
            except Exception as e:
                self.logger.error(f"Error in event handler {handler.__name__}: {e}")
    
    def _handle_keyboard_event(self, event: Event) -> None:
        """Handle keyboard events by updating the window."""
        char = event.data.get('char', '')
        self.window.on_key(char)
        self.logger.debug(f"Processed keyboard event: {char}")
    
    def _handle_lsp_change(self, event: Event) -> None:
        """Handle LSP change events by updating the window."""
        file_path = event.data.get('file_path', '')
        patch = event.data.get('patch', [])
        self.window.on_lsp_change(file_path, patch)
        self.logger.debug(f"Processed LSP change for {file_path}")
    
    def _handle_shell_command(self, event: Event) -> None:
        """Handle shell command events by updating the window."""
        cmd = event.data.get('cmd', '')
        exit_code = event.data.get('exit_code', 0)
        self.window.on_shell_cmd(cmd, exit_code)
        self.logger.debug(f"Processed shell command: {cmd} (exit: {exit_code})")
    
    def _handle_file_save(self, event: Event) -> None:
        """Handle file save events by updating the window."""
        file_path = event.data.get('file_path')
        self.window.on_save(file_path)
        self.logger.debug(f"Processed file save: {file_path}")
    
    def _handle_idle_check(self, event: Event) -> None:
        """Handle idle check events (for logging/monitoring)."""
        idle_duration = event.data.get('idle_duration', 0)
        self.logger.debug(f"Idle check: {idle_duration:.2f}s")
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the event collector.
        
        Returns:
            Dictionary with event collector statistics
        """
        return {
            'is_running': self.is_running,
            'queue_size': self.event_queue.qsize(),
            'max_queue_size': self.max_queue_size,
            'processing_interval': self.processing_interval,
            'registered_handlers': {
                event_type.value: len(handlers)
                for event_type, handlers in self.event_handlers.items()
            }
        } 