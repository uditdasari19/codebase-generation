#!/usr/bin/env python3
"""
Command-line interface for the time machine module.

This script provides a CLI for managing codebase snapshots.
"""

import argparse
import sys
import os
import json
from typing import List
import datetime
from tabulate import tabulate

# Add project root to path if running as script
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from utils.timemachine import (
    get_time_machine,
    create_snapshot,
    list_snapshots,
    restore_snapshot,
    cleanup_old_snapshots,
    index_snapshot,
    index_all_snapshots,
    search_snapshot
)

def format_timestamp(timestamp: int) -> str:
    """Format a timestamp as a human-readable string."""
    dt = datetime.datetime.fromtimestamp(timestamp)
    return dt.strftime("%Y-%m-%d %H:%M:%S")

def format_snapshot_list(snapshots: List[dict]) -> str:
    """Format a list of snapshots as a table."""
    if not snapshots:
        return "No snapshots found"
    
    table_data = []
    for snap in snapshots:
        table_data.append([
            snap['id'],
            format_timestamp(snap['timestamp']),
            snap['operation_type'],
            snap['file_count'],
            snap['description'][:80] + ('...' if len(snap['description']) > 80 else '')
        ])
    
    return tabulate(
        table_data,
        headers=["ID", "Date", "Type", "Files", "Description"],
        tablefmt="grid"
    )

def format_diff_summary(diff: dict) -> str:
    """Format a diff summary as a human-readable string."""
    if 'error' in diff:
        return f"Error: {diff['error']}"
    
    # Extract timestamps for better readability
    snap1_time = format_timestamp(diff['snapshot1']['timestamp'])
    snap2_time = format_timestamp(diff['snapshot2']['timestamp'])
    
    # Build output
    lines = [
        f"Comparing snapshots:",
        f"  From: {diff['snapshot1']['id']} ({snap1_time})",
        f"  To:   {diff['snapshot2']['id']} ({snap2_time})",
        "",
        f"Summary:",
        f"  Added files:     {diff['added_count']}",
        f"  Removed files:   {diff['removed_count']}",
        f"  Modified files:  {diff['modified_count']}",
        f"  Unchanged files: {diff['unchanged_count']}",
    ]
    
    # Add file lists if there are changes
    if diff['added_count'] > 0:
        lines.append("")
        lines.append("Added files:")
        for file in diff['added_files']:
            lines.append(f"  + {file}")
    
    if diff['removed_count'] > 0:
        lines.append("")
        lines.append("Removed files:")
        for file in diff['removed_files']:
            lines.append(f"  - {file}")
    
    if diff['modified_count'] > 0:
        lines.append("")
        lines.append("Modified files:")
        for file in diff['modified_files']:
            lines.append(f"  * {file}")
    
    return "\n".join(lines)

def command_create(args):
    """Handle the create command."""
    snapshot_id = create_snapshot(
        args.source_dir,
        args.description,
        args.operation_type,
        args.force,
        auto_description=not args.no_auto_description
    )
    
    if snapshot_id:
        # Get the snapshot to display description
        time_machine = get_time_machine()
        snapshot = time_machine.get_snapshot(snapshot_id)
        
        print(f"Created snapshot: {snapshot_id}")
        if snapshot.get("auto_described", False):
            print(f"AI-generated description: {snapshot['description']}")
    else:
        print("No snapshot created (no changes detected)")
        return 1
    
    return 0

def command_list(args):
    """Handle the list command."""
    snapshots = list_snapshots(args.limit)
    print(format_snapshot_list(snapshots))
    
    # If JSON output is requested, also print JSON
    if args.json:
        print("\nJSON output:")
        print(json.dumps(snapshots, indent=2))
    
    return 0

