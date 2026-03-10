#!/usr/bin/env python
"""
Test script to generate a graph for testing multimodal output handling.
"""

import os
import sys
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime
import argparse

def generate_simple_graph(save_path=None, show=False):
    """
    Generate a simple line graph with random data.
    
    Args:
        save_path: Path to save the image to. If None, saves to current directory.
        show: Whether to display the graph (can trigger non-text output detection)
    
    Returns:
        Path to the saved image file
    """
    # Create some sample data
    x = np.linspace(0, 10, 100)
    y1 = np.sin(x)
    y2 = np.cos(x)
    y3 = np.sin(x) * np.cos(x)
    
    # Create the plot
    plt.figure(figsize=(10, 6))
    plt.plot(x, y1, label='Sin(x)', linewidth=2, color='blue')
    plt.plot(x, y2, label='Cos(x)', linewidth=2, color='red')
    plt.plot(x, y3, label='Sin(x)*Cos(x)', linewidth=2, color='green')
    
    # Add labels and title
    plt.title('Trigonometric Functions', fontsize=16)
    plt.xlabel('X-axis', fontsize=12)
    plt.ylabel('Y-axis', fontsize=12)
    plt.legend(fontsize=12)
    plt.grid(True)
    
    # Set default save path if not provided
    if save_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        save_path = f"multimodal_test_graph_{timestamp}.png"
    
    # Ensure directory exists
    save_dir = os.path.dirname(save_path)
    if save_dir and not os.path.exists(save_dir):
        os.makedirs(save_dir)
    
    # Save the plot
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    print(f"Graph saved to: {os.path.abspath(save_path)}")
    
    # Show if requested
    if show:
        plt.show()
    
    plt.close()
    return os.path.abspath(save_path)

def generate_bar_chart(save_path=None, show=False):
    """
    Generate a bar chart with random data.
    
    Args:
        save_path: Path to save the image to. If None, saves to current directory.
        show: Whether to display the graph (can trigger non-text output detection)
    
    Returns:
        Path to the saved image file
    """
    # Create sample data
    categories = ['A', 'B', 'C', 'D', 'E']
    values = np.random.randint(10, 100, size=len(categories))
    
    # Create the plot
    plt.figure(figsize=(10, 6))
    bars = plt.bar(categories, values, color=['#3498db', '#2ecc71', '#e74c3c', '#f39c12', '#9b59b6'])
    
    # Add data labels on top of each bar
    for bar in bars:
        height = bar.get_height()
        plt.text(bar.get_x() + bar.get_width()/2., height + 1,
                 f'{height}', ha='center', va='bottom', fontsize=10)
    
    # Add labels and title
    plt.title('Random Category Distribution', fontsize=16)
    plt.xlabel('Categories', fontsize=12)
    plt.ylabel('Values', fontsize=12)
    plt.ylim(0, max(values) * 1.2)  # Add some space for labels
    plt.grid(axis='y', linestyle='--', alpha=0.7)
    
    # Set default save path if not provided
    if save_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        save_path = f"multimodal_bar_chart_{timestamp}.png"
    
    # Ensure directory exists
    save_dir = os.path.dirname(save_path)
    if save_dir and not os.path.exists(save_dir):
        os.makedirs(save_dir)
    
    # Save the plot
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    print(f"Bar chart saved to: {os.path.abspath(save_path)}")
    
    # Show if requested
    if show:
        plt.show()
    
    plt.close()
    return os.path.abspath(save_path)

def generate_pie_chart(save_path=None, show=False):
    """
    Generate a pie chart with random data.
    
    Args:
        save_path: Path to save the image to. If None, saves to current directory.
        show: Whether to display the graph (can trigger non-text output detection)
    
    Returns:
        Path to the saved image file
    """
    # Create sample data
    labels = ['A', 'B', 'C', 'D', 'E']
    sizes = np.random.randint(10, 100, size=len(labels))
    colors = ['#3498db', '#2ecc71', '#e74c3c', '#f39c12', '#9b59b6']
    explode = (0.1, 0, 0, 0, 0)  # explode the 1st slice
    
    # Create the plot
    plt.figure(figsize=(10, 8))
    plt.pie(sizes, explode=explode, labels=labels, colors=colors,
            autopct='%1.1f%%', shadow=True, startangle=90)
    
    # Equal aspect ratio ensures that pie is drawn as a circle
    plt.axis('equal')
    plt.title('Sample Distribution', fontsize=16)
    
    # Set default save path if not provided
    if save_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        save_path = f"multimodal_pie_chart_{timestamp}.png"
    
    # Ensure directory exists
    save_dir = os.path.dirname(save_path)
    if save_dir and not os.path.exists(save_dir):
        os.makedirs(save_dir)
    
    # Save the plot
    plt.savefig(save_path, dpi=300, bbox_inches='tight')
    print(f"Pie chart saved to: {os.path.abspath(save_path)}")
    
    # Show if requested
    if show:
        plt.show()
    
    plt.close()
    return os.path.abspath(save_path)

if __name__ == "__main__":
    # Parse command line arguments
    parser = argparse.ArgumentParser(description='Generate graphs for multimodal output testing')
    parser.add_argument('--chart-type', choices=['line', 'bar', 'pie', 'all'], default='all',
                      help='Type of chart to generate (default: all)')
    parser.add_argument('--show', action='store_true', help='Show the charts interactively')
    parser.add_argument('--output-dir', default='tests/multimodal_test_output', 
                      help='Directory to save the generated charts')
    
    args = parser.parse_args()
    
    # Create output directory if it doesn't exist
    if not os.path.exists(args.output_dir):
        os.makedirs(args.output_dir)
    
    # Print generation message
    print("Generating test graphs for multimodal output testing...")
    
    # Generate selected chart types
    generated_charts = []
    
    if args.chart_type in ['line', 'all']:
        line_graph_path = generate_simple_graph(
            os.path.join(args.output_dir, "line_graph.png"), 
            show=args.show
        )
        generated_charts.append(("Line Graph", line_graph_path))
    
    if args.chart_type in ['bar', 'all']:
        bar_chart_path = generate_bar_chart(
            os.path.join(args.output_dir, "bar_chart.png"), 
            show=args.show
        )
        generated_charts.append(("Bar Chart", bar_chart_path))
    
    if args.chart_type in ['pie', 'all']:
        pie_chart_path = generate_pie_chart(
            os.path.join(args.output_dir, "pie_chart.png"), 
            show=args.show
        )
        generated_charts.append(("Pie Chart", pie_chart_path))
    
    # Print summary of generated charts
    if generated_charts:
        print("\nAll graphs generated successfully:")
        for i, (chart_type, path) in enumerate(generated_charts, 1):
            print(f"{i}. {chart_type}: {path}")
        print("\nUse these files to test multimodal output handling.")
    else:
        print("No charts were generated. Please select a valid chart type.") 