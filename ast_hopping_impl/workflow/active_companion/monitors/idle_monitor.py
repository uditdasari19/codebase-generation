"""
Idle activity monitor that tracks user activity and reports idle periods.

This module provides monitoring capabilities for user activity,
including keyboard and mouse activity detection, idle time tracking,
and integration with the central event collector.
"""

import time
import threading
import logging
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import platform
import os

from ..core.event_collector import EventCollector, EventType


@dataclass
class IdleEvent:
    """Represents an idle activity event."""
    event_type: str  # 'idle_start', 'idle_end', 'idle_check'
    timestamp: datetime
    idle_duration: float  # seconds
    activity_type: Optional[str] = None  # 'keyboard', 'mouse', 'system'
    metadata: Dict[str, Any] = field(default_factory=dict)


class IdleMonitor:
    """
    Monitors user activity and reports idle periods to the event collector.
    
    This class provides capabilities to:
    - Monitor keyboard and mouse activity
    - Track idle time periods
    - Report idle events to the event collector
    - Handle different activity detection methods
    """
    
    def __init__(self, event_collector: EventCollector):
        """
        Initialize the idle monitor.
        
        Args:
            event_collector: Event collector instance to report to
        """
        self.event_collector = event_collector
        self.logger = logging.getLogger(__name__)
        
        # Activity tracking
        self.last_activity_time: float = time.time()
        self.is_idle: bool = False
        self.idle_start_time: Optional[float] = None
        self.activity_history: List[IdleEvent] = []
        self.max_history_size = 100
        
        # Configuration
        self.idle_threshold = 300.0  # 5 minutes default
        self.check_interval = 10.0  # seconds
        self.enable_activity_detection = True
        self.enable_system_idle = True
        
        # Monitoring state
        self.is_running = False
        self.monitor_thread: Optional[threading.Thread] = None
        
        # Activity detection
        self.last_keyboard_activity: float = 0.0
        self.last_mouse_activity: float = 0.0
        self.last_system_activity: float = 0.0
        
        # Callbacks
        self.on_idle_start: Optional[Callable[[IdleEvent], None]] = None
        self.on_idle_end: Optional[Callable[[IdleEvent], None]] = None
        self.on_idle_check: Optional[Callable[[IdleEvent], None]] = None
        
        # Platform-specific imports
        self._setup_platform_specific()
    
    def start(self) -> None:
        """Start the idle monitor."""
        if self.is_running:
            self.logger.warning("Idle monitor is already running")
            return
        
        self.is_running = True
        self.monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True
        )
        self.monitor_thread.start()
        self.logger.info("Idle monitor started")
    
    def stop(self) -> None:
        """Stop the idle monitor."""
        self.is_running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5.0)
        self.logger.info("Idle monitor stopped")
    
    def set_idle_threshold(self, threshold: float) -> None:
        """
        Set the idle threshold in seconds.
        
        Args:
            threshold: Idle threshold in seconds
        """
        self.idle_threshold = threshold
        self.logger.info(f"Idle threshold set to {threshold} seconds")
    
    def set_check_interval(self, interval: float) -> None:
        """
        Set the check interval in seconds.
        
        Args:
            interval: Check interval in seconds
        """
        self.check_interval = interval
        self.logger.info(f"Check interval set to {interval} seconds")
    
    def record_activity(self, activity_type: str = "manual") -> None:
        """
        Record user activity manually.
        
        Args:
            activity_type: Type of activity recorded
        """
        current_time = time.time()
        self.last_activity_time = current_time
        
        # Update specific activity timestamps
        if activity_type == "keyboard":
            self.last_keyboard_activity = current_time
        elif activity_type == "mouse":
            self.last_mouse_activity = current_time
        elif activity_type == "system":
            self.last_system_activity = current_time
        
        # Check if we were idle and now we're active
        if self.is_idle:
            self._handle_idle_end()
        
        self.logger.debug(f"Activity recorded: {activity_type}")
    
    def record_keyboard_activity(self) -> None:
        """Record keyboard activity."""
        self.record_activity("keyboard")
    
    def record_mouse_activity(self) -> None:
        """Record mouse activity."""
        self.record_activity("mouse")
    
    def record_system_activity(self) -> None:
        """Record system activity."""
        self.record_activity("system")
    
    def get_current_idle_duration(self) -> float:
        """
        Get the current idle duration in seconds.
        
        Returns:
            Current idle duration in seconds
        """
        if self.is_idle:
            return time.time() - self.idle_start_time
        else:
            return time.time() - self.last_activity_time
    
    def is_user_idle(self) -> bool:
        """
        Check if the user is currently idle.
        
        Returns:
            True if user is idle, False otherwise
        """
        return self.is_idle
    
    def get_activity_history(self, limit: Optional[int] = None) -> List[IdleEvent]:
        """
        Get activity history.
        
        Args:
            limit: Maximum number of events to return
            
        Returns:
            List of recent activity events
        """
        if limit is None:
            limit = self.max_history_size
        
        return self.activity_history[-limit:]
    
    def clear_history(self) -> None:
        """Clear activity history."""
        self.activity_history.clear()
        self.logger.info("Activity history cleared")
    
    def set_callbacks(
        self,
        on_idle_start: Optional[Callable[[IdleEvent], None]] = None,
        on_idle_end: Optional[Callable[[IdleEvent], None]] = None,
        on_idle_check: Optional[Callable[[IdleEvent], None]] = None
    ) -> None:
        """
        Set callback functions for idle events.
        
        Args:
            on_idle_start: Called when user becomes idle
            on_idle_end: Called when user becomes active
            on_idle_check: Called during idle checks
        """
        self.on_idle_start = on_idle_start
        self.on_idle_end = on_idle_end
        self.on_idle_check = on_idle_check
    
    def _setup_platform_specific(self) -> None:
        """Set up platform-specific activity detection."""
        system = platform.system().lower()
        
        if system == "darwin":  # macOS
            self._setup_macos_detection()
        elif system == "linux":
            self._setup_linux_detection()
        elif system == "windows":
            self._setup_windows_detection()
        else:
            self.logger.warning(f"Unsupported platform: {system}")
            self.enable_activity_detection = False
    
    def _setup_macos_detection(self) -> None:
        """Set up macOS-specific activity detection."""
        try:
            # macOS uses ioreg for system idle time
            self._get_system_idle_time = self._get_macos_idle_time
            self.logger.info("macOS activity detection enabled")
        except Exception as e:
            self.logger.warning(f"Failed to setup macOS detection: {e}")
            self.enable_system_idle = False
    
    def _setup_linux_detection(self) -> None:
        """Set up Linux-specific activity detection."""
        try:
            # Linux can use /proc/uptime or xprintidle
            self._get_system_idle_time = self._get_linux_idle_time
            self.logger.info("Linux activity detection enabled")
        except Exception as e:
            self.logger.warning(f"Failed to setup Linux detection: {e}")
            self.enable_system_idle = False
    
    def _setup_windows_detection(self) -> None:
        """Set up Windows-specific activity detection."""
        try:
            # Windows uses GetLastInputInfo
            self._get_system_idle_time = self._get_windows_idle_time
            self.logger.info("Windows activity detection enabled")
        except Exception as e:
            self.logger.warning(f"Failed to setup Windows detection: {e}")
            self.enable_system_idle = False
    
    def _get_macos_idle_time(self) -> float:
        """Get system idle time on macOS."""
        try:
            import subprocess
            result = subprocess.run(
                ["ioreg", "-n", "IOHIDSystem", "-r"],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                # Parse the output to find HIDIdleTime
                for line in result.stdout.split('\n'):
                    if 'HIDIdleTime' in line:
                        # Extract the value and convert from nanoseconds to seconds
                        parts = line.split('=')
                        if len(parts) > 1:
                            idle_time_ns = int(parts[1].strip())
                            return idle_time_ns / 1_000_000_000.0
            
            return 0.0
        except Exception:
            return 0.0
    
    def _get_linux_idle_time(self) -> float:
        """Get system idle time on Linux."""
        try:
            # Try xprintidle first (requires xprintidle package)
            import subprocess
            result = subprocess.run(
                ["xprintidle"],
                capture_output=True,
                text=True
            )
            
            if result.returncode == 0:
                return float(result.stdout.strip()) / 1000.0  # Convert to seconds
            
            # Fallback to checking /proc/uptime (less accurate)
            with open("/proc/uptime", "r") as f:
                uptime = float(f.read().split()[0])
                # This is a rough approximation - not true idle time
                return uptime
            
        except Exception:
            return 0.0
    
    def _get_windows_idle_time(self) -> float:
        """Get system idle time on Windows."""
        try:
            import ctypes
            from ctypes import wintypes
            
            # Define Windows API structures
            class LASTINPUTINFO(ctypes.Structure):
                _fields_ = [
                    ("cbSize", wintypes.UINT),
                    ("dwTime", wintypes.DWORD)
                ]
            
            # Get last input time
            last_input_info = LASTINPUTINFO()
            last_input_info.cbSize = ctypes.sizeof(last_input_info)
            
            user32 = ctypes.windll.user32
            if user32.GetLastInputInfo(ctypes.byref(last_input_info)):
                # Get current tick count
                current_tick = user32.GetTickCount()
                # Calculate idle time in milliseconds
                idle_time_ms = current_tick - last_input_info.dwTime
                return idle_time_ms / 1000.0  # Convert to seconds
            
            return 0.0
        except Exception:
            return 0.0
    
    def _monitor_loop(self) -> None:
        """Main monitoring loop."""
        while self.is_running:
            try:
                # Check for system idle time if enabled
                if self.enable_system_idle:
                    system_idle_time = self._get_system_idle_time()
                    if system_idle_time > 0:
                        self.last_system_activity = time.time() - system_idle_time
                
                # Check if user has become idle
                current_time = time.time()
                time_since_activity = current_time - self.last_activity_time
                
                if time_since_activity >= self.idle_threshold and not self.is_idle:
                    self._handle_idle_start()
                elif time_since_activity < self.idle_threshold and self.is_idle:
                    self._handle_idle_end()
                
                # Report idle check event
                self._report_idle_check()
                
                time.sleep(self.check_interval)
                
            except Exception as e:
                self.logger.error(f"Error in monitor loop: {e}")
                time.sleep(self.check_interval * 2)
    
    def _handle_idle_start(self) -> None:
        """Handle user becoming idle."""
        self.is_idle = True
        self.idle_start_time = time.time()
        
        event = IdleEvent(
            event_type="idle_start",
            timestamp=datetime.utcnow(),
            idle_duration=0.0,
            activity_type="system"
        )
        
        self._report_idle_event(event)
        self.logger.info("User became idle")
    
    def _handle_idle_end(self) -> None:
        """Handle user becoming active."""
        if not self.is_idle:
            return
        
        idle_duration = time.time() - self.idle_start_time
        self.is_idle = False
        self.idle_start_time = None
        
        event = IdleEvent(
            event_type="idle_end",
            timestamp=datetime.utcnow(),
            idle_duration=idle_duration,
            activity_type="system"
        )
        
        self._report_idle_event(event)
        self.logger.info(f"User became active after {idle_duration:.1f} seconds of idle time")
    
    def _report_idle_check(self) -> None:
        """Report idle check event."""
        current_idle_duration = self.get_current_idle_duration()
        
        event = IdleEvent(
            event_type="idle_check",
            timestamp=datetime.utcnow(),
            idle_duration=current_idle_duration,
            activity_type="system"
        )
        
        # Report to event collector
        self.event_collector.on_idle_check(current_idle_duration, "idle_monitor")
        
        # Call callback if set
        if self.on_idle_check:
            self.on_idle_check(event)
        
        # Add to history
        self._add_to_history(event)
    
    def _report_idle_event(self, event: IdleEvent) -> None:
        """Report an idle event to callbacks and history."""
        # Call appropriate callback
        if event.event_type == "idle_start" and self.on_idle_start:
            self.on_idle_start(event)
        elif event.event_type == "idle_end" and self.on_idle_end:
            self.on_idle_end(event)
        
        # Add to history
        self._add_to_history(event)
    
    def _add_to_history(self, event: IdleEvent) -> None:
        """Add event to history, maintaining size limit."""
        self.activity_history.append(event)
        
        if len(self.activity_history) > self.max_history_size:
            self.activity_history.pop(0)
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the idle monitor.
        
        Returns:
            Dictionary with idle monitor statistics
        """
        return {
            'is_running': self.is_running,
            'is_idle': self.is_idle,
            'idle_threshold': self.idle_threshold,
            'check_interval': self.check_interval,
            'current_idle_duration': self.get_current_idle_duration(),
            'last_activity_time': self.last_activity_time,
            'activity_history_size': len(self.activity_history),
            'max_history_size': self.max_history_size,
            'enable_activity_detection': self.enable_activity_detection,
            'enable_system_idle': self.enable_system_idle,
            'platform': platform.system()
        } 