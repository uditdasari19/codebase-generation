"""
Wireframe visualization module for codebase structure.

This module provides a function to generate an interactive HTML wireframe
visualization of a codebase structure using D3.js or Mermaid.
"""

import os
import json
import time
import threading
import webbrowser
import http.server
import socketserver
import pathlib
from typing import Dict, Any, Optional, Union
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler


def _create_wireframe_html(codebase_structure: Dict[str, Any], output_dir: str, dag: Optional[Dict[str, Any]] = None) -> str:
    """
    Create an HTML wireframe visualization of the codebase structure.
    
    Args:
        codebase_structure: Dict containing the codebase structure
        output_dir: Directory to save the generated HTML file
        dag: Optional DAG containing additional analysis
        
    Returns:
        Path to the generated HTML file
    """
    # Prepare output directory
    os.makedirs(output_dir, exist_ok=True)
    output_file = os.path.join(output_dir, "wireframe.html")
    
    # Clean codebase_structure by removing rawc and rawc_lines
    def clean_structure(node):
        if isinstance(node, dict):
            return {k: clean_structure(v) for k, v in node.items() 
                   if k not in ['rawc', 'rawc_lines']}
        elif isinstance(node, list):
            return [clean_structure(item) for item in node]
        else:
            return node
    
    # Clean DAG similarly
    def clean_dag(node):
        if isinstance(node, dict):
            # If this is a file node with analysis, keep analysis but remove rawc/rawc_lines
            if 'analysis' in node and isinstance(node['analysis'], dict):
                cleaned_analysis = {k: v for k, v in node['analysis'].items() 
                                   if k not in ['rawc_lines']}
                cleaned_node = {k: clean_dag(v) for k, v in node.items() 
                               if k != 'rawc' and k != 'analysis'}
                cleaned_node['analysis'] = cleaned_analysis
                return cleaned_node
            else:
                return {k: clean_dag(v) for k, v in node.items() 
                       if k != 'rawc'}
        elif isinstance(node, list):
            return [clean_dag(item) for item in node]
        else:
            return node
    
    # Clean the structures
    cleaned_structure = clean_structure(codebase_structure)
    cleaned_dag = clean_dag(dag) if dag else None
    
    # Create combined data for visualization
    combined_data = {
        'structure': cleaned_structure,
        'dag': cleaned_dag,
        'timestamp': time.time()
    }
    
    # Convert the data to JSON
    json_data = json.dumps(combined_data, indent=2)
    
    # HTML template with D3.js for visualization
    html_template = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>MODEL PLACEHOLDER: Codebase Wireframe</title>
        <script src="https://d3js.org/d3.v7.min.js"></script>
        <script src="https://cdn.jsdelivr.net/npm/d3-hierarchy@3"></script>
        <style>
            body {{
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                margin: 0;
                padding: 0;
                background-color: #f5f5f5;
            }}
            .container {{
                display: flex;
                height: 100vh;
            }}
            .tree-container {{
                flex: 1;
                overflow: auto;
                padding: 20px;
                background-color: #fff;
                box-shadow: 0 0 10px rgba(0,0,0,0.1);
            }}
            .details-panel {{
                flex: 1;
                overflow: auto;
                padding: 20px;
                background-color: #f9f9f9;
                border-left: 1px solid #ddd;
            }}
            .node {{
                cursor: pointer;
            }}
            .node circle {{
                fill: #fff;
                stroke: steelblue;
                stroke-width: 2px;
            }}
            .node.file circle {{
                fill: #e8f5e9;
                stroke: #4caf50;
            }}
            .node.folder circle {{
                fill: #e3f2fd;
                stroke: #2196f3;
            }}
            .node text {{
                font-size: 12px;
                font-family: 'Courier New', monospace;
            }}
            .link {{
                fill: none;
                stroke: #ccc;
                stroke-width: 1.5px;
            }}
            .title {{
                text-align: center;
                padding: 10px;
                background-color: #2196f3;
                color: white;
                margin: 0;
                font-size: 1.5em;
            }}
            .subtitle {{
                text-align: center;
                padding: 5px;
                background-color: #e3f2fd;
                margin: 0;
                font-size: 0.9em;
                border-bottom: 1px solid #ddd;
            }}
            .auto-update {{
                padding: 5px 10px;
                text-align: center;
                background-color: #f1f8e9;
                border-bottom: 1px solid #ddd;
            }}
            .details-title {{
                font-size: 1.2em;
                margin-top: 0;
                padding-bottom: 10px;
                border-bottom: 1px solid #ddd;
            }}
            .property {{
                margin: 5px 0;
                padding: 5px;
                background-color: #f1f1f1;
                border-radius: 3px;
            }}
            .property-name {{
                font-weight: bold;
                margin-right: 10px;
            }}
            .property-value {{
                font-family: 'Courier New', monospace;
                white-space: pre-wrap;
                word-break: break-word;
            }}
            .collapsible {{
                cursor: pointer;
                padding: 10px;
                width: 100%;
                border: none;
                text-align: left;
                outline: none;
                font-size: 15px;
                background-color: #e3f2fd;
                border-radius: 3px;
                margin: 5px 0;
            }}
            .active, .collapsible:hover {{
                background-color: #bbdefb;
            }}
            .content {{
                padding: 0 10px;
                max-height: 0;
                overflow: hidden;
                transition: max-height 0.2s ease-out;
                background-color: #f9f9f9;
                border-radius: 0 0 3px 3px;
            }}
            #search-box {{
                width: 100%;
                padding: 10px;
                margin-bottom: 10px;
                border: 1px solid #ddd;
                border-radius: 3px;
            }}
            .search-highlight circle {{
                fill: #ffeb3b !important;
                stroke: #fbc02d !important;
            }}
            .search-highlight text {{
                font-weight: bold;
                fill: #d84315;
            }}
            .refresh-button {{
                margin: 5px 0;
                padding: 5px 10px;
                background-color: #2196f3;
                color: white;
                border: none;
                border-radius: 3px;
                cursor: pointer;
            }}
            .refresh-button:hover {{
                background-color: #1976d2;
            }}
            .status {{
                font-size: 0.8em;
                color: #666;
                text-align: center;
                padding: 5px;
            }}
        </style>
    </head>
    <body>
        <h1 class="title">MODEL PLACEHOLDER: Codebase Wireframe</h1>
        <div class="subtitle">Interactive visualization of codebase structure</div>
        <div class="auto-update">
            <label>
                <input type="checkbox" id="auto-update" checked>
                Auto-update visualization (checks every 5s)
            </label>
            <button id="refresh-viz" class="refresh-button">Refresh Now</button>
            <div id="status" class="status">Last updated: Just now</div>
        </div>
        <div class="container">
            <div class="tree-container">
                <input type="text" id="search-box" placeholder="Search files and folders...">
                <div id="tree-diagram"></div>
            </div>
            <div class="details-panel" id="details-panel">
                <h2 class="details-title">Select a node to view details</h2>
                <p>Click on any file or folder in the diagram to view its details here.</p>
            </div>
        </div>

        <script>
            // Store the codebase data
            const initialData = {initialData};
            let currentData = JSON.parse(JSON.stringify(initialData));
            let lastTimestamp = currentData.timestamp;
            
            // Function to update visualization when data changes
            function initializeVisualization() {{
                // Clear existing diagram
                d3.select("#tree-diagram").html("");
                
                // Set up SVG dimensions
                const margin = {{top: 20, right: 90, bottom: 30, left: 90}},
                      width = 1000 - margin.left - margin.right,
                      height = 800 - margin.top - margin.bottom;
                
                // Create the SVG container
                const svg = d3.select("#tree-diagram")
                    .append("svg")
                    .attr("width", width + margin.left + margin.right)
                    .attr("height", height + margin.top + margin.bottom)
                    .append("g")
                    .attr("transform", `translate(${{margin.left}},${{margin.top}})`);
                
                // Create a hierarchical structure from the codebase data
                function createHierarchy(obj, name = "root") {{
                    let children = [];
                    
                    if (typeof obj === 'object' && obj !== null) {{
                        // For structure data in the format we've seen
                        if (obj.data) {{
                            return createHierarchy(obj.data, name);
                        }}
                        
                        // Handle file nodes in the structure
                        if (obj.filename && obj.filepath) {{
                            return {{
                                name: obj.filename,
                                path: obj.filepath,
                                type: "file",
                                data: obj
                            }};
                        }}
                        
                        // Handle directory/nested objects
                        Object.entries(obj).forEach(([key, value]) => {{
                            if (typeof value === 'object' && value !== null) {{
                                // Skip special properties
                                if (key !== 'rawc' && key !== 'rawc_lines' && key !== 'analysis') {{
                                    // Check if it's a file or folder
                                    if (value.filename && value.filepath) {{
                                        children.push(createHierarchy(value, key));
                                    }} else {{
                                        children.push(createHierarchy(value, key));
                                    }}
                                }}
                            }}
                        }});
                        
                        return {{
                            name: name,
                            type: "folder",
                            children: children,
                            data: obj
                        }};
                    }}
                    
                    return {{
                        name: name,
                        type: "unknown",
                        data: obj
                    }};
                }}
                
                // Create hierarchy from the structure
                const root = d3.hierarchy(createHierarchy(currentData.structure));
                
                // Create tree layout
                const treeLayout = d3.tree().size([height, width]);
                
                // Assign positions to nodes
                treeLayout(root);
                
                // Add links between nodes
                const links = svg.selectAll(".link")
                    .data(root.links())
                    .enter()
                    .append("path")
                    .attr("class", "link")
                    .attr("d", d => {{
                        return `M${{d.source.y}},${{d.source.x}} C${{(d.source.y + d.target.y) / 2}},${{d.source.x}} ${{(d.source.y + d.target.y) / 2}},${{d.target.x}} ${{d.target.y}},${{d.target.x}}`;
                    }});
                
                // Add nodes
                const nodes = svg.selectAll(".node")
                    .data(root.descendants())
                    .enter()
                    .append("g")
                    .attr("class", d => `node ${{d.data.type}}`)
                    .attr("transform", d => `translate(${{d.y}},${{d.x}})`)
                    .on("click", function(event, d) {{
                        // Highlight selected node
                        d3.selectAll(".node").classed("selected", false);
                        d3.select(this).classed("selected", true);
                        
                        // Display node details
                        showNodeDetails(d.data);
                    }});
                
                // Add circles to nodes
                nodes.append("circle")
                    .attr("r", 8);
                
                // Add node labels
                nodes.append("text")
                    .attr("dy", ".31em")
                    .attr("x", d => d.children ? -12 : 12)
                    .attr("text-anchor", d => d.children ? "end" : "start")
                    .text(d => d.data.name);
                
                // Add zoom behavior
                const zoom = d3.zoom()
                    .scaleExtent([0.5, 10])
                    .on("zoom", (event) => {{
                        svg.attr("transform", event.transform);
                    }});
                
                d3.select("#tree-diagram svg")
                    .call(zoom);
            }}
            
            // Function to show node details
            function showNodeDetails(node) {{
                const detailsPanel = document.getElementById("details-panel");
                
                // Clear previous content
                detailsPanel.innerHTML = "";
                
                // Create header
                const header = document.createElement("h2");
                header.className = "details-title";
                header.textContent = node.name;
                detailsPanel.appendChild(header);
                
                // Add type information
                const typeInfo = document.createElement("div");
                typeInfo.className = "property";
                typeInfo.innerHTML = `<span class="property-name">Type:</span> <span class="property-value">${{node.type}}</span>`;
                detailsPanel.appendChild(typeInfo);
                
                // Add path if available
                if (node.path) {{
                    const pathInfo = document.createElement("div");
                    pathInfo.className = "property";
                    pathInfo.innerHTML = `<span class="property-name">Path:</span> <span class="property-value">${{node.path}}</span>`;
                    detailsPanel.appendChild(pathInfo);
                }}
                
                // Function to create a collapsible section
                function createCollapsible(title, content) {{
                    const button = document.createElement("button");
                    button.className = "collapsible";
                    button.textContent = title;
                    
                    const contentDiv = document.createElement("div");
                    contentDiv.className = "content";
                    contentDiv.innerHTML = content;
                    
                    button.addEventListener("click", function() {{
                        this.classList.toggle("active");
                        if (contentDiv.style.maxHeight) {{
                            contentDiv.style.maxHeight = null;
                        }} else {{
                            contentDiv.style.maxHeight = contentDiv.scrollHeight + "px";
                        }}
                    }});
                    
                    detailsPanel.appendChild(button);
                    detailsPanel.appendChild(contentDiv);
                }}
                
                // Add node data properties
                if (node.data && node.data.data) {{
                    const data = node.data.data;
                    
                    // If it's a file, show file properties
                    if (node.type === "file") {{
                        // Show basic file info
                        if (data.description) {{
                            const descInfo = document.createElement("div");
                            descInfo.className = "property";
                            descInfo.innerHTML = `<span class="property-name">Description:</span> <span class="property-value">${{data.description}}</span>`;
                            detailsPanel.appendChild(descInfo);
                        }}
                        
                        if (data.programming_language) {{
                            const langInfo = document.createElement("div");
                            langInfo.className = "property";
                            langInfo.innerHTML = `<span class="property-name">Language:</span> <span class="property-value">${{data.programming_language}}</span>`;
                            detailsPanel.appendChild(langInfo);
                        }}
                        
                        // Check for additional analysis in DAG data
                        const filepath = data.filepath;
                        if (filepath && currentData.dag && currentData.dag.data) {{
                            const dagNode = currentData.dag.data[filepath];
                            if (dagNode && dagNode.analysis) {{
                                // Create collapsible section for analysis
                                let analysisContent = "";
                                Object.entries(dagNode.analysis).forEach(([key, value]) => {{
                                    if (key !== 'rawc' && key !== 'rawc_lines') {{
                                        analysisContent += `<div class="property">
                                            <span class="property-name">${{key}}:</span>
                                            <span class="property-value">${{JSON.stringify(value, null, 2)}}</span>
                                        </div>`;
                                    }}
                                }});
                                
                                if (analysisContent) {{
                                    createCollapsible("Analysis Details", analysisContent);
                                }}
                            }}
                        }}
                    }}
                    
                    // For both files and folders, show any other properties
                    let otherContent = "";
                    Object.entries(data).forEach(([key, value]) => {{
                        if (key !== 'filepath' && key !== 'filename' && 
                            key !== 'description' && key !== 'programming_language' &&
                            key !== 'rawc' && key !== 'rawc_lines' && key !== 'analysis') {{
                            
                            otherContent += `<div class="property">
                                <span class="property-name">${{key}}:</span>
                                <span class="property-value">${{JSON.stringify(value, null, 2)}}</span>
                            </div>`;
                        }}
                    }});
                    
                    if (otherContent) {{
                        createCollapsible("Additional Properties", otherContent);
                    }}
                }}
            }}
            
            // Function to search and highlight nodes
            function setupSearch() {{
                const searchBox = document.getElementById("search-box");
                
                searchBox.addEventListener("input", function() {{
                    const searchTerm = this.value.toLowerCase();
                    
                    d3.selectAll(".node").classed("search-highlight", false);
                    
                    if (searchTerm.length > 0) {{
                        d3.selectAll(".node").each(function(d) {{
                            const node = d3.select(this);
                            const name = d.data.name.toLowerCase();
                            const path = d.data.path ? d.data.path.toLowerCase() : "";
                            
                            if (name.includes(searchTerm) || path.includes(searchTerm)) {{
                                node.classed("search-highlight", true);
                            }}
                        }});
                    }}
                }});
            }}
            
            // Function to check for updates
            function checkForUpdates() {{
                fetch('wireframe-data.json')
                    .then(response => response.json())
                    .then(data => {{
                        if (data.timestamp > lastTimestamp) {{
                            lastTimestamp = data.timestamp;
                            currentData = data;
                            initializeVisualization();
                            document.getElementById("status").textContent = "Last updated: " + new Date().toLocaleTimeString();
                        }}
                    }})
                    .catch(error => console.error('Error fetching updates:', error));
            }}
            
            // Initialize visualization
            initializeVisualization();
            
            // Setup search functionality
            setupSearch();
            
            // Setup auto-update
            document.getElementById("auto-update").addEventListener("change", function() {{
                if (this.checked) {{
                    autoUpdateInterval = setInterval(checkForUpdates, 5000);
                }} else {{
                    clearInterval(autoUpdateInterval);
                }}
            }});
            
            // Setup manual refresh
            document.getElementById("refresh-viz").addEventListener("click", function() {{
                checkForUpdates();
            }});
            
            // Start auto-update by default
            let autoUpdateInterval = setInterval(checkForUpdates, 5000);
        </script>
    </body>
    </html>
    """.replace('{initialData}', json_data)
    
    # Write the HTML to file
    with open(output_file, 'w') as f:
        f.write(html_template)
    
    # Also save the data as a separate JSON for the auto-update feature
    json_file = os.path.join(output_dir, "wireframe-data.json")
    with open(json_file, 'w') as f:
        f.write(json_data)
    
    return output_file


class WireframeUpdateHandler(FileSystemEventHandler):
    """Handler for file system events to update the wireframe."""
    
    def __init__(self, codebase_dir, output_dir):
        self.codebase_dir = codebase_dir
        self.output_dir = output_dir
        self.last_update = 0
        self.update_interval = 5  # seconds
    
    def on_modified(self, event):
        # Throttle updates
        current_time = time.time()
        if current_time - self.last_update < self.update_interval:
            return
        
        self.last_update = current_time
        
        # Update the wireframe
        update_wireframe(self.codebase_dir, self.output_dir)


def load_codebase_data(codebase_dir: str) -> Dict[str, Any]:
    """
    Load codebase structure and DAG from JSON files or in-memory data.
    
    Args:
        codebase_dir: Directory containing the codebase and JSON files
        
    Returns:
        Tuple of (codebase_structure, dag)
    """
    structure_file = os.path.join(codebase_dir, "codebase_output", "folder_structure.json")
    dag_file = os.path.join(codebase_dir, "codebase_output", "dag.json")
    
    structure_data = None
    dag_data = None
    
    # Try to load from JSON files
    if os.path.exists(structure_file):
        try:
            with open(structure_file, 'r') as f:
                structure_data = json.load(f)
        except Exception as e:
            print(f"Error loading structure file: {e}")
    
    if os.path.exists(dag_file):
        try:
            with open(dag_file, 'r') as f:
                dag_data = json.load(f)
        except Exception as e:
            print(f"Error loading DAG file: {e}")
    
    return structure_data, dag_data


def update_wireframe(codebase_dir: str, output_dir: str) -> None:
    """
    Update the wireframe visualization.
    
    Args:
        codebase_dir: Directory containing the codebase
        output_dir: Directory to save the wireframe
    """
    # Load the codebase data
    structure_data, dag_data = load_codebase_data(codebase_dir)
    
    if not structure_data:
        print("Could not load codebase structure. Wireframe update failed.")
        return
    
    # Create the wireframe
    _create_wireframe_html(structure_data, output_dir, dag_data)
    print(f"Updated wireframe at {output_dir}")


def start_wireframe_server(output_dir: str, port: int = 0) -> int:
    """
    Start a simple HTTP server to serve the wireframe.
    
    Args:
        output_dir: Directory containing the wireframe HTML
        port: Port to use for the server (0 for auto-selection)
        
    Returns:
        The port the server is running on
    """
    class QuietHTTPHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format, *args):
            # Suppress server logs
            pass
    
    # Change to the output directory
    os.chdir(output_dir)
    
    # Find an available port
    with socketserver.TCPServer(("", port), QuietHTTPHandler) as httpd:
        actual_port = httpd.server_address[1]
        print(f"Serving wireframe at http://localhost:{actual_port}")
        
        # Start the server in a separate thread
        server_thread = threading.Thread(target=httpd.serve_forever)
        server_thread.daemon = True
        server_thread.start()
        
        return actual_port


def create_wireframe(codebase_dir: str, auto_open: bool = True, watch: bool = True) -> str:
    """
    Create an interactive wireframe visualization of the codebase structure.
    
    Args:
        codebase_dir: Directory containing the codebase
        auto_open: Whether to automatically open the wireframe in a browser
        watch: Whether to watch for changes and update the wireframe
        
    Returns:
        URL of the wireframe visualization
    """
    # Ensure codebase_dir is absolute
    codebase_dir = os.path.abspath(codebase_dir)
    
    # Create output directory
    output_dir = os.path.join(codebase_dir, "wireframe_output")
    os.makedirs(output_dir, exist_ok=True)
    
    # Generate initial wireframe
    structure_data, dag_data = load_codebase_data(codebase_dir)
    
    if not structure_data:
        print("Could not load codebase structure. Creating minimal wireframe.")
        structure_data = {"data": {}}
    
    _create_wireframe_html(structure_data, output_dir, dag_data)
    
    # Start HTTP server
    port = start_wireframe_server(output_dir)
    url = f"http://localhost:{port}/wireframe.html"
    
    # Start file watcher if requested
    if watch:
        # Monitor the codebase_output directory for changes
        observer = Observer()
        handler = WireframeUpdateHandler(codebase_dir, output_dir)
        
        watch_path = os.path.join(codebase_dir, "codebase_output")
        
        # If the watch path doesn't exist, watch the codebase root
        if not os.path.exists(watch_path):
            watch_path = codebase_dir
        
        observer.schedule(handler, watch_path, recursive=True)
        observer.daemon = True
        observer.start()
        
        print(f"Watching {watch_path} for changes")
    
    # Open the wireframe in the browser
    if auto_open:
        webbrowser.open(url)
    
    return url