def command_info(args):
    """Handle the info command."""
    time_machine = get_time_machine()
    snapshot = time_machine.get_snapshot(args.snapshot_id)
    
    if not snapshot:
        print(f"Snapshot not found: {args.snapshot_id}")
        return 1
    
    # Print snapshot details
    print(f"Snapshot: {snapshot['id']}")
    print(f"Created: {format_timestamp(snapshot['timestamp'])}")
    print(f"Operation: {snapshot['operation_type']}")
    print(f"Source directory: {snapshot['source_dir']}")
    print(f"File count: {snapshot['file_count']}")
    print(f"Description: {snapshot['description']}")
    
    # If JSON output is requested, also print JSON
    if args.json:
        print("\nJSON output:")
        print(json.dumps(snapshot, indent=2))
    
    return 0

def command_restore(args):
    """Handle the restore command."""
    success = restore_snapshot(
        args.snapshot_id, 
        args.target_dir,
        not args.no_snapshot
    )
    
    if success:
        print(f"Restored snapshot {args.snapshot_id} to {args.target_dir}")
    else:
        print(f"Failed to restore snapshot {args.snapshot_id}")
        return 1
    
    return 0

def command_delete(args):
    """Handle the delete command."""
    time_machine = get_time_machine()
    success = time_machine.delete_snapshot(args.snapshot_id)
    
    if success:
        print(f"Deleted snapshot {args.snapshot_id}")
    else:
        print(f"Failed to delete snapshot {args.snapshot_id}")
        return 1
    
    return 0

def command_cleanup(args):
    """Handle the cleanup command."""
    deleted = cleanup_old_snapshots(args.keep)
    
    if deleted > 0:
        print(f"Cleaned up {deleted} old snapshots, keeping the {args.keep} most recent")
    else:
        print(f"No snapshots deleted (total count is below threshold of {args.keep})")
    
    return 0

def command_diff(args):
    """Handle the diff command."""
    time_machine = get_time_machine()
    diff = time_machine.get_diff_summary(args.snapshot1, args.snapshot2)
    
    print(format_diff_summary(diff))
    
    # If JSON output is requested, also print JSON
    if args.json:
        print("\nJSON output:")
        print(json.dumps(diff, indent=2))
    
    return 0

def command_index(args):
    """Handle the index command."""
    if args.all:
        # Index all snapshots
        print("Indexing all snapshots for semantic search...")
        results = index_all_snapshots()
        
        print(f"Indexed {results['successful']} snapshots successfully")
        print(f"Skipped {results['already_indexed']} already indexed snapshots")
        
        if results['failed'] > 0:
            print(f"Failed to index {results['failed']} snapshots:")
            for failure in results['failures']:
                print(f"  - {failure['snapshot_id']}: {failure['reason']}")
            return 1
            
    else:
        # Index a specific snapshot
        print(f"Indexing snapshot {args.snapshot_id} for semantic search...")
        success = index_snapshot(args.snapshot_id)
        
        if success:
            print(f"Successfully indexed snapshot {args.snapshot_id}")
        else:
            print(f"Failed to index snapshot {args.snapshot_id}")
            return 1
    
    return 0

def command_search(args):
    """Handle the search command."""
    print(f"Searching snapshot {args.snapshot_id} for: {args.query}")
    
    # Perform the search
    results = search_snapshot(args.snapshot_id, args.query, args.limit)
    
    # Check for errors
    if 'error' in results:
        print(f"Error: {results['error']}")
        return 1
    
    # Print the results
    print("\nSearch Results:")
    print(results['formatted_results'])
    
    # If JSON output is requested, also print the raw results
    if args.json:
        print("\nJSON output:")
        print(json.dumps(results['raw_results'], indent=2))
    
    return 0

