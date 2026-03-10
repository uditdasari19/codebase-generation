import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.ctorust.rust_analyser import analyze_rust_project

def main():
    # Get the absolute path to the test project
    project_path = os.path.abspath(os.path.dirname(__file__))
    
    # Use the helper function to analyze the project
    results = analyze_rust_project(project_path)
    
    print("\nProject Analysis Results:")
    print("========================")
    for file_path, issues in results.items():
        print(f"\nFile: {file_path}")
        print("-------------------")
        if issues == "no issues found":
            print("No issues found!")
        else:
            for issue in issues:
                print(f"\nSeverity: {issue.get('severity', 'unknown')}")
                print(f"Message: {issue.get('message', 'No message')}")
                if 'range' in issue:
                    start = issue['range']['start']
                    print(f"Location: Line {start['line'] + 1}, Column {start['character']}")

if __name__ == "__main__":
    main() 