#!/usr/bin/env python3
"""
Demo script for Active Companion core functionality.

This script demonstrates how the rolling window, idle detection,
and acceptance tracking work together to determine when to make suggestions.
"""

import time
import threading
from datetime import datetime, timedelta

from core.rolling_window import Window
from core.acceptance_tracker import AcceptanceTracker, SuggestionType, UserResponse
from core.idle_detector import IdleDetector
from core.event_collector import EventCollector
from config.settings import Settings


class ActiveCompanionDemo:
    """Demo class that simulates the Active Companion system."""
    
    def __init__(self):
        """Initialize the demo components."""
        self.window = Window()
        self.tracker = AcceptanceTracker()
        self.detector = IdleDetector(self.window, self.tracker)
        self.collector = EventCollector(self.window)
        self.settings = Settings()
        
        # Demo state
        self.is_running = False
        self.demo_thread = None
        
    def start(self):
        """Start the demo."""
        print("🚀 Starting Active Companion Demo")
        print("=" * 50)
        
        self.is_running = True
        self.collector.start()
        
        # Start demo thread
        self.demo_thread = threading.Thread(target=self._run_demo, daemon=True)
        self.demo_thread.start()
        
        print("Demo started! Press Ctrl+C to stop.")
        print()
        
        try:
            while self.is_running:
                time.sleep(1)
                self._print_status()
        except KeyboardInterrupt:
            self.stop()
    
    def stop(self):
        """Stop the demo."""
        print("\n🛑 Stopping demo...")
        self.is_running = False
        self.collector.stop()
        print("Demo stopped.")
    
    def _run_demo(self):
        """Run the demo simulation."""
        # Phase 1: Normal typing
        print("📝 Phase 1: Normal typing activity")
        self._simulate_typing("def hello_world():\n    print('Hello, World!')\n", 0.1)
        
        # Phase 2: Some struggling (deleting more than adding)
        print("\n😰 Phase 2: User struggling (deleting more than adding)")
        self._simulate_struggling()
        
        # Phase 3: Idle period
        print("\n⏰ Phase 3: User becomes idle")
        time.sleep(5)  # Simulate idle time
        
        # Phase 4: Failed shell commands
        print("\n💥 Phase 4: Failed shell commands")
        self._simulate_failed_commands()
        
        # Phase 5: More idle time
        print("\n⏰ Phase 5: More idle time")
        time.sleep(3)
        
        # Phase 6: Record some suggestions and responses
        print("\n💡 Phase 6: Recording suggestions and responses")
        self._simulate_suggestions()
        
        print("\n✅ Demo simulation complete!")
    
    def _simulate_typing(self, text: str, delay: float = 0.1):
        """Simulate typing activity."""
        for char in text:
            if char == '\n':
                # Simulate LSP change for new lines
                self.collector.on_lsp_change("main.py", [
                    {"type": "insert", "text": "\n"}
                ])
            else:
                self.collector.on_keyboard_event(char)
            time.sleep(delay)
        
        # Save the file
        self.collector.on_file_save("main.py")
    
    def _simulate_struggling(self):
        """Simulate user struggling by deleting more than adding."""
        # Add some code
        self._simulate_typing("def buggy_function():\n    x = 1\n    y = 2\n", 0.05)
        
        # Delete more than we add (struggling)
        self.collector.on_lsp_change("main.py", [
            {"type": "delete", "text": "def buggy_function():\n    x = 1\n    y = 2\n"}
        ])
        
        # Add less code
        self._simulate_typing("def fixed_function():\n    pass\n", 0.05)
    
    def _simulate_failed_commands(self):
        """Simulate failed shell commands."""
        commands = [
            ("ls -la", 0),  # Success
            ("invalid_command", 1),  # Failure
            ("git status", 0),  # Success
            ("npm install nonexistent", 1),  # Failure
            ("python --version", 0),  # Success
            ("broken_command", 1),  # Failure
        ]
        
        for cmd, exit_code in commands:
            self.collector.on_shell_command(cmd, exit_code)
            time.sleep(0.5)
    
    def _simulate_suggestions(self):
        """Simulate recording suggestions and user responses."""
        suggestions = [
            ("Fix the bug in main.py", UserResponse.ACCEPT),
            ("Add error handling", UserResponse.REJECT),
            ("Optimize the algorithm", UserResponse.IGNORE),
            ("Add unit tests", UserResponse.ACCEPT),
            ("Refactor the code", UserResponse.REJECT),
        ]
        
        for content, response in suggestions:
            suggestion_id = self.tracker.record_suggestion(SuggestionType.INTERVENTION, content)
            self.tracker.record_response(suggestion_id, response)
            time.sleep(0.5)
    
    def _print_status(self):
        """Print current system status."""
        if not self.is_running:
            return
        
        # Get current status
        window_stats = self.window.get_activity_summary()
        idle_status = self.detector.get_idle_status()
        tracker_stats = self.tracker.get_suggestion_stats()
        
        # Clear screen (simple approach)
        print("\033[2J\033[H")  # Clear screen and move cursor to top
        
        print("🔄 Active Companion Status")
        print("=" * 40)
        
        # Activity summary
        print(f"📊 Activity:")
        print(f"  Characters typed: {window_stats['chars_typed']}")
        print(f"  Lines added: {window_stats['lines_added']}")
        print(f"  Lines deleted: {window_stats['lines_deleted']}")
        print(f"  Shell success: {window_stats['shell_success']}")
        print(f"  Shell failures: {window_stats['shell_failures']}")
        print(f"  File saves: {window_stats['saves']}")
        
        # Idle status
        print(f"\n⏰ Idle Status:")
        print(f"  Is idle: {idle_status['is_idle']}")
        print(f"  Idle duration: {idle_status['idle_duration_seconds']:.1f}s")
        print(f"  Is struggling: {idle_status['is_struggling']}")
        print(f"  Should suggest: {idle_status['should_suggest']}")
        
        # Acceptance tracking
        print(f"\n📈 Acceptance Tracking:")
        print(f"  Total suggestions: {tracker_stats['total_recent']}")
        print(f"  Accepted: {tracker_stats['accepted_count']}")
        print(f"  Rejected: {tracker_stats['rejected_count']}")
        print(f"  Ignored: {tracker_stats['ignored_count']}")
        print(f"  Acceptance rate: {tracker_stats['acceptance_rate']:.2f}")
        
        # Current thresholds
        thresholds = tracker_stats['current_thresholds']
        print(f"\n⚙️ Current Thresholds:")
        print(f"  Idle threshold: {thresholds['idle_threshold']:.1f}s")
        print(f"  Struggling threshold: {thresholds['struggling_threshold']:.1f}")
        
        print("\n" + "=" * 40)
        print("Press Ctrl+C to stop the demo")


def main():
    """Run the demo."""
    demo = ActiveCompanionDemo()
    demo.start()


if __name__ == "__main__":
    main() 