def main():
    """Main entry point for the CLI."""
    parser = argparse.ArgumentParser(
        description="Time Machine CLI for managing codebase snapshots",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  Create a snapshot:
    python -m utils.timemachine.cli create ./my_codebase --description "Initial version"
    
  List available snapshots:
    python -m utils.timemachine.cli list
    
  Get information about a specific snapshot:
    python -m utils.timemachine.cli info snapshot_1617293054
    
  Restore a snapshot:
    python -m utils.timemachine.cli restore snapshot_1617293054 ./restored_codebase
    
  Compare two snapshots:
    python -m utils.timemachine.cli diff snapshot_1617293054 snapshot_1617293150
    
  Clean up old snapshots:
    python -m utils.timemachine.cli cleanup --keep 10
    """
    )
    
    # Create subparsers for commands
    subparsers = parser.add_subparsers(dest='command', help='Command to run')
    
    # Create command
    create_parser = subparsers.add_parser('create', help='Create a new snapshot')
    create_parser.add_argument('source_dir', help='Directory to snapshot')
    create_parser.add_argument('--description', '-d', default='', help='Description of the snapshot')
    create_parser.add_argument('--operation-type', '-t', default='manual', help='Type of operation (gen, edit, etc.)')
    create_parser.add_argument('--force', '-f', action='store_true', help='Force creation even if no changes detected')
    create_parser.add_argument('--no-auto-description', action='store_true', help='Disable automatic AI generation of description')
    
    # List command
    list_parser = subparsers.add_parser('list', help='List available snapshots')
    list_parser.add_argument('--limit', '-l', type=int, help='Maximum number of snapshots to list')
    list_parser.add_argument('--json', '-j', action='store_true', help='Output in JSON format')
    
    # Info command
    info_parser = subparsers.add_parser('info', help='Get information about a specific snapshot')
    info_parser.add_argument('snapshot_id', help='ID of the snapshot')
    info_parser.add_argument('--json', '-j', action='store_true', help='Output in JSON format')
    
    # Restore command
    restore_parser = subparsers.add_parser('restore', help='Restore a snapshot')
    restore_parser.add_argument('snapshot_id', help='ID of the snapshot to restore')
    restore_parser.add_argument('target_dir', help='Directory where to restore the snapshot')
    restore_parser.add_argument('--no-snapshot', action='store_true', help='Do not create snapshots before and after restore')
    
    # Delete command
    delete_parser = subparsers.add_parser('delete', help='Delete a snapshot')
    delete_parser.add_argument('snapshot_id', help='ID of the snapshot to delete')
    
    # Cleanup command
    cleanup_parser = subparsers.add_parser('cleanup', help='Clean up old snapshots')
    cleanup_parser.add_argument('--keep', '-k', type=int, default=50, help='Number of snapshots to keep')
    
    # Diff command
    diff_parser = subparsers.add_parser('diff', help='Compare two snapshots')
    diff_parser.add_argument('snapshot1', help='First snapshot ID')
    diff_parser.add_argument('snapshot2', help='Second snapshot ID')
    diff_parser.add_argument('--json', '-j', action='store_true', help='Output in JSON format')
    
    # Index command
    index_parser = subparsers.add_parser('index', help='Index snapshots for semantic search')
    index_group = index_parser.add_mutually_exclusive_group(required=True)
    index_group.add_argument('snapshot_id', nargs='?', help='ID of the snapshot to index')
    index_group.add_argument('--all', '-a', action='store_true', help='Index all snapshots')
    
    # Search command
    search_parser = subparsers.add_parser('search', help='Search a snapshot using semantic search')
    search_parser.add_argument('snapshot_id', help='ID of the snapshot to search')
    search_parser.add_argument('query', help='Search query')
    search_parser.add_argument('--limit', '-l', type=int, default=10, help='Maximum number of results to return')
    search_parser.add_argument('--json', '-j', action='store_true', help='Output raw results in JSON format')
    
    # Parse arguments
    args = parser.parse_args()
    
    # Handle commands
    if args.command == 'create':
        return command_create(args)
    elif args.command == 'list':
        return command_list(args)
    elif args.command == 'info':
        return command_info(args)
    elif args.command == 'restore':
        return command_restore(args)
    elif args.command == 'delete':
        return command_delete(args)
    elif args.command == 'cleanup':
        return command_cleanup(args)
    elif args.command == 'diff':
        return command_diff(args)
    elif args.command == 'index':
        return command_index(args)
    elif args.command == 'search':
        return command_search(args)
    else:
        parser.print_help()
        return 1

if __name__ == '__main__':
    sys.exit(main())