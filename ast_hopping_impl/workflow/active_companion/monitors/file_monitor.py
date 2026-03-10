"""
File system monitor that tracks file operations and integrates with the event collector.

This module provides monitoring capabilities for file system operations,
including file saves, modifications, and deletions, with integration
to the central event collector.
"""

import os
import time
import threading
import logging
from typing import Optional, Dict, Any, List, Callable, Set
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
import hashlib

from ..core.event_collector import EventCollector, EventType


@dataclass
class FileEvent:
    """Represents a file system event."""
    event_type: str  # 'save', 'modify', 'delete', 'create'
    file_path: str
    timestamp: datetime
    file_size: Optional[int] = None
    file_hash: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class FileMonitor:
    """
    Monitors file system operations and reports to the event collector.
    
    This class provides capabilities to:
    - Monitor file saves and modifications
    - Track file changes with hashing
    - Report file events to the event collector
    - Handle multiple file types and directories
    """
    
    def __init__(self, event_collector: EventCollector):
        """
        Initialize the file monitor.
        
        Args:
            event_collector: Event collector instance to report to
        """
        self.event_collector = event_collector
        self.logger = logging.getLogger(__name__)
        
        # File tracking
        self.monitored_files: Dict[str, Dict[str, Any]] = {}
        self.file_hashes: Dict[str, str] = {}
        self.event_history: List[FileEvent] = []
        self.max_history_size = 200
        
        # Configuration
        self.monitor_directories: Set[str] = set()
        self.file_extensions: Set[str] = set()  # Empty set means all files
        self.ignore_patterns: List[str] = [
            '*.tmp', '*.swp', '*.bak', '*.log',
            '__pycache__', '.git', '.vscode', 'node_modules'
        ]
        
        # Monitoring state
        self.is_running = False
        self.monitor_thread: Optional[threading.Thread] = None
        self.check_interval = 1.0  # seconds
        
        # Callbacks
        self.on_file_save: Optional[Callable[[FileEvent], None]] = None
        self.on_file_modify: Optional[Callable[[FileEvent], None]] = None
        self.on_file_delete: Optional[Callable[[FileEvent], None]] = None
        self.on_file_create: Optional[Callable[[FileEvent], None]] = None
    
    def start(self) -> None:
        """Start the file monitor."""
        if self.is_running:
            self.logger.warning("File monitor is already running")
            return
        
        self.is_running = True
        self.monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True
        )
        self.monitor_thread.start()
        self.logger.info("File monitor started")
    
    def stop(self) -> None:
        """Stop the file monitor."""
        self.is_running = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5.0)
        self.logger.info("File monitor stopped")
    
    def add_directory(self, directory: str) -> None:
        """
        Add a directory to monitor.
        
        Args:
            directory: Path to directory to monitor
        """
        if not os.path.isdir(directory):
            self.logger.warning(f"Directory does not exist: {directory}")
            return
        
        abs_path = os.path.abspath(directory)
        self.monitor_directories.add(abs_path)
        
        # Initialize monitoring for existing files
        self._scan_directory(abs_path)
        self.logger.info(f"Added directory to monitor: {abs_path}")
    
    def remove_directory(self, directory: str) -> None:
        """
        Remove a directory from monitoring.
        
        Args:
            directory: Path to directory to stop monitoring
        """
        abs_path = os.path.abspath(directory)
        if abs_path in self.monitor_directories:
            self.monitor_directories.remove(abs_path)
            
            # Remove files from this directory from monitoring
            files_to_remove = [
                path for path in self.monitored_files.keys()
                if path.startswith(abs_path)
            ]
            for file_path in files_to_remove:
                self._remove_file_from_monitoring(file_path)
            
            self.logger.info(f"Removed directory from monitoring: {abs_path}")
    
    def add_file_extensions(self, extensions: List[str]) -> None:
        """
        Add file extensions to monitor.
        
        Args:
            extensions: List of file extensions (e.g., ['.py', '.js'])
        """
        for ext in extensions:
            if not ext.startswith('.'):
                ext = '.' + ext
            self.file_extensions.add(ext)
        self.logger.info(f"Added file extensions: {extensions}")
    
    def remove_file_extensions(self, extensions: List[str]) -> None:
        """
        Remove file extensions from monitoring.
        
        Args:
            extensions: List of file extensions to remove
        """
        for ext in extensions:
            if not ext.startswith('.'):
                ext = '.' + ext
            if ext in self.file_extensions:
                self.file_extensions.remove(ext)
        self.logger.info(f"Removed file extensions: {extensions}")
    
    def add_ignore_pattern(self, pattern: str) -> None:
        """
        Add a pattern to ignore.
        
        Args:
            pattern: Pattern to ignore (e.g., '*.tmp', '__pycache__')
        """
        self.ignore_patterns.append(pattern)
        self.logger.info(f"Added ignore pattern: {pattern}")
    
    def remove_ignore_pattern(self, pattern: str) -> None:
        """
        Remove an ignore pattern.
        
        Args:
            pattern: Pattern to remove from ignore list
        """
        if pattern in self.ignore_patterns:
            self.ignore_patterns.remove(pattern)
            self.logger.info(f"Removed ignore pattern: {pattern}")
    
    def force_check_file(self, file_path: str) -> Optional[FileEvent]:
        """
        Force a check of a specific file.
        
        Args:
            file_path: Path to file to check
            
        Returns:
            FileEvent if file changed, None otherwise
        """
        if not os.path.exists(file_path):
            return None
        
        return self._check_file_changes(file_path)
    
    def get_monitored_files(self) -> List[str]:
        """Get list of currently monitored files."""
        return list(self.monitored_files.keys())
    
    def get_file_info(self, file_path: str) -> Optional[Dict[str, Any]]:
        """
        Get information about a monitored file.
        
        Args:
            file_path: Path to file
            
        Returns:
            File information dictionary or None if not monitored
        """
        return self.monitored_files.get(file_path)
    
    def get_event_history(self, limit: Optional[int] = None) -> List[FileEvent]:
        """
        Get file event history.
        
        Args:
            limit: Maximum number of events to return
            
        Returns:
            List of recent file events
        """
        if limit is None:
            limit = self.max_history_size
        
        return self.event_history[-limit:]
    
    def clear_history(self) -> None:
        """Clear file event history."""
        self.event_history.clear()
        self.logger.info("File event history cleared")
    
    def set_callbacks(
        self,
        on_save: Optional[Callable[[FileEvent], None]] = None,
        on_modify: Optional[Callable[[FileEvent], None]] = None,
        on_delete: Optional[Callable[[FileEvent], None]] = None,
        on_create: Optional[Callable[[FileEvent], None]] = None
    ) -> None:
        """
        Set callback functions for file events.
        
        Args:
            on_save: Called when file is saved
            on_modify: Called when file is modified
            on_delete: Called when file is deleted
            on_create: Called when file is created
        """
        self.on_file_save = on_save
        self.on_file_modify = on_modify
        self.on_file_delete = on_delete
        self.on_file_create = on_create
    
    def _scan_directory(self, directory: str) -> None:
        """Scan directory and add files to monitoring."""
        try:
            for root, dirs, files in os.walk(directory):
                # Skip ignored directories
                dirs[:] = [d for d in dirs if not self._should_ignore(d)]
                
                for file_name in files:
                    if self._should_ignore(file_name):
                        continue
                    
                    file_path = os.path.join(root, file_name)
                    if self._should_monitor_file(file_path):
                        self._add_file_to_monitoring(file_path)
        
        except Exception as e:
            self.logger.error(f"Error scanning directory {directory}: {e}")
    
    def _should_ignore(self, name: str) -> bool:
        """Check if a file or directory should be ignored."""
        for pattern in self.ignore_patterns:
            if pattern.startswith('*'):
                if name.endswith(pattern[1:]):
                    return True
            elif pattern == name:
                return True
        return False
    
    def _should_monitor_file(self, file_path: str) -> bool:
        """Check if a file should be monitored."""
        # Check file extensions if specified
        if self.file_extensions:
            file_ext = os.path.splitext(file_path)[1]
            if file_ext not in self.file_extensions:
                return False
        
        # Check if file is readable
        try:
            return os.access(file_path, os.R_OK)
        except OSError:
            return False
    
    def _add_file_to_monitoring(self, file_path: str) -> None:
        """Add a file to monitoring."""
        if file_path in self.monitored_files:
            return
        
        try:
            stat = os.stat(file_path)
            file_hash = self._calculate_file_hash(file_path)
            
            self.monitored_files[file_path] = {
                'size': stat.st_size,
                'mtime': stat.st_mtime,
                'ctime': stat.st_ctime,
                'hash': file_hash
            }
            self.file_hashes[file_path] = file_hash
            
        except Exception as e:
            self.logger.error(f"Error adding file to monitoring {file_path}: {e}")
    
    def _remove_file_from_monitoring(self, file_path: str) -> None:
        """Remove a file from monitoring."""
        if file_path in self.monitored_files:
            del self.monitored_files[file_path]
        if file_path in self.file_hashes:
            del self.file_hashes[file_path]
    
    def _calculate_file_hash(self, file_path: str) -> str:
        """Calculate MD5 hash of a file."""
        try:
            hash_md5 = hashlib.md5()
            with open(file_path, "rb") as f:
                for chunk in iter(lambda: f.read(4096), b""):
                    hash_md5.update(chunk)
            return hash_md5.hexdigest()
        except Exception:
            return ""
    
    def _monitor_loop(self) -> None:
        """Main monitoring loop."""
        while self.is_running:
            try:
                # Check all monitored files for changes
                for file_path in list(self.monitored_files.keys()):
                    if not os.path.exists(file_path):
                        # File was deleted
                        self._handle_file_deletion(file_path)
                    else:
                        # Check for modifications
                        self._check_file_changes(file_path)
                
                # Scan for new files in monitored directories
                for directory in self.monitor_directories:
                    self._scan_directory(directory)
                
                time.sleep(self.check_interval)
                
            except Exception as e:
                self.logger.error(f"Error in monitor loop: {e}")
                time.sleep(self.check_interval * 2)
    
    def _check_file_changes(self, file_path: str) -> Optional[FileEvent]:
        """Check if a file has changed and handle the change."""
        try:
            if not os.path.exists(file_path):
                return None
            
            stat = os.stat(file_path)
            current_size = stat.st_size
            current_mtime = stat.st_mtime
            
            file_info = self.monitored_files[file_path]
            old_size = file_info['size']
            old_mtime = file_info['mtime']
            
            # Check if file changed
            if current_size != old_size or current_mtime != old_mtime:
                # Calculate new hash
                new_hash = self._calculate_file_hash(file_path)
                old_hash = file_info['hash']
                
                # Determine event type
                if new_hash != old_hash:
                    if old_hash == "":  # New file
                        event_type = "create"
                    else:
                        event_type = "modify"
                    
                    # Update monitoring info
                    file_info['size'] = current_size
                    file_info['mtime'] = current_mtime
                    file_info['hash'] = new_hash
                    self.file_hashes[file_path] = new_hash
                    
                    # Create and report event
                    event = FileEvent(
                        event_type=event_type,
                        file_path=file_path,
                        timestamp=datetime.utcnow(),
                        file_size=current_size,
                        file_hash=new_hash
                    )
                    
                    self._report_file_event(event)
                    return event
            
            return None
            
        except Exception as e:
            self.logger.error(f"Error checking file changes for {file_path}: {e}")
            return None
    
    def _handle_file_deletion(self, file_path: str) -> None:
        """Handle file deletion."""
        event = FileEvent(
            event_type="delete",
            file_path=file_path,
            timestamp=datetime.utcnow(),
            metadata={'previous_hash': self.file_hashes.get(file_path, '')}
        )
        
        self._report_file_event(event)
        self._remove_file_from_monitoring(file_path)
    
    def _report_file_event(self, event: FileEvent) -> None:
        """Report a file event to the event collector and callbacks."""
        # Report to event collector
        if event.event_type == "save" or event.event_type == "modify":
            self.event_collector.on_file_save(event.file_path, "file_monitor")
        elif event.event_type == "create":
            self.event_collector.on_file_save(event.file_path, "file_monitor")
        elif event.event_type == "delete":
            self.event_collector.on_file_save(None, "file_monitor")
        
        # Call appropriate callback
        if event.event_type == "save" and self.on_file_save:
            self.on_file_save(event)
        elif event.event_type == "modify" and self.on_file_modify:
            self.on_file_modify(event)
        elif event.event_type == "delete" and self.on_file_delete:
            self.on_file_delete(event)
        elif event.event_type == "create" and self.on_file_create:
            self.on_file_create(event)
        
        # Add to history
        self._add_to_history(event)
        
        # Log event
        self.logger.info(
            f"File {event.event_type}: {event.file_path} "
            f"(size: {event.file_size}, hash: {event.file_hash[:8] if event.file_hash else 'N/A'})"
        )
    
    def _add_to_history(self, event: FileEvent) -> None:
        """Add event to history, maintaining size limit."""
        self.event_history.append(event)
        
        if len(self.event_history) > self.max_history_size:
            self.event_history.pop(0)
    
    def get_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the file monitor.
        
        Returns:
            Dictionary with file monitor statistics
        """
        return {
            'is_running': self.is_running,
            'monitored_directories': len(self.monitor_directories),
            'monitored_files': len(self.monitored_files),
            'event_history_size': len(self.event_history),
            'max_history_size': self.max_history_size,
            'check_interval': self.check_interval,
            'file_extensions': list(self.file_extensions),
            'ignore_patterns': self.ignore_patterns.copy()
        } 