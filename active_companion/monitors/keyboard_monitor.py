"""
Keyboard monitoring for macOS using CGEventTapCreate.

This module provides keyboard event monitoring across all applications
on macOS, capturing key presses for activity tracking.
"""

import threading
import time
import logging
from typing import Optional, Callable
from dataclasses import dataclass

try:
    import Quartz
    from Quartz import (
        CGEventTapCreate,
        kCGSessionEventTap,
        kCGEventKeyDown,
        kCGEventMaskForAllEvents,
        CGEventGetFlags,
        CGEventGetKeycode,
        CGEventGetUnicodeString,
        kCGEventFlagMaskCommand,
        kCGEventFlagMaskControl,
        kCGEventFlagMaskOption,
        kCGEventFlagMaskShift,
        CFRunLoopGetCurrent,
        CFRunLoopRun,
        CFRunLoopStop,
        CFMachPortCreateRunLoopSource,
        CGEventTapIsEnabled,
        CGEventTapEnable,
        CGEventTapDisable
    )
    QUARTZ_AVAILABLE = True
except ImportError:
    QUARTZ_AVAILABLE = False
    logging.warning("Quartz not available - keyboard monitoring disabled")


@dataclass
class KeyboardEvent:
    """Represents a keyboard event."""
    keycode: int
    unicode_char: str
    flags: int
    timestamp: float
    is_printable: bool


