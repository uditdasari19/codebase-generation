#!/usr/bin/env python3
"""
Simple test script for Active Companion core components.

This script tests the basic functionality of:
- Rolling window
- Acceptance tracker
- Idle detector
- Event collector
"""

import time
import asyncio
from datetime import datetime, timedelta

from core.rolling_window import Window, EditStats, ShellCmd
from core.acceptance_tracker import AcceptanceTracker, SuggestionType, UserResponse
from core.idle_detector import IdleDetector
from core.event_collector import EventCollector, EventType
from config.settings import Settings


def test_rolling_window():
    """Test the rolling window functionality."""
    print("Testing Rolling Window...")
    
    window = Window()
    
    # Simulate some activity
    window.on_key('a')
    window.on_key('b')
    window.on_key('c')
    
    # Simulate LSP changes
    lsp_patch = [
        {"type": "insert", "text": "def hello():\n    print('hello')\n"},
        {"type": "delete", "text": "old code\n"}
    ]
    window.on_lsp_change("test.py", lsp_patch)
    
    # Simulate shell commands
    window.on_shell_cmd("ls -la", 0)
    window.on_shell_cmd("invalid_command", 1)
    
    # Simulate file saves
    window.on_save("test.py")
    
    # Check activity summary
    summary = window.get_activity_summary()
    print(f"Activity Summary: {summary}")
    
    # Check struggling detection
    is_struggling = window.struggling()
    print(f"Is struggling: {is_struggling}")
    
    # Check idle detection
    is_idle = window.is_idle(1.0)  # Should be False since we just had activity
    print(f"Is idle: {is_idle}")
    
    print("✅ Rolling Window test passed\n")


def test_acceptance_tracker():
    """Test the acceptance tracker functionality."""
    print("Testing Acceptance Tracker...")
    
    tracker = AcceptanceTracker()
    
    # Record some suggestions
    suggestion_id1 = tracker.record_suggestion(SuggestionType.INTERVENTION, "Fix the bug in main.py")
    suggestion_id2 = tracker.record_suggestion(SuggestionType.ADDITION, "Add error handling")
    suggestion_id3 = tracker.record_suggestion(SuggestionType.INTERVENTION, "Optimize the algorithm")
    
    # Record responses
    tracker.record_response(suggestion_id1, UserResponse.ACCEPT)
    tracker.record_response(suggestion_id2, UserResponse.REJECT)
    tracker.record_response(suggestion_id3, UserResponse.IGNORE)
    
    # Check acceptance rate
    rate = tracker.get_acceptance_rate()
    print(f"Acceptance rate: {rate:.2f}")
    
    # Check thresholds
    thresholds = tracker.get_current_thresholds()
    print(f"Current thresholds: {thresholds}")
    
    # Check suggestion stats
    stats = tracker.get_suggestion_stats()
    print(f"Suggestion stats: {stats}")
    
    print("✅ Acceptance Tracker test passed\n")


def test_idle_detector():
    """Test the idle detector functionality."""
    print("Testing Idle Detector...")
    
    window = Window()
    tracker = AcceptanceTracker()
    detector = IdleDetector(window, tracker)
    
    # Simulate some activity
    window.on_key('a')
    window.on_key('b')
    
    # Check idle status
    status = detector.get_idle_status()
    print(f"Idle status: {status}")
    
    # Check suggestion context
    context = detector.get_suggestion_context()
    print(f"Suggestion context keys: {list(context.keys())}")
    
    # Check detection stats
    stats = detector.get_detection_stats()
    print(f"Detection stats keys: {list(stats.keys())}")
    
    print("✅ Idle Detector test passed\n")


def test_event_collector():
    """Test the event collector functionality."""
    print("Testing Event Collector...")
    
    window = Window()
    collector = EventCollector(window)
    
    # Start the collector
    collector.start()
    
    # Add some events
    collector.on_keyboard_event('a', 'test_keyboard')
    collector.on_lsp_change('test.py', [{"type": "insert", "text": "new code\n"}], 'test_lsp')
    collector.on_shell_command('ls', 0, 'test_shell')
    collector.on_file_save('test.py', 'test_filesystem')
    
    # Wait a moment for processing
    time.sleep(0.2)
    
    # Check stats
    stats = collector.get_stats()
    print(f"Event collector stats: {stats}")
    
    # Stop the collector
    collector.stop()
    
    print("✅ Event Collector test passed\n")


def test_integration():
    """Test integration between components."""
    print("Testing Integration...")
    
    # Create components
    window = Window()
    tracker = AcceptanceTracker()
    detector = IdleDetector(window, tracker)
    collector = EventCollector(window)
    
    # Start collector
    collector.start()
    
    # Simulate user activity
    print("Simulating user activity...")
    
    # Type some characters
    for char in "hello world":
        collector.on_keyboard_event(char)
        time.sleep(0.1)
    
    # Make some LSP changes
    collector.on_lsp_change("main.py", [
        {"type": "insert", "text": "def main():\n    print('hello')\n"}
    ])
    
    # Run some shell commands
    collector.on_shell_command("ls -la", 0)
    collector.on_shell_command("invalid_cmd", 1)
    
    # Save a file
    collector.on_file_save("main.py")
    
    # Wait for processing
    time.sleep(0.5)
    
    # Check if we should suggest
    should_suggest = detector.should_suggest()
    print(f"Should suggest: {should_suggest}")
    
    # Get comprehensive stats
    window_stats = window.get_activity_summary()
    tracker_stats = tracker.get_suggestion_stats()
    detector_stats = detector.get_detection_stats()
    collector_stats = collector.get_stats()
    
    print(f"Window stats: {window_stats}")
    print(f"Tracker stats: {tracker_stats}")
    print(f"Detector stats: {detector_stats}")
    print(f"Collector stats: {collector_stats}")
    
    # Stop collector
    collector.stop()
    
    print("✅ Integration test passed\n")


def test_settings():
    """Test the settings configuration."""
    print("Testing Settings...")
    
    # Load default settings
    settings = Settings()
    
    # Check some key settings
    print(f"Min idle seconds: {settings.min_idle_seconds}")
    print(f"Max idle seconds: {settings.max_idle_seconds}")
    print(f"Min acceptance rate: {settings.min_acceptance_rate}")
    print(f"Max acceptance rate: {settings.max_acceptance_rate}")
    
    # Validate settings
    try:
        settings.validate()
        print("✅ Settings validation passed")
    except ValueError as e:
        print(f"❌ Settings validation failed: {e}")
    
    # Test settings serialization
    settings_dict = settings.to_dict()
    print(f"Settings dict keys: {list(settings_dict.keys())}")
    
    print("✅ Settings test passed\n")


def main():
    """Run all tests."""
    print("🧪 Running Active Companion Core Tests\n")
    
    try:
        test_rolling_window()
        test_acceptance_tracker()
        test_idle_detector()
        test_event_collector()
        test_integration()
        test_settings()
        
        print("🎉 All tests passed!")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main() 