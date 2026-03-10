"""
Test script for the terminal watcher.
"""

import time
import sys
from utils.watcher import start_watcher, stop_watcher

def main():
    """Test the terminal watcher with some sample output."""
    # Start the watcher
    print("Starting terminal watcher...")
    start_watcher()
    
    try:
        # Generate some sample output
        print("\nGenerating sample output for the watcher to process...")
        
        # Example of file processing
        print("\n[INFO] Starting file processing")
        for i in range(5):
            time.sleep(1)
            print(f"[INFO] Processing file {i+1}/5: example_file_{i}.py")
            print(f"  - Reading content: 156 lines, 4.2KB")
            print(f"  - Analyzing syntax: 0 errors, 3 warnings")
            print(f"  - Performing semantic search for dependencies...")
            print(f"  - Found 8 relevant code snippets in the codebase")
            print(f"  - Generating implementation...")
            print(f"  - Writing output: 203 lines")
            print(f"[SUCCESS] Completed processing file {i+1}")
        
        # Example of an error
        print("\n[ERROR] Failed to process file 'config.yaml'")
        print("Traceback (most recent call last):")
        print("  File \"processor.py\", line 245, in process_file")
        print("    content = parse_yaml(file_content)")
        print("  File \"parser.py\", line 56, in parse_yaml")
        print("    return yaml.safe_load(content)")
        print("yaml.parser.ParserError: while parsing a block mapping")
        print("  in \"config.yaml\", line 15, column 3")
        print("expected <block end>, but found '<scalar>'")
        
        # Example of search operation
        print("\n[INFO] Performing semantic search")
        print("Query: 'implementation of data validation with schema registry'")
        print("Searching codebase...")
        print("Found 12 results:")
        print("1. data_pipeline/validators/schema_registry.py (score: 0.89)")
        print("2. utils/validation/schema_tools.py (score: 0.82)")
        print("3. core/data/validation.py (score: 0.78)")
        print("4. examples/schema_validation_example.py (score: 0.76)")
        print("5. tests/test_schema_validation.py (score: 0.75)")
        
        # Let the watcher process the output
        print("\nWaiting for watcher to process the output...")
        time.sleep(15)
        
    finally:
        # Stop the watcher
        print("\nStopping terminal watcher...")
        stop_watcher()
        print("Watcher stopped.")

if __name__ == "__main__":
    main()