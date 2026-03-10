#!/usr/bin/env python
"""
Test script for multimodal output detection and handling.

This script uses terminal_use_agent to run graph generation commands
and tests how the multimodal output is detected and processed.
"""

import os
import sys
import json
from pprint import pprint
import subprocess
import tempfile

# Add the project root directory to sys.path when run directly
if __name__ == "__main__":
    import pathlib
    # Get the absolute path to the project root
    project_root = pathlib.Path(__file__).parent.parent
    sys.path.insert(0, str(project_root))

from utils.terminal_use.terminal_use_agent import execute_nl_command

def execute_command(command):
    """
    Execute a command and return its output.
    
    Args:
        command: The command to execute as a string
        
    Returns:
        The command output as a string
    """
    try:
        # Execute the command and capture output
        result = subprocess.run(
            command, 
            shell=True, 
            capture_output=True, 
            text=True,
            check=True
        )
        return result.stdout
    except subprocess.CalledProcessError as e:
        print(f"Error executing command: {e}")
        print(f"Error output: {e.stderr}")
        return None

def test_multimodal_with_direct_python_command():
    """
    Test multimodal output detection by running a Python script directly.
    """
    print("\n===== Testing multimodal output with direct Python command =====")
    
    # Create directory for output if doesn't exist
    output_dir = "tests/multimodal_test_output"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    # Execute the test graph generation script
    command = "python tests/test_multimodal_graph.py"
    output = execute_command(command)
    
    if output:
        # Check if multimodal outputs were mentioned in the output
        print(f"Command executed successfully.")
        print(f"Output: {output}")
        
        # Count the number of graph file paths in the output
        graph_files = [line for line in output.splitlines() if ".png" in line]
        print(f"Detected {len(graph_files)} multimodal outputs.")
        
        # Print the detected graph files
        for i, line in enumerate(graph_files, 1):
            # Extract just the path part
            if ":" in line:
                path = line.split(":", 1)[1].strip()
                print(f"  {i}. {path}")
            else:
                print(f"  {i}. {line.strip()}")
        
        # Return success if we detected at least one graph
        return len(graph_files) > 0
    else:
        print("Command execution failed.")
        return False

def test_multimodal_with_custom_graph_generation():
    """
    Test multimodal output detection with a custom graph generation script.
    """
    print("\n===== Testing multimodal output with custom graph generation =====")
    
    # Create a small script to generate a matplotlib graph
    with tempfile.NamedTemporaryFile(suffix='.py', mode='w', delete=False) as temp_script:
        temp_script.write("""
import matplotlib.pyplot as plt
import numpy as np
import os

# Create data
x = np.linspace(0, 10, 100)
y = np.sin(x)

# Create the plot
plt.figure(figsize=(8, 4))
plt.plot(x, y, 'b-', linewidth=2)
plt.title('Custom Test Graph')
plt.xlabel('X-axis')
plt.ylabel('Y-axis')
plt.grid(True)

# Save the plot
plt.savefig('tests/multimodal_test_output/custom_test_graph.png')
print(f"Graph saved to: {os.path.abspath('tests/multimodal_test_output/custom_test_graph.png')}")
plt.close()
        """)
        script_path = temp_script.name
    
    # Execute the temporary script
    command = f"python {script_path}"
    output = execute_command(command)
    
    # Clean up the temporary script
    os.unlink(script_path)
    
    if output:
        # Check if multimodal outputs were mentioned in the output
        print(f"Command executed successfully.")
        print(f"Output: {output}")
        
        # Count the number of graph file paths in the output
        graph_files = [line for line in output.splitlines() if ".png" in line]
        print(f"Detected {len(graph_files)} multimodal outputs.")
        
        # Print the detected graph files
        for i, line in enumerate(graph_files, 1):
            # Extract just the path part
            if ":" in line:
                path = line.split(":", 1)[1].strip()
                print(f"  {i}. {path}")
            else:
                print(f"  {i}. {line.strip()}")
        
        # Return success if we detected at least one graph
        return len(graph_files) > 0
    else:
        print("Command execution failed.")
        return False

def test_multimodal_with_interactive_command():
    """
    Test multimodal output detection with an interactive graph command.
    This test should use the --show flag to display the graph interactively.
    """
    print("\n===== Testing multimodal output with interactive command =====")
    
    # Execute the test graph generation script with the --show flag
    # Note: In a headless environment, this might not actually show a window
    command = "python tests/test_multimodal_graph.py --show"
    output = execute_command(command)
    
    if output:
        # Check if multimodal outputs were mentioned in the output
        print(f"Command executed successfully.")
        print(f"Output: {output}")
        
        # Count the number of graph file paths in the output
        graph_files = [line for line in output.splitlines() if ".png" in line]
        print(f"Detected {len(graph_files)} multimodal outputs.")
        
        # Print the detected graph files
        for i, line in enumerate(graph_files, 1):
            # Extract just the path part
            if ":" in line:
                path = line.split(":", 1)[1].strip()
                print(f"  {i}. {path}")
            else:
                print(f"  {i}. {line.strip()}")
        
        # Return success if we detected at least one graph
        return len(graph_files) > 0
    else:
        print("Command execution failed.")
        return False

def test_multimodal_with_specific_graph_type():
    """
    Test multimodal output detection with a specific type of graph.
    This test should use the --chart-type flag to specify a pie chart.
    """
    print("\n===== Testing multimodal output with specific graph type =====")
    
    # Execute the test graph generation script with a specific chart type
    command = "python tests/test_multimodal_graph.py --chart-type pie"
    output = execute_command(command)
    
    if output:
        # Check if multimodal outputs were mentioned in the output
        print(f"Command executed successfully.")
        print(f"Output: {output}")
        
        # Count the number of graph file paths in the output
        graph_files = [line for line in output.splitlines() if ".png" in line]
        print(f"Detected {len(graph_files)} multimodal outputs.")
        
        # Print the detected graph files
        for i, line in enumerate(graph_files, 1):
            # Extract just the path part
            if ":" in line:
                path = line.split(":", 1)[1].strip()
                print(f"  {i}. {path}")
            else:
                print(f"  {i}. {line.strip()}")
        
        # Check that we specifically got a pie chart
        pie_chart_files = [line for line in output.splitlines() if "pie" in line.lower()]
        if pie_chart_files:
            print("Verified that a pie chart was generated.")
            return True
        else:
            print("Error: No pie chart was detected in the output.")
            return False
    else:
        print("Command execution failed.")
        return False

def main():
    """
    Run all the multimodal output detection tests.
    """
    print("===== Testing Multimodal Output Detection =====")
    
    # Create output directory if it doesn't exist
    output_dir = "tests/multimodal_test_output"
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    # Run all tests
    test_results = {
        "direct_command": test_multimodal_with_direct_python_command(),
        "custom_graph": test_multimodal_with_custom_graph_generation(),
        "interactive": test_multimodal_with_interactive_command(),
        "specific_graph_type": test_multimodal_with_specific_graph_type()
    }
    
    # Print summary
    print("\n===== Test Results Summary =====")
    for test_name, result in test_results.items():
        print(f"{test_name.replace('_', ' ').title()}: {'PASS' if result else 'FAIL'}")
    
    # Determine overall success
    success = all(test_results.values())
    print(f"\nOverall Result: {'SUCCESS' if success else 'FAILURE'}")
    
    # Exit with appropriate code
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main() 