class KeyboardMonitor:
    """
    Monitors keyboard events across all applications on macOS.
    
    Uses CGEventTapCreate to capture key events globally.
    Requires Input Monitoring permission in System Preferences.
    """
    
    def __init__(self, event_callback: Optional[Callable[[KeyboardEvent], None]] = None):
        """
        Initialize the keyboard monitor.
        
        Args:
            event_callback: Callback function to receive keyboard events
        """
        self.event_callback = event_callback
        self.logger = logging.getLogger(__name__)
        self.is_running = False
        self.event_tap = None
        self.run_loop_source = None
        self.monitor_thread = None
        
        if not QUARTZ_AVAILABLE:
            self.logger.error("Quartz not available - keyboard monitoring disabled")
            return
    
    def start(self) -> bool:
        """
        Start keyboard monitoring.
        
        Returns:
            True if monitoring started successfully, False otherwise
        """
        if not QUARTZ_AVAILABLE:
            self.logger.error("Cannot start keyboard monitor - Quartz not available")
            return False
        
        if self.is_running:
            self.logger.warning("Keyboard monitor is already running")
            return True
        
        try:
            # Create event tap
            self.event_tap = CGEventTapCreate(
                kCGSessionEventTap,  # Session level
                0,  # Insert head
                1,  # Listen in
                kCGEventMaskForAllEvents,  # All events
                self._event_callback,  # Callback function
                None  # User info
            )
            
            if self.event_tap is None:
                self.logger.error("Failed to create event tap - check Input Monitoring permission")
                return False
            
            # Create run loop source
            self.run_loop_source = CFMachPortCreateRunLoopSource(None, self.event_tap, 0)
            
            # Start monitoring in a separate thread
            self.monitor_thread = threading.Thread(target=self._run_monitor, daemon=True)
            self.monitor_thread.start()
            
            self.is_running = True
            self.logger.info("Keyboard monitor started successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start keyboard monitor: {e}")
            return False
    
    def stop(self) -> None:
        """Stop keyboard monitoring."""
        if not self.is_running:
            return
        
        self.is_running = False
        
        if self.event_tap:
            try:
                CGEventTapDisable(self.event_tap)
            except Exception as e:
                self.logger.error(f"Error disabling event tap: {e}")
        
        # Stop the run loop
        try:
            CFRunLoopStop(CFRunLoopGetCurrent())
        except Exception as e:
            self.logger.error(f"Error stopping run loop: {e}")
        
        if self.monitor_thread and self.monitor_thread.is_alive():
            self.monitor_thread.join(timeout=2.0)
        
        self.logger.info("Keyboard monitor stopped")
    
    def _run_monitor(self) -> None:
        """Run the keyboard monitoring loop."""
        try:
            # Add source to run loop
            CFRunLoopGetCurrent().addSource(self.run_loop_source, "kCFRunLoopCommonModes")
            
            # Enable the event tap
            CGEventTapEnable(self.event_tap, True)
            
            # Start the run loop
            CFRunLoopRun()
            
        except Exception as e:
            self.logger.error(f"Error in keyboard monitor loop: {e}")
        finally:
            self.is_running = False
    
    def _event_callback(self, proxy, event_type, event, refcon) -> Optional[object]:
        """
        Callback function for keyboard events.
        
        Args:
            proxy: Event tap proxy
            event_type: Type of event
            event: The event object
            refcon: Reference context
            
        Returns:
            The event object (to continue processing) or None (to stop)
        """
        try:
            # Only process key down events
            if event_type != kCGEventKeyDown:
                return event
            
            # Get event details
            keycode = CGEventGetKeycode(event)
            flags = CGEventGetFlags(event)
            
            # Get unicode character
            unicode_string = CGEventGetUnicodeString(event, 1, None, None)
            unicode_char = unicode_string[0] if unicode_string else ""
            
            # Determine if it's a printable character
            is_printable = self._is_printable_char(keycode, flags, unicode_char)
            
            # Create keyboard event
            keyboard_event = KeyboardEvent(
                keycode=keycode,
                unicode_char=unicode_char if is_printable else "",
                flags=flags,
                timestamp=time.time(),
                is_printable=is_printable
            )
            
            # Call callback if provided
            if self.event_callback:
                try:
                    self.event_callback(keyboard_event)
                except Exception as e:
                    self.logger.error(f"Error in keyboard event callback: {e}")
            
            # Log for debugging (only printable characters)
            if is_printable and unicode_char:
                self.logger.debug(f"Key pressed: '{unicode_char}' (keycode: {keycode})")
            
        except Exception as e:
            self.logger.error(f"Error processing keyboard event: {e}")
        
        return event
    
    def _is_printable_char(self, keycode: int, flags: int, unicode_char: str) -> bool:
        """
        Determine if a key event represents a printable character.
        
        Args:
            keycode: The keycode of the pressed key
            flags: Event flags (modifiers)
            unicode_char: Unicode character representation
            
        Returns:
            True if the key represents a printable character
        """
        # Check for modifier keys
        has_modifiers = (
            flags & kCGEventFlagMaskCommand or
            flags & kCGEventFlagMaskControl or
            flags & kCGEventFlagMaskOption or
            flags & kCGEventFlagMaskShift
        )
        
        # Common non-printable keycodes
        non_printable_keycodes = {
            36,   # Return
            48,   # Tab
            49,   # Space
            51,   # Delete
            53,   # Escape
            76,   # Enter
            123,  # Left arrow
            124,  # Right arrow
            125,  # Down arrow
            126,  # Up arrow
            116,  # Page up
            121,  # Page down
            115,  # Home
            119,  # End
            114,  # Insert
            117,  # Delete (forward)
            122,  # F1
            120,  # F2
            99,   # F3
            118,  # F4
            96,   # F5
            97,   # F6
            98,   # F7
            100,  # F8
            101,  # F9
            103,  # F10
            111,  # F11
            105,  # F12
        }
        
        # Check if it's a printable character
        is_printable = (
            unicode_char and
            ord(unicode_char) >= 32 and  # ASCII printable range
            keycode not in non_printable_keycodes and
            not has_modifiers
        )
        
        return is_printable
    
    def is_running(self) -> bool:
        """Check if the keyboard monitor is running."""
        return self.is_running and self.event_tap and CGEventTapIsEnabled(self.event_tap)


# Example usage and testing
def test_keyboard_monitor():
    """Test the keyboard monitor."""
    def on_key_event(event: KeyboardEvent):
        if event.is_printable:
            print(f"Printable key: '{event.unicode_char}' (keycode: {event.keycode})")
        else:
            print(f"Non-printable key: keycode {event.keycode}")
    
    monitor = KeyboardMonitor(event_callback=on_key_event)
    
    print("Starting keyboard monitor...")
    print("Press some keys (Ctrl+C to stop)")
    
    if monitor.start():
        try:
            while monitor.is_running():
                time.sleep(0.1)
        except KeyboardInterrupt:
            print("\nStopping keyboard monitor...")
        finally:
            monitor.stop()
    else:
        print("Failed to start keyboard monitor")


if __name__ == "__main__":
    test_keyboard_monitor() 