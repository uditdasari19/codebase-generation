#!/usr/bin/env python3

import argparse
import os
import sys
import glob
from typing import Dict, List, Optional, Tuple  

# Add the project root to the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Import our custom linting module
from utils.cbdbg.lint_code import lint_file, normalize_language

def detect_language_from_extension(file_path: str) -> Optional[str]:
    """
    Detect language from file extension.
    Returns normalized language string or None if not recognized.
    """
    _, ext = os.path.splitext(file_path)
    if ext:
        return normalize_language(ext.lstrip('.'))
    return None

def lint_single_file(file_path: str, verbose: bool = False) -> bool:
    """Lint a single file by detecting its language from extension."""
    file_path = os.path.abspath(file_path)
    if not os.path.exists(file_path):
        print(f"Error: File not found: {file_path}")
        return False
    
    language = detect_language_from_extension(file_path)
    if not language:
        print(f"Error: Could not detect language for {file_path}")
        return False
    
    success, message = lint_file(file_path, language)
    
    if verbose or not success:
        print(message)
    elif success and verbose:
        print(f"Successfully linted {file_path}")
    
    return success

def batch_lint_files(file_paths: List[str], verbose: bool = False) -> Dict[str, Tuple[bool, str]]:
    """
    Lint multiple files by detecting their languages from extensions.
    """
    results = {}
    for file_path in file_paths:
        file_path = os.path.abspath(file_path)
        if not os.path.exists(file_path):
            results[file_path] = (False, f"File not found: {file_path}")
            continue
        
        language = detect_language_from_extension(file_path)
        if not language:
            results[file_path] = (False, f"Could not detect language for {file_path}")
            continue
        
        results[file_path] = lint_file(file_path, language)
    
    return results

def lint_files_by_pattern(pattern: str, verbose: bool = False) -> bool:
    """Lint files matching a glob pattern."""
    matching_files = glob.glob(pattern, recursive=True)
    
    if not matching_files:
        print(f"No files match the pattern: {pattern}")
        return False
    
    # Filter out non-existent files (just in case)
    matching_files = [f for f in matching_files if os.path.isfile(f)]
    
    results = batch_lint_files(matching_files, verbose)
    
    success_count = 0
    failure_count = 0
    
    for file_path, (success, message) in results.items():
        if success:
            success_count += 1
            if verbose:
                print(f"✓ {file_path}: {message}")
        else:
            failure_count += 1
            print(f"✗ {file_path}: {message}")
    
    print(f"\nResults: {success_count} files linted successfully, {failure_count} failed")
    return failure_count == 0

def main():
    parser = argparse.ArgumentParser(description="Lint files based on their programming language")
    
    # Add common arguments
    parser.add_argument("-v", "--verbose", action="store_true", help="Show verbose output")
    
    # Add subparsers for different commands
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # Single file linting
    file_parser = subparsers.add_parser("file", help="Lint a single file")
    file_parser.add_argument("file_path", help="Path to the file to lint")
    
    # Pattern-based linting
    pattern_parser = subparsers.add_parser("pattern", help="Lint files matching a pattern")
    pattern_parser.add_argument("pattern", help="Glob pattern to match files (e.g., '*.py', 'src/**/*.js')")
    
    # Directory-based linting (recursive)
    dir_parser = subparsers.add_parser("dir", help="Lint all files in a directory (recursively)")
    dir_parser.add_argument("directory", help="Directory to lint files in")
    dir_parser.add_argument("--exclude", nargs="*", help="Patterns to exclude (e.g., 'node_modules/**')")
    
    args = parser.parse_args()
    
    # Dispatch to the appropriate function based on the command
    if args.command == "file":
        success = lint_single_file(args.file_path, args.verbose)
    elif args.command == "pattern":
        success = lint_files_by_pattern(args.pattern, args.verbose)
    elif args.command == "dir":
        # Convert directory to recursive glob pattern
        directory = os.path.abspath(args.directory)
        if not os.path.isdir(directory):
            print(f"Error: Directory not found: {directory}")
            return 1
        
        # Create a recursive glob pattern for all files in the directory
        pattern = os.path.join(directory, "**", "*")
        
        # Get all files in the directory (recursively)
        matching_files = glob.glob(pattern, recursive=True)
        
        # Filter out directories
        matching_files = [f for f in matching_files if os.path.isfile(f)]
        
        # Apply exclusion patterns if provided
        if args.exclude:
            for exclude_pattern in args.exclude:
                exclude_files = set(glob.glob(exclude_pattern, recursive=True))
                matching_files = [f for f in matching_files if f not in exclude_files]
        
        results = batch_lint_files(matching_files, args.verbose)
        
        success_count = 0
        failure_count = 0
        
        for file_path, (success, message) in results.items():
            if success:
                success_count += 1
                if args.verbose:
                    print(f"✓ {file_path}: {message}")
            else:
                failure_count += 1
                if "No linter configured" not in message:  # Don't show errors for files we don't support
                    print(f"✗ {file_path}: {message}")
        
        print(f"\nResults: {success_count} files linted successfully, {failure_count} failed")
        success = failure_count == 0
    else:
        parser.print_help()
        return 1
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())