"use client"

import type React from "react"
import Image from "next/image"
import { useState, useEffect, useRef, useCallback } from "react"
import fs from 'fs/promises'
import path from 'path'


// Add a language mapping function at the top of the component
export default function FileSystemDiagram() {
  // Add support for parsing JSON data
  interface FileSystemData {
    name: string
    type: "file" | "folder"
    children?: FileSystemData[]
    programming_language?: string
    file_description?: string
    analysis?: any // Using 'any' since analysis can have various structures
  }

  interface FileNode {
    id: number
    x: number
    y: number
    label: string
    width: number
    height: number
    type: string
    fileType?: "code" | "env" | "readme" | "dependency" | "folder" | "regular" | string
    programmingLanguage?: string
    file_description?: string
    analysis?: any
  }

  // Create state for storing the parsed file system data
  const [fileSystemData, setFileSystemData] = useState<FileSystemData | FileSystemData[] | null>(null)
  const [nodes, setNodes] = useState<FileNode[]>([])
  const [connections, setConnections] = useState<{ from: number; to: number }[]>([])
  const [nodePositions, setNodePositions] = useState<{ [key: number]: { x: number; y: number } }>({})
  const [hoveredNode, setHoveredNode] = useState<number | null>(null)
  const [gradientPosition, setGradientPosition] = useState({ x: 0, y: 0 })
  const [graphOffset, setGraphOffset] = useState({ x: 0, y: 0 })
  const [isDragging, setIsDragging] = useState(false)
  const [viewportOffset, setViewportOffset] = useState({ x: 0, y: 0 })
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 })
  const [nodeSizes, setNodeSizes] = useState<Record<number, { width: number; height: number }>>({})
  const [draggedNode, setDraggedNode] = useState<number | null>(null)
  const [zoomLevel, setZoomLevel] = useState<number>(1)
  const containerRef = useRef<HTMLDivElement>(null)
    const canvasRef = useRef<HTMLDivElement>(null)
  const [selectedNode, setSelectedNode] = useState<FileNode | null>(null);

  // Calculate the minimum size needed for each node based on content
  const calculateNodeSize = useCallback((node: FileNode) => {
    // Base size for different node types
    const baseWidth = 130
    const baseHeight = node.fileType === "folder" ? 140 : 60

    // Add extra width based on label length
    const labelLength = node.label.length
    const extraWidth = Math.max(0, (labelLength - 10) * 8) // 8px per character over 10

    // Add extra width for icon
    const iconWidth = 28 // Icon width + padding

    // Calculate total width needed
    const totalWidth = baseWidth + extraWidth + (node.fileType !== "folder" ? iconWidth : 0)

    return {
      width: Math.max(node.width, totalWidth),
      height: baseHeight,
    }
  }, [])

  // Initialize node sizes
  useEffect(() => {
    const sizes: Record<number, { width: number; height: number }> = {}
    nodes.forEach((node) => {
      sizes[node.id] = calculateNodeSize(node)
    })
    setNodeSizes(sizes)
  }, [nodes, calculateNodeSize])

  // Add a loading state to prevent rendering before positions are set
  const [isLoading, setIsLoading] = useState(true);

  // Ensure we have an accurate record of all node positions
  useEffect(() => {
    // Force a synchronization of the node positions any time nodes array changes
    if (nodes.length > 0) {
      // Ensure every node has a position in nodePositions
      const missingNodes = nodes.filter(node => !nodePositions[node.id]);
      
      if (missingNodes.length > 0) {
        // Some nodes don't have positions
        const updatedPositions = { ...nodePositions };
        missingNodes.forEach(node => {
          updatedPositions[node.id] = { x: node.x, y: node.y };
        });
        
        setNodePositions(updatedPositions);
      }
    }
  }, [nodes, nodePositions]);

  // Set loading to false once positions are initialized
  useEffect(() => {
    if (nodes.length > 0 && Object.keys(nodePositions).length === nodes.length) {
      // All nodes have positions, we can exit loading state
      const timer = setTimeout(() => {
        setIsLoading(false);
      }, 100);
      
      return () => clearTimeout(timer);
    }
  }, [nodes, nodePositions]);

  // Function to determine file type from filename
  const getFileTypeFromName = (filename: string): "code" | "env" | "readme" | "dependency" | "folder" | "regular" => {
    // Common files
    if (filename.toLowerCase() === 'readme.md') return "readme";
    if (filename.toLowerCase() === 'package.json' || 
        filename.toLowerCase() === 'requirements.txt' ||
        filename.toLowerCase() === 'gemfile' ||
        filename.toLowerCase() === 'cargo.toml') return "dependency";
    if (filename.startsWith('.env')) return "env";
    
    // Check for code files based on extension
    const extension = filename.split('.').pop()?.toLowerCase();
    const codeExtensions = [
      'js', 'jsx', 'ts', 'tsx', 'py', 'java', 'c', 'cpp', 'h', 'hpp', 'cs', 
      'php', 'rb', 'go', 'rs', 'swift', 'kt', 'scala', 'sh', 'bash', 'pl', 
      'html', 'css', 'scss', 'sql', 'r', 'lua', 'ex', 'exs', 'erl', 'hs'
    ];
    
    if (extension && codeExtensions.includes(extension)) {
      return "code";
    }
    
    return "regular";
  };

  // Function to parse JSON data and create nodes
  const parseFileSystemData = (
    data: FileSystemData,
    parentId: number | null = null,
    depth = 0,
    index = 0,
    startId = 1,
  ): { nodes: FileNode[]; connections: { from: number; to: number }[]; nextId: number } => {
    const nodeId = parentId === null ? startId : parentId + index + 1
    let nextId = nodeId + 1

    // Calculate position based on depth and index
    const x = 50 + depth * 200 + (index % 3) * 150 - 150
    const y = 30 + depth * 150 + Math.floor(index / 3) * 150

    // Create the current node
    const node: FileNode = {
      id: nodeId,
      x,
      y,
      label: data.name,
      width: data.type === "folder" ? 140 : 130,
      height: data.type === "folder" ? 140 : 60,
      type: data.type === "folder" ? "core" : "service",
      fileType: data.type === "folder" ? "folder" : getFileTypeFromName(data.name),
      programmingLanguage: data.programming_language,
      file_description: data.file_description,
      analysis: data.analysis
    }

    const parsedNodes: FileNode[] = [node]
    const parsedConnections: { from: number; to: number }[] = []

    // Process children if this is a folder
    if (data.type === "folder" && data.children) {
      const childResults = data.children.reduce(
        (acc, child, childIndex) => {
          const result = parseFileSystemData(child, nodeId, depth + 1, childIndex, nextId)

          // Add child nodes
          acc.nodes.push(...result.nodes)

          // Add connections from parent to children
          acc.connections.push(...result.connections)
          acc.connections.push({ from: nodeId, to: nodeId + childIndex + 1 })

          // Update next ID
          acc.nextId = result.nextId

          return acc
        },
        { nodes: [] as FileNode[], connections: [] as { from: number; to: number }[], nextId },
      )

      parsedNodes.push(...childResults.nodes)
      parsedConnections.push(...childResults.connections)
      nextId = childResults.nextId
    }

    return { nodes: parsedNodes, connections: parsedConnections, nextId }
  }
  
  // Function to transform the codebase data into FileSystemData format
  const transformCodebaseData = (dag: any, folderStructure: any): FileSystemData[] => {
    // Check if we have the expected data structure
    if (!dag?.data) {
      console.error("Invalid data structure in JSON files");
      return [];
    }
    
    // Create a map to store all folders by their path
    const folderMap: Record<string, FileSystemData> = {};
    
    // Keep track of all root items
    const rootItems: FileSystemData[] = [];
    
    // Process all files from dag data
    Object.entries(dag.data).forEach(([filename, fileData]: [string, any]) => {
      if (typeof fileData !== 'object' || fileData === null || !fileData.info) {
        return;
      }
      
      const filepath = fileData.info.filepath || filename;
      const programmingLanguage = fileData.info.programming_language;
      const fileDescription = fileData.info.file_description;
      const analysis = fileData.analysis || {};
      
      // Split the filepath to get directory parts and the filename
      const parts = filepath.split('/').filter((part: string) => part.trim() !== '');
      const fileName = parts.pop() || filename; // The last part is the filename
      
      // Create the file node
      const fileNode: FileSystemData = {
        name: fileName,
        type: "file",
        programming_language: programmingLanguage,
        file_description: fileDescription,
        analysis: analysis
      };
      
      if (parts.length === 0) {
        // This is a file in the root directory
        rootItems.push(fileNode);
        return;
      }
      
      // Build folder path and ensure each folder in the path exists
      let currentPath = "";
      let parentFolder: FileSystemData | null = null;
      
      for (let i = 0; i < parts.length; i++) {
        const part: string = parts[i];
        currentPath = currentPath ? `${currentPath}/${part}` : part;
        
        // Create folder if it doesn't exist yet
        if (!folderMap[currentPath]) {
          const folderNode: FileSystemData = {
            name: part,
            type: "folder",
            children: []
          };
          
          folderMap[currentPath] = folderNode;
          
          // Add to parent folder or root
          if (i === 0) {
            // This is a top-level folder
            rootItems.push(folderNode);
          } else {
            // This is a nested folder
            const parentPath = parts.slice(0, i).join('/');
            if (folderMap[parentPath] && folderMap[parentPath].children) {
              folderMap[parentPath].children!.push(folderNode);
            }
          }
        }
        
        // Update current parent folder
        parentFolder = folderMap[currentPath];
      }
      
      // Add the file to its parent folder
      if (parentFolder && parentFolder.children) {
        parentFolder.children.push(fileNode);
      }
    });
    
    // Log the structure to verify it's correct
    console.log('Parsed file system structure:', JSON.stringify(rootItems, null, 2));
    
    return rootItems;
  };

  const loadCodebaseData = async () => {
    try {
      // Use dynamic imports to load the JSON files
      let dag;
      let folderStructure;
      
      try {
        // Fetch from the API route instead of directly accessing the files
        const response = await fetch('/api/codebase-data');
        
        if (!response.ok) {
          const errorData = await response.json();
          console.error('API response error:', errorData);
          throw new Error(`Could not fetch JSON files: ${response.status} ${response.statusText}`);
        }
        
        const data = await response.json();
        dag = data.dag;
        folderStructure = data.folderStructure;
        
        console.log('Successfully loaded data from codebase_output folder');
      } catch (error) {
        console.warn('Could not load files from codebase_output, using fallback data', error);
        
        // Use fallback data if we can't load the files
        const simulatedData: FileSystemData[] = [
          // Top-level folders
          {
            name: "src",
            type: "folder",
            children: [
              { name: "index.js", type: "file", programming_language: "javascript" },
              { name: "styles.css", type: "file", programming_language: "css" },
              { 
                name: "components", 
                type: "folder",
                children: [
                  { name: "Header.jsx", type: "file", programming_language: "javascript" },
                  { name: "Footer.jsx", type: "file", programming_language: "javascript" },
                ]
              },
            ]
          },
          {
            name: "public",
            type: "folder",
            children: [
              { name: "logo.svg", type: "file", programming_language: "svg" },
              { name: "favicon.ico", type: "file" },
            ]
          },
          // Top-level files
          { name: "README.md", type: "file", programming_language: "markdown" },
          { name: "package.json", type: "file", programming_language: "json" },
          { name: ".env", type: "file" },
          { name: "requirements.txt", type: "file", programming_language: "text" }
        ];
        
        // Set data using the fallback data
        setFileSystemData(simulatedData);
        
        // Parse each root item and combine the results
        const allNodes: FileNode[] = [];
        const allConnections: { from: number; to: number }[] = [];
        let nextId = 1;
        
        simulatedData.forEach((rootItem) => {
          const parseResult = parseFileSystemData(rootItem, null, 0, 0, nextId);
          allNodes.push(...parseResult.nodes);
          allConnections.push(...parseResult.connections);
          nextId = parseResult.nextId;
        });
        
        setNodes(allNodes);
        setConnections(allConnections);
        
        // Skip the rest of the function
        return;
      }
      
      // Transform the loaded data into our FileSystemData format
      const fileSystemData = transformCodebaseData(dag, folderStructure);
      setFileSystemData(fileSystemData);
      
      // If we have multiple root items, create a parsedData for each and combine
      if (Array.isArray(fileSystemData)) {
        const allNodes: FileNode[] = [];
        const allConnections: { from: number; to: number }[] = [];
        let nextId = 1;
        
        fileSystemData.forEach((rootItem, rootIndex) => {
          // Pass the rootIndex to ensure unique positioning
          const parseResult = parseFileSystemData(rootItem, null, 0, rootIndex, nextId);
          allNodes.push(...parseResult.nodes);
          allConnections.push(...parseResult.connections);
          nextId = parseResult.nextId;
        });
        
        setNodes(allNodes);
        setConnections(allConnections);
      } else if (fileSystemData) {
        // Parse the data to create nodes and connections for a single root
        const parsedData = parseFileSystemData(fileSystemData);
        setNodes(parsedData.nodes);
        setConnections(parsedData.connections);
      }
      
    } catch (error) {
      console.error("Error in codebase data loading:", error);
      // Make sure loading state is turned off even if there's an error
      setIsLoading(false);
    }
  };

  // Function to load data from codebase_output/dag.json and folder_structure.json
  useEffect(() => {
    loadCodebaseData();
  }, []);
  
  // Fix: Ensure we turn off loading even if no nodes are found
  useEffect(() => {
    if (nodes.length > 0) {
      // Create a new object with positions for all nodes
      const initialPositions = nodes.reduce((acc, node) => {
        acc[node.id] = { x: node.x, y: node.y };
        return acc;
      }, {} as { [key: number]: { x: number; y: number } });
      
      setNodePositions(initialPositions);
      
      // Add a small delay before turning off loading to ensure state updates are processed
      const timer = setTimeout(() => {
        setIsLoading(false);
      }, 100);
      
      return () => clearTimeout(timer);
    } else {
      // If there are no nodes, we should still exit the loading state
      setIsLoading(false);
    }
  }, [nodes]);

  // Language mapping function
  const getLanguageIcon = (language: string | undefined): string => {
    if (!language) return "/icons/none.svg"

    // Normalize the language name to lowercase for case-insensitive matching
    const normalizedLang = language.toLowerCase().trim()

    // Map of language names and abbreviations to their icon files
    const languageMap: Record<string, string> = {
      // Programming languages
      agda: "/icons/agda.png",
      bash: "/icons/bash.png",
      shell: "/icons/bash.png",
      c: "/icons/c.png",
      csharp: "/icons/c#.png",
      "c#": "/icons/c#.png",
      "c++": "/icons/c++.png",
      cpp: "/icons/c++.png",
      clojurescript: "/icons/clojure.png",
      clojure: "/icons/clojure.png",
      coq: "/icons/coq.png",
      cryptol: "/icons/cryptol.png",
      dart: "/icons/dart.png",
      elixir: "/icons/elixir.png",
      erlang: "/icons/erlang.png",
      go: "/icons/go.png",
      golang: "/icons/go.png",
      haskell: "/icons/haskell.png",
      html: "/icons/html.png",
      idris: "/icons/idris.png",
      isabelle: "/icons/isabelle.png",
      java: "/icons/java.png",
      javascript: "/icons/js.png",
      js: "/icons/js.png",
      julia: "/icons/julia.png",
      kotlin: "/icons/kotlin.png",
      lean: "/icons/lean.png",
      lisp: "/icons/lisp.png",
      lua: "/icons/lua.png",
      markdown: "/icons/markdown.png",
      md: "/icons/markdown.png",
      mathematica: "/icons/mathematica.png",
      matlab: "/icons/matlab.png",
      mermaid: "/icons/mermaid.png",
      metamath: "/icons/metamath.png",
      nodejs: "/icons/nodejs.png",
      node: "/icons/nodejs.png",
      nosql: "/icons/nosql.png",
      "objective c": "/icons/objc.png",
      objc: "/icons/objc.png",
      "objective-c": "/icons/objc.png",
      ocaml: "/icons/ocaml.png",
      perl: "/icons/perl.png",
      php: "/icons/php.png",
      python: "/icons/python.png",
      purescript: "/icons/purescript.png",
      r: "/icons/r.png",
      reactjs: "/icons/react.png",
      react: "/icons/react.png",
      ruby: "/icons/ruby.png",
      rust: "/icons/rust.png",
      sage: "/icons/sage.png",
      scala: "/icons/scala.png",
      solidity: "/icons/solidity.png",
      sql: "/icons/sql.png",
      swift: "/icons/swift.png",
      systemverilog: "/icons/systemverilog.png",
      typescript: "/icons/typescript.png",
      ts: "/icons/typescript.png",
      "universal verification methodology": "/icons/uvm.png",
      uvm: "/icons/uvm.png",
      vale: "/icons/vale.png",
      verilog: "/icons/verilog.png",
      "very high-speed integrated circuit hardware description language": "/icons/vhdl.png",
      vhdl: "/icons/vhdl.png",
      css: "/icons/css.png",

      // File types
      "3d": "/icons/3d.png",
      word: "/icons/word.png",
      doc: "/icons/word.png",
      docx: "/icons/word.png",
      excel: "/icons/excel.png",
      xls: "/icons/excel.png",
      xlsx: "/icons/excel.png",
      spreadsheet: "/icons/excel.png",
      pdf: "/icons/pdf.png",
      slides: "/icons/pptx.png",
      powerpoint: "/icons/pptx.png",
      ppt: "/icons/pptx.png",
      pptx: "/icons/pptx.png",
      image: "/icons/image.png",
      video: "/icons/image.png",
      img: "/icons/image.png",
    }

    return languageMap[normalizedLang] || "/icons/none.svg"
  }

  // Get file type based on extension
  const getFileType = (filename: string): string => {
    if (!filename.includes(".")) return "unknown"

    const extension = filename.split(".").pop()?.toLowerCase() || ""

    // Map extensions to file types
    const extensionMap: Record<string, string> = {
      // 3D files
      obj: "3d",
      stl: "3d",
      fbx: "3d",
      glb: "3d",
      gltf: "3d",

      // Document files
      doc: "word",
      docx: "word",
      rtf: "word",

      // Spreadsheet files
      xls: "excel",
      xlsx: "excel",
      csv: "excel",

      // PDF files
      pdf: "pdf",

      // Presentation files
      ppt: "powerpoint",
      pptx: "powerpoint",

      // Image/Video files
      jpg: "image",
      jpeg: "image",
      png: "image",
      gif: "image",
      svg: "image",
      webp: "image",
      mp4: "video",
      webm: "video",
      mov: "video",

      // Programming languages
      agda: "agda",
      sh: "bash",
      bash: "bash",
      c: "c",
      cs: "csharp",
      cpp: "c++",
      hpp: "c++",
      clj: "clojure",
      cljs: "clojurescript",
      g: "coq",
      v: "coq",
      cry: "cryptol",
      dart: "dart",
      ex: "elixir",
      exs: "elixir",
      erl: "erlang",
      go: "golang",
      hs: "haskell",
      html: "html",
      idr: "idris",
      thy: "isabelle",
      java: "java",
      js: "javascript",
      jsx: "react",
      jl: "julia",
      kt: "kotlin",
      lean: "lean",
      lisp: "lisp",
      lua: "lua",
      md: "markdown",
      nb: "mathematica",
      m: "matlab",
      mmd: "mermaid",
      mm: "metamath",
      ml: "ocaml",
      pl: "perl",
      php: "php",
      py: "python",
      purs: "purescript",
      r: "r",
      rb: "ruby",
      rs: "rust",
      sage: "sage",
      scala: "scala",
      sol: "solidity",
      sql: "sql",
      swift: "swift",
      sv: "systemverilog",
      ts: "typescript",
      tsx: "typescript",
      vale: "vale",
      vg: "verilog",
      vhd: "vhdl",
      vhdl: "vhdl",
      css: "css"
    }

    return extensionMap[extension] || "unknown"
  }

  // Animate the background gradient
  useEffect(() => {
    const animateGradient = () => {
      const interval = setInterval(() => {
        setGradientPosition({
          x: Math.sin(Date.now() / 5000) * 100,
          y: Math.cos(Date.now() / 7000) * 100,
        })
      }, 50)

      return () => clearInterval(interval)
    }

    const animation = animateGradient()
    return () => animation()
  }, [])

    // Function to check if two nodes overlap
    const nodesOverlap = (node1: FileNode, node2: FileNode) => {
      const size1 = nodeSizes[node1.id] || { width: node1.width, height: node1.height }
      const size2 = nodeSizes[node2.id] || { width: node2.width, height: node2.height }
  
      // Use proper spacing based on node types
      const halfWidth1 = size1.width / 2
      const halfHeight1 = node1.fileType === "folder" ? size1.width / 2 : size1.height / 2
  
      const halfWidth2 = size2.width / 2
      const halfHeight2 = node2.fileType === "folder" ? size2.width / 2 : size2.height / 2
  
      // Increase the buffer space to ensure nodes are more separated
      const bufferSpace = 30 // Increased from 5px to 30px
      
      return (
        Math.abs(node1.x - node2.x) < halfWidth1 + halfWidth2 + bufferSpace && 
        Math.abs(node1.y - node2.y) < halfHeight1 + halfHeight2 + bufferSpace
      )
    }
  
    // Function to resolve node overlaps
    const resolveOverlaps = useCallback(() => {
      let iterations = 0;
      const maxIterations = 50; // Increased from 20 to 50 for more thorough resolution
      let hasOverlap = true;
  
      const tempNodes = [...nodes];
  
      while (hasOverlap && iterations < maxIterations) {
        hasOverlap = false;
        iterations++;
  
        // First check all pairs for overlaps
        for (let i = 0; i < tempNodes.length; i++) {
          for (let j = i + 1; j < tempNodes.length; j++) {
            if (nodesOverlap(tempNodes[i], tempNodes[j])) {
              hasOverlap = true;
  
              // Calculate repulsion vector
              const dx = tempNodes[j].x - tempNodes[i].x;
              const dy = tempNodes[j].y - tempNodes[i].y;
              const distance = Math.sqrt(dx * dx + dy * dy) || 1;
  
              // Calculate the minimum distance needed between nodes
              const size1 = nodeSizes[tempNodes[i].id] || { width: tempNodes[i].width, height: tempNodes[i].height };
              const size2 = nodeSizes[tempNodes[j].id] || { width: tempNodes[j].width, height: tempNodes[j].height };
              
              const minWidth = (size1.width / 2) + (size2.width / 2) + 40; // Add extra buffer
              const minHeight = 
                (tempNodes[i].fileType === "folder" ? size1.width / 2 : size1.height / 2) + 
                (tempNodes[j].fileType === "folder" ? size2.width / 2 : size2.height / 2) + 40;
              
              // Normalize and apply a stronger force based on how much overlap exists
              const moveX = (dx / distance) * Math.max(15, minWidth - distance); // Increased force
              const moveY = (dy / distance) * Math.max(15, minHeight - distance); // Increased force
  
              // Move nodes apart with more force for closer nodes
              tempNodes[i].x -= moveX * 0.5;
              tempNodes[i].y -= moveY * 0.5;
              tempNodes[j].x += moveX * 0.5;
              tempNodes[j].y += moveY * 0.5;
            }
          }
        }
      }
  
      // Only update if we're not actively dragging
      if (draggedNode === null) {
        setNodes(tempNodes);
        
        // Update node positions state to match
        const newPositions = { ...nodePositions };
        tempNodes.forEach(node => {
          newPositions[node.id] = { x: node.x, y: node.y };
        });
        setNodePositions(newPositions);
      }
    }, [nodes, nodeSizes, nodePositions, draggedNode]);
  
    // Apply overlap resolution when nodes or node sizes change
    useEffect(() => {
      // Add a small delay to ensure node sizes are calculated first
      const timer = setTimeout(() => {
        resolveOverlaps();
      }, 100);
      
      return () => clearTimeout(timer);
    }, [resolveOverlaps, nodeSizes]);

  const handleMouseDown = (e: React.MouseEvent) => {
    // Only initiate canvas dragging if we're not already dragging a node
    if (draggedNode === null) {
      setIsDragging(true)
      setDragStart({ x: e.clientX, y: e.clientY })
    }
  }

  // Update the handleNodeMouseDown function to also set the selected node
  const handleNodeMouseDown = (e: React.MouseEvent, nodeId: number) => {
    e.stopPropagation() // Prevent graph dragging when dragging a node
    setDraggedNode(nodeId)
    setIsDragging(false) // Ensure we're not doing canvas dragging
    setDragStart({ x: e.clientX, y: e.clientY })
    
    // Set the selected node when clicked (not when dragging)
    const clickedNode = nodes.find(node => node.id === nodeId);
    if (clickedNode) {
      setSelectedNode(clickedNode);
    }
  }

  // Update the handleMouseMove function to handle both graph and node dragging
  const handleMouseMove = (e: React.MouseEvent) => {
    if (draggedNode !== null) {
      // Node dragging
      const deltaX = e.clientX - dragStart.x
      const deltaY = e.clientY - dragStart.y

      setNodes(prevNodes => {
        return prevNodes.map(node => {
          if (node.id === draggedNode) {
            return {
              ...node,
              x: node.x + (deltaX / (containerRef.current?.clientWidth || 1000)) * 100,
              y: node.y + (deltaY / (containerRef.current?.clientHeight || 800)) * 100,
            };
          }
          return node;
        });
      });

      setDragStart({ x: e.clientX, y: e.clientY })
    } else if (isDragging) {
      // Graph dragging
      const deltaX = e.clientX - dragStart.x
      const deltaY = e.clientY - dragStart.y

      setGraphOffset((prev) => ({
        x: prev.x + deltaX,
        y: prev.y + deltaY,
      }))

      setDragStart({ x: e.clientX, y: e.clientY })
    }
  }

  // Update the handleMouseUp function to handle both graph and node dragging
  const handleMouseUp = () => {
    setIsDragging(false)
    setDraggedNode(null)
  }

  // Add zoom functions
  const zoomIn = () => {
    setZoomLevel((prev) => {
      const newZoom = Math.min(prev * 1.2, 3)

      // Adjust viewport to keep the center point fixed
      if (containerRef.current) {
        const containerRect = containerRef.current.getBoundingClientRect()
        const centerX = containerRect.width / 2
        const centerY = containerRect.height / 2

        // Calculate how much the viewport should move to maintain center
        const scaleChange = newZoom / prev
        const offsetX = (centerX - viewportOffset.x) * (1 - 1 / scaleChange)
        const offsetY = (centerY - viewportOffset.y) * (1 - 1 / scaleChange)

        setViewportOffset((prev) => ({
          x: prev.x - offsetX,
          y: prev.y - offsetY,
        }))
      }

      return newZoom
    })
  }

  const zoomOut = () => {
    setZoomLevel((prev) => {
      const newZoom = Math.max(prev / 1.2, 0.2)

      // Adjust viewport to keep the center point fixed
      if (containerRef.current) {
        const containerRect = containerRef.current.getBoundingClientRect()
        const centerX = containerRect.width / 2
        const centerY = containerRect.height / 2

        // Calculate how much the viewport should move to maintain center
        const scaleChange = newZoom / prev
        const offsetX = (centerX - viewportOffset.x) * (1 - 1 / scaleChange)
        const offsetY = (centerY - viewportOffset.y) * (1 - 1 / scaleChange)

        setViewportOffset((prev) => ({
          x: prev.x - offsetX,
          y: prev.y - offsetY,
        }))
      }

      return newZoom
    })
  }

  // Handle wheel events for zooming
  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault()
    if (e.deltaY < 0) {
      zoomIn()
    } else {
      zoomOut()
    }
  }

  // Add event listeners for dragging
  useEffect(() => {
    const container = containerRef.current
    if (!container) return

    const handleMouseLeave = () => {
      setIsDragging(false)
    }

    container.addEventListener("mouseleave", handleMouseLeave)

    return () => {
      container.removeEventListener("mouseleave", handleMouseLeave)
    }
  }, [])

  // Update the calculateIntersection function to use nodePositions
  const calculateIntersection = (fromNode: FileNode, toNode: FileNode) => {
    // Get node positions
    const fromX = fromNode.x
    const fromY = fromNode.y
    const toX = toNode.x
    const toY = toNode.y

    // Direction vector
    const dx = toX - fromX
    const dy = toY - fromY

    // Normalize direction vector
    const length = Math.sqrt(dx * dx + dy * dy)
    const ndx = dx / length
    const ndy = dy / length

    // Get node sizes
    const fromSize = nodeSizes[fromNode.id] || { width: fromNode.width, height: fromNode.height }
    const toSize = nodeSizes[toNode.id] || { width: toNode.width, height: toNode.height }

    // Calculate intersections based on shape type
    let fromIntersectX = fromX
    let fromIntersectY = fromY
    let toIntersectX = toX
    let toIntersectY = toY

    // From node intersection
    if (fromNode.fileType === "folder") {
      // Circle intersection
      const radius = fromSize.width / 2
      fromIntersectX = fromX + ndx * radius
      fromIntersectY = fromY + ndy * radius
    } else {
      // Rectangle or pill intersection
      const halfWidth = fromSize.width / 2
      const halfHeight = fromSize.height / 2
      const borderRadius = fromNode.fileType === "dependency" ? 32 : 16 // Pill has larger border radius

      // Determine which edge to intersect based on angle
      const angle = Math.atan2(dy, dx)

      // Adjust for border radius at corners
      let cornerAdjustment = 0

      // Right edge
      if (angle > -Math.PI / 4 && angle < Math.PI / 4) {
        cornerAdjustment =
          angle > 0
            ? Math.min(borderRadius * (1 - Math.cos(angle)), borderRadius)
            : Math.min(borderRadius * (1 - Math.cos(-angle)), borderRadius)
        fromIntersectX = fromX + halfWidth - cornerAdjustment
        fromIntersectY = fromY + halfHeight * Math.tan(angle)
      }
      // Bottom edge
      else if (angle >= Math.PI / 4 && angle < (3 * Math.PI) / 4) {
        cornerAdjustment =
          angle < Math.PI / 2
            ? Math.min(borderRadius * (1 - Math.sin(angle)), borderRadius)
            : Math.min(borderRadius * (1 - Math.sin(Math.PI - angle)), borderRadius)
        fromIntersectY = fromY + halfHeight - cornerAdjustment
        fromIntersectX = fromX + halfWidth / Math.tan(angle)
      }
      // Left edge
      else if (angle >= (3 * Math.PI) / 4 || angle < (-3 * Math.PI) / 4) {
        cornerAdjustment =
          angle > 0
            ? Math.min(borderRadius * (1 - Math.cos(Math.PI - angle)), borderRadius)
            : Math.min(borderRadius * (1 - Math.cos(Math.PI + angle)), borderRadius)
        fromIntersectX = fromX - halfWidth + cornerAdjustment
        fromIntersectY = fromY - halfHeight * Math.tan(angle)
      }
      // Top edge
      else {
        cornerAdjustment =
          angle > -Math.PI / 2
            ? Math.min(borderRadius * (1 - Math.sin(-angle)), borderRadius)
            : Math.min(borderRadius * (1 - Math.sin(-(Math.PI + angle))), borderRadius)
        fromIntersectY = fromY - halfHeight + cornerAdjustment
        fromIntersectX = fromX - halfWidth / Math.tan(angle)
      }
    }

    // To node intersection (reverse direction)
    if (toNode.fileType === "folder") {
      // Circle intersection
      const radius = toSize.width / 2
      const reverseAngle = Math.atan2(-dy, -dx)
      toIntersectX = toX + Math.cos(reverseAngle) * radius
      toIntersectY = toY + Math.sin(reverseAngle) * radius
    } else {
      // Rectangle or pill intersection
      const halfWidth = toSize.width / 2
      const halfHeight = toSize.height / 2
      const borderRadius = toNode.fileType === "dependency" ? 32 : 16 // Pill has larger border radius

      // Determine which edge to intersect based on angle (opposite direction)
      const reverseAngle = Math.atan2(-dy, -dx)

      // Adjust for border radius at corners
      let cornerAdjustment = 0

      // Right edge
      if (reverseAngle > -Math.PI / 4 && reverseAngle < Math.PI / 4) {
        cornerAdjustment =
          reverseAngle > 0
            ? Math.min(borderRadius * (1 - Math.cos(reverseAngle)), borderRadius)
            : Math.min(borderRadius * (1 - Math.cos(-reverseAngle)), borderRadius)
        toIntersectX = toX + halfWidth - cornerAdjustment
        toIntersectY = toY + halfHeight * Math.tan(reverseAngle)
      }
      // Bottom edge
      else if (reverseAngle >= Math.PI / 4 && reverseAngle < (3 * Math.PI) / 4) {
        cornerAdjustment =
          reverseAngle < Math.PI / 2
            ? Math.min(borderRadius * (1 - Math.sin(reverseAngle)), borderRadius)
            : Math.min(borderRadius * (1 - Math.sin(Math.PI - reverseAngle)), borderRadius)
        toIntersectY = toY + halfHeight - cornerAdjustment
        toIntersectX = toX + halfWidth / Math.tan(reverseAngle)
      }
      // Left edge
      else if (reverseAngle >= (3 * Math.PI) / 4 || reverseAngle < (-3 * Math.PI) / 4) {
        cornerAdjustment =
          reverseAngle > 0
            ? Math.min(borderRadius * (1 - Math.cos(Math.PI - reverseAngle)), borderRadius)
            : Math.min(borderRadius * (1 - Math.cos(Math.PI + reverseAngle)), borderRadius)
        toIntersectX = toX - halfWidth + cornerAdjustment
        toIntersectY = toY - halfHeight * Math.tan(reverseAngle)
      }
      // Top edge
      else {
        cornerAdjustment =
          reverseAngle > -Math.PI / 2
            ? Math.min(borderRadius * (1 - Math.sin(-reverseAngle)), borderRadius)
            : Math.min(borderRadius * (1 - Math.sin(-(Math.PI + reverseAngle))), borderRadius)
        toIntersectY = toY - halfHeight + cornerAdjustment
        toIntersectX = toX - halfWidth / Math.tan(reverseAngle)
      }
    }

    return {
      fromX: fromIntersectX,
      fromY: fromIntersectY,
      toX: toIntersectX,
      toY: toIntersectY,
    }
  }

  // Update the GlassyNode component to use nodePositions and handle node dragging
  const GlassyNode = ({ node, isHovered }: { node: FileNode; isHovered: boolean }) => {
    const [imageError, setImageError] = useState(false)
    const nodeSize = nodeSizes[node.id] || { width: node.width, height: node.height }
    const textRef = useRef<HTMLSpanElement>(null)
    const hasMeasured = useRef(false)

    // Adjust node size based on content only once
    useEffect(() => {
      if (textRef.current && !hasMeasured.current) {
        const textWidth = textRef.current.offsetWidth
        const iconWidth = node.fileType !== "folder" ? 28 : 0 // Icon width + padding
        const requiredWidth = textWidth + iconWidth + 24 // Add padding

        if (requiredWidth > nodeSize.width) {
          setNodeSizes((prev) => ({
            ...prev,
            [node.id]: {
              ...prev[node.id],
              width: requiredWidth,
            },
          }))
        }
        hasMeasured.current = true
      }
    }, [node.id, node.label]);

    // Common glass styling properties
    const glassStyles = {
      backgroundColor: isHovered ? "rgba(255, 255, 255, 0.07)" : "rgba(255, 255, 255, 0.04)",
      boxShadow: `
        inset 0 0.5px 0.5px 0 rgba(255, 255, 255, 0.15),
        inset 0 -0.5px 0.5px 0 rgba(0, 0, 0, 0.15),
        0 0 30px 0 rgba(255, 255, 255, 0.03)
      `,
      border: "1px solid rgba(255, 255, 255, 0.06)",
      backdropFilter: "blur(5px)",
      WebkitBackdropFilter: "blur(5px)",
    }

    // Common highlight overlay styles
    const highlightStyles = {
      background: `radial-gradient(
        circle at 30% 30%, 
        rgba(255, 255, 255, 0.12) 0%, 
        rgba(255, 255, 255, 0) 60%
      )`,
      opacity: 0.3,
    }

    // Common positioning style with zoom
    const getPositionStyle = () => ({
      left: `${node.x}px`,
      top: `${node.y}px`,
      transform: `translate(-50%, -50%)`,
      transformOrigin: "center",
      cursor: draggedNode === node.id ? "grabbing" : "grab",
    })

    // Determine if this is a file that should have an icon
    const isFile = node.fileType !== "folder"

    // Use N/A.svg if there was an error loading the image or if no language is specified
    const iconPath =
      isFile && !imageError ? getLanguageIcon(node.programmingLanguage || getFileType(node.label)) : "/icons/N/A.svg"

    // Handle image load error
    const handleImageError = () => {
      setImageError(true)
    }

    // Different shape based on node type and fileType
    const getNodeShape = () => {
      // Determine shape based on fileType
      if (node.fileType === "folder") {
        // Folder - Circle
        return (
          <div
            className={`absolute rounded-full inline-flex items-center justify-center transition-all duration-300
              ${isHovered ? "scale-105" : ""}`}
            style={{
              width: `${nodeSize.width}px`,
              height: `${nodeSize.width}px`, // Use width for circle
              ...getPositionStyle(),
              ...glassStyles,
            }}
            onMouseEnter={() => setHoveredNode(node.id)}
            onMouseLeave={() => setHoveredNode(null)}
            onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
          >
            <div className="absolute inset-0 rounded-full" style={highlightStyles} />
            <span ref={textRef} className="text-white/90 font-medium text-sm z-10 relative">
              {node.label}
            </span>
          </div>
        )
      } else if (node.fileType === "code") {
        // Code files - Rectangle
        return (
          <div
            className={`absolute inline-flex items-center justify-center rounded-[16px] transition-all duration-300
              ${isHovered ? "scale-105" : ""}`}
            style={{
              width: `${nodeSize.width}px`,
              height: `${nodeSize.height}px`,
              ...getPositionStyle(),
              ...glassStyles,
            }}
            onMouseEnter={() => setHoveredNode(node.id)}
            onMouseLeave={() => setHoveredNode(null)}
            onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
          >
            <div className="absolute inset-0 rounded-[16px]" style={highlightStyles} />

            {/* Container for label and icon */}
            <div className="flex items-center justify-center gap-2 z-10 relative">
              <div className="relative flex-shrink-0 w-5 h-5 flex items-center justify-center">
                <Image
                  src={iconPath || "/placeholder.svg"}
                  alt={`${node.programmingLanguage || getFileType(node.label)} icon`}
                  width={20}
                  height={20}
                  className="object-contain"
                  onError={handleImageError}
                  priority
                />
              </div>
              <span ref={textRef} className="text-white/90 font-medium text-sm">
                {node.label}
              </span>
            </div>
          </div>
        )
      } else if (node.fileType === "env") {
        // Environment files - Diamond
        return (
          <div
            className="absolute"
            style={{
              width: `${nodeSize.width}px`,
              height: `${nodeSize.height * 1.5}px`,
              ...getPositionStyle(),
            }}
          >
            {/* SVG for diamond with rounded corners */}
            <svg
              width="100%"
              height="100%"
              viewBox="0 0 100 100"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
              className={`absolute inset-0 transition-all duration-300 ${isHovered ? "scale-105" : ""}`}
              onMouseEnter={() => setHoveredNode(node.id)}
              onMouseLeave={() => setHoveredNode(null)}
              onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
            >
              {/* Main diamond shape with rounded corners */}
              <path
                d="M50 5C51 5 52 5.5 53 6L94 47C95 48 95.5 49 95.5 50C95.5 51 95 52 94 53L53 94C52 95 51 95.5 50 95.5C49 95.5 48 95 47 94L6 53C5 52 4.5 51 4.5 50C4.5 49 5 48 6 47L47 6C48 5.5 49 5 50 5Z"
                fill={isHovered ? "rgba(255, 255, 255, 0.07)" : "rgba(255, 255, 255, 0.04)"}
                style={{
                  filter: "drop-shadow(0 0 30px rgba(255, 255, 255, 0.03))",
                }}
              />

              {/* Border */}
              <path
                d="M50 5C51 5 52 5.5 53 6L94 47C95 48 95.5 49 95.5 50C95.5 51 95 52 94 53L53 94C52 95 51 95.5 50 95.5C49 95.5 48 95 47 94L6 53C5 52 4.5 51 4.5 50C4.5 49 5 48 6 47L47 6C48 5.5 49 5 50 5Z"
                stroke="rgba(255, 255, 255, 0.06)"
                strokeWidth="1"
                fill="none"
              />

              {/* Radial highlight */}
              <ellipse cx="30" cy="30" rx="40" ry="40" fill="url(#diamondGradient)" />

              <defs>
                <radialGradient
                  id="diamondGradient"
                  cx="0"
                  cy="0"
                  r="1"
                  gradientUnits="userSpaceOnUse"
                  gradientTransform="translate(30 30) rotate(90) scale(40)"
                >
                  <stop stopColor="rgba(255, 255, 255, 0.12)" stopOpacity="0.3" />
                  <stop offset="0.6" stopColor="rgba(255, 255, 255, 0)" stopOpacity="0" />
                </radialGradient>
              </defs>
            </svg>

            {/* Text label */}
            <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
              <div className="flex flex-col items-center justify-center gap-1">
                <div className="relative flex-shrink-0 w-5 h-5 flex items-center justify-center">
                  <Image
                    src="/icons/env.svg"
                    alt="Environment file"
                    width={20}
                    height={20}
                    className="object-contain"
                    onError={handleImageError}
                    priority
                  />
                </div>
                <span ref={textRef} className="text-white/90 font-medium text-sm z-10">
                  {node.label}
                </span>
              </div>
            </div>
          </div>
        )
      } else if (node.fileType === "readme") {
        // README files - Hexagon
        return (
          <div
            className="absolute"
            style={{
              width: `${nodeSize.width}px`,
              height: `${nodeSize.height * 1.5}px`,
              ...getPositionStyle(),
            }}
          >
            {/* SVG for hexagon with rounded corners */}
            <svg
              width="100%"
              height="100%"
              viewBox="0 0 100 90"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
              className={`absolute inset-0 transition-all duration-300 ${isHovered ? "scale-105" : ""}`}
              onMouseEnter={() => setHoveredNode(node.id)}
              onMouseLeave={() => setHoveredNode(null)}
              onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
            >
              {/* Main hexagon shape with rounded corners */}
              <path
                d="M50 0C52 0 54 1 55 2L95 25C97 26 98 28 98 30V60C98 62 97 64 95 65L55 88C54 89 52 90 50 90C48 90 46 89 45 88L5 65C3 64 2 62 2 60V30C2 28 3 26 5 25L45 2C46 1 48 0 50 0Z"
                fill={isHovered ? "rgba(255, 255, 255, 0.07)" : "rgba(255, 255, 255, 0.04)"}
                style={{
                  filter: "drop-shadow(0 0 30px rgba(255, 255, 255, 0.03))",
                }}
              />

              {/* Border */}
              <path
                d="M50 0C52 0 54 1 55 2L95 25C97 26 98 28 98 30V60C98 62 97 64 95 65L55 88C54 89 52 90 50 90C48 90 46 89 45 88L5 65C3 64 2 62 2 60V30C2 28 3 26 5 25L45 2C46 1 48 0 50 0Z"
                stroke="rgba(255, 255, 255, 0.06)"
                strokeWidth="1"
                fill="none"
              />

              {/* Radial highlight */}
              <ellipse cx="30" cy="30" rx="40" ry="40" fill="url(#hexagonGradient)" />

              <defs>
                <radialGradient
                  id="hexagonGradient"
                  cx="0"
                  cy="0"
                  r="1"
                  gradientUnits="userSpaceOnUse"
                  gradientTransform="translate(30 30) rotate(90) scale(40)"
                >
                  <stop stopColor="rgba(255, 255, 255, 0.12)" stopOpacity="0.3" />
                  <stop offset="0.6" stopColor="rgba(255, 255, 255, 0)" stopOpacity="0" />
                </radialGradient>
              </defs>
            </svg>

            {/* Text label */}
            <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
              <div className="flex flex-col items-center justify-center gap-1">
                <div className="relative flex-shrink-0 w-5 h-5 flex items-center justify-center">
                  <Image
                    src={iconPath || "/placeholder.svg"}
                    alt="README file"
                    width={20}
                    height={20}
                    className="object-contain"
                    onError={handleImageError}
                    priority
                  />
                </div>
                <span ref={textRef} className="text-white/90 font-medium text-sm z-10">
                  {node.label}
                </span>
              </div>
            </div>
          </div>
        )
      } else if (node.fileType === "dependency") {
        // Dependency files - Pill (rounded rectangle)
        return (
          <div
            className={`absolute inline-flex items-center justify-center rounded-[32px] transition-all duration-300
              ${isHovered ? "scale-105" : ""}`}
            style={{
              width: `${nodeSize.width}px`,
              height: `${nodeSize.height}px`,
              ...getPositionStyle(),
              ...glassStyles,
            }}
            onMouseEnter={() => setHoveredNode(node.id)}
            onMouseLeave={() => setHoveredNode(null)}
            onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
          >
            <div className="absolute inset-0 rounded-[32px]" style={highlightStyles} />
            <div className="flex items-center justify-center gap-2 z-10 relative">
              <div className="relative flex-shrink-0 w-5 h-5 flex items-center justify-center">
                <Image
                  src="/icons/package.svg"
                  alt="Dependency file"
                  width={20}
                  height={20}
                  className="object-contain"
                  onError={handleImageError}
                  priority
                />
              </div>
              <span ref={textRef} className="text-white/90 font-medium text-sm">
                {node.label}
              </span>
            </div>
          </div>
        )
      } else {
        // Regular files - Octagon or other shape
        return (
          <div
            className={`absolute inline-flex items-center justify-center rounded-[8px] transition-all duration-300
              ${isHovered ? "scale-105" : ""}`}
            style={{
              width: `${nodeSize.width}px`,
              height: `${nodeSize.height}px`,
              ...getPositionStyle(),
              ...glassStyles,
            }}
            onMouseEnter={() => setHoveredNode(node.id)}
            onMouseLeave={() => setHoveredNode(null)}
            onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
          >
            <div className="absolute inset-0 rounded-[8px]" style={highlightStyles} />
            <div className="flex items-center justify-center gap-2 z-10 relative">
              <div className="relative flex-shrink-0 w-5 h-5 flex items-center justify-center">
                <Image
                  src={iconPath || "/placeholder.svg"}
                  alt={`${node.programmingLanguage || getFileType(node.label)} icon`}
                  width={20}
                  height={20}
                  className="object-contain"
                  onError={handleImageError}
                  priority
                />
              </div>
              <span ref={textRef} className="text-white/90 font-medium text-sm">
                {node.label}
              </span>
            </div>
          </div>
        )
      }
    }

    return getNodeShape()
  }

  // Function to copy codebase_output files to public folder
  const copyCodebaseOutputFiles = () => {
    console.log("Adding copy function to help automate copying JSON files");
    // This function is meant to be called from a script or on-demand
    // to copy the JSON files from the project root to the Next.js public directory
    // In a real app, you would use a build script or API endpoint to do this
  };

  // Also need to move public files to be accessible
  useEffect(() => {
    const copyCodebaseOutputFiles = () => {
      console.log('Make sure to copy the codebase_output folder to the public directory for access');
      // In a real application, we would use a build step or server endpoint to access these files
    };
    
    copyCodebaseOutputFiles();
  }, []);

  // Sync node positions with nodes array when nodes change
  useEffect(() => {
    const newPositions: { [key: number]: { x: number; y: number } } = {};
    nodes.forEach(node => {
      newPositions[node.id] = { x: node.x, y: node.y };
    });
    setNodePositions(newPositions);
  }, [nodes]);

  // Add a function to close the dialog
  const closeDialog = () => {
    setSelectedNode(null);
  }

  // Add a refresh function
  const refreshData = useCallback(() => {
    setIsLoading(true);
    loadCodebaseData(); // You'll need to extract the data loading logic into a separate function
    setIsLoading(false);
  }, []);

  // Also update the legend to match the new styling
  return (
    <div
      ref={containerRef}
      className="relative w-full h-screen overflow-hidden cursor-move"
      style={{
        background: `
          radial-gradient(circle at ${50 + gradientPosition.x / 3}% ${50 + gradientPosition.y / 3}%, 
            rgba(40, 40, 40, 0.3) 0%, 
            rgba(0, 0, 0, 0) 50%),
          radial-gradient(circle at ${50 - gradientPosition.y / 2}% ${50 - gradientPosition.x / 2}%, 
            rgba(30, 30, 30, 0.2) 0%, 
            rgba(0, 0, 0, 0) 40%),
          radial-gradient(circle at ${50 + gradientPosition.y / 4}% ${50 - gradientPosition.x / 4}%,
            rgba(35, 35, 35, 0.2) 0%, 
            rgba(0, 0, 0, 0) 45%),
          radial-gradient(circle at ${50 - gradientPosition.x / 5}% ${50 + gradientPosition.y / 5}%, 
            rgba(25, 25, 25, 0.2) 0%, 
            rgba(0, 0, 0, 0) 35%),
          #000000
        `,
        transition: "background 0.5s ease",
        touchAction: "none", // Prevent default touch behaviors
      }}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
      onWheel={handleWheel}
      onMouseLeave={handleMouseUp} // Also release when mouse leaves the container
      onTouchStart={(e) => {
        // Handle touch events for mobile
        if (e.touches.length === 1) {
          const touch = e.touches[0];
          handleMouseDown({ clientX: touch.clientX, clientY: touch.clientY } as React.MouseEvent);
        }
      }}
      onTouchMove={(e) => {
        if (e.touches.length === 1) {
          const touch = e.touches[0];
          handleMouseMove({ clientX: touch.clientX, clientY: touch.clientY } as React.MouseEvent);
        }
      }}
      onTouchEnd={() => handleMouseUp()}
    >
      {isLoading ? (
        <div className="flex items-center justify-center w-full h-full text-white/80">
          <div className="text-center">
            <div className="mb-4 text-xl font-medium">Loading Codebase Diagram</div>
            <div className="w-12 h-12 border-t-2 border-white/30 border-r-2 border-white/30 rounded-full mx-auto animate-spin"></div>
          </div>
        </div>
      ) : (
        <>
          {/* Zoom container - apply zoom transformation to this wrapper */}
          <div
            className="absolute inset-0 origin-center"
            style={{
              transform: `scale(${zoomLevel})`,
              transformOrigin: "top left",
              left: `${viewportOffset.x}px`,
              top: `${viewportOffset.y}px`,
              width: "100%",
              height: "100%",
            }}
          >
            {/* Connection lines - rendered as SVG */}
            <svg className="absolute inset-0 w-full h-full pointer-events-none" style={{ overflow: "visible" }}>
              {connections.map((connection, index) => {
                const fromNode = nodes.find((n) => n.id === connection.from)
                const toNode = nodes.find((n) => n.id === connection.to)

                if (!fromNode || !toNode || !containerRef.current) return null

                const isHighlighted = hoveredNode === fromNode.id || hoveredNode === toNode.id

                // Calculate intersection points
                const { fromX, fromY, toX, toY } = calculateIntersection(fromNode, toNode)

                return (
                  <line
                    key={index}
                    x1={fromX}
                y1={fromY}
                x2={toX}
                y2={toY}
                    stroke={isHighlighted ? "rgba(255, 255, 255, 0.7)" : "rgba(255, 255, 255, 0.2)"}
                    strokeWidth={isHighlighted ? 1.5 : 0.75}
                    strokeDasharray={isHighlighted ? "none" : "4 4"}
                    className="transition-all duration-300"
                  />
                )
              })}
            </svg>

            {/* Nodes */}
            {nodes.map((node) => (
              <GlassyNode key={node.id} node={node} isHovered={hoveredNode === node.id} />
            ))}
          </div>
        </>
      )}

      {/* Legend - outside zoom container to stay fixed */}
      {!isLoading && (
        <div
          className="absolute bottom-6 right-6 flex flex-col gap-2 backdrop-blur-[5px] p-3 rounded-lg border border-white/10"
          style={{
            backgroundColor: "rgba(255, 255, 255, 0.03)",
            boxShadow: `
              inset 0 0.5px 0.5px 0 rgba(255, 255, 255, 0.1),
              inset 0 -0.5px 0.5px 0 rgba(0, 0, 0, 0.1),
              0 0 30px 0 rgba(255, 255, 255, 0.02)
            `,
            zIndex: 1000,
          }}
        >
          <div className="text-white/80 text-xs font-medium mb-1">Node Types</div>
          <div className="inline-flex items-center gap-2">
            <div className="w-5 h-5 rounded-full bg-white/[0.04] border border-white/[0.06] flex items-center justify-center">
              <div className="w-3 h-3 rounded-full bg-white/[0.15]"></div>
            </div>
            <span className="text-white/70 text-xs">Folder</span>
          </div>
          <div className="inline-flex items-center gap-2">
            <div className="w-5 h-5 flex items-center justify-center">
              <div className="w-4 h-3 rounded-[4px] bg-white/[0.04] border border-white/[0.06]"></div>
            </div>
            <span className="text-white/70 text-xs">Code File</span>
          </div>
          <div className="inline-flex items-center gap-2">
            <svg width="20" height="20" viewBox="0 0 100 90" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path
                d="M50 0C52 0 54 1 55 2L95 25C97 26 98 28 98 30V60C98 62 97 64 95 65L55 88C54 89 52 90 50 90C48 90 46 89 45 88L5 65C3 64 2 62 2 60V30C2 28 3 26 5 25L45 2C46 1 48 0 50 0Z"
                fill="rgba(255, 255, 255, 0.04)"
                stroke="rgba(255, 255, 255, 0.06)"
                strokeWidth="1"
              />
            </svg>
            <span className="text-white/70 text-xs">README File</span>
          </div>
          <div className="inline-flex items-center gap-2">
            <svg width="20" height="20" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path
                d="M50 5C51 5 52 5.5 53 6L94 47C95 48 95.5 49 95.5 50C95.5 51 95 52 94 53L53 94C52 95 51 95.5 50 95.5C49 95.5 48 95 47 94L6 53C5 52 4.5 51 4.5 50C4.5 49 5 48 6 47L47 6C48 5.5 49 5 50 5Z"
                fill="rgba(255, 255, 255, 0.04)"
                stroke="rgba(255, 255, 255, 0.06)"
                strokeWidth="1"
              />
            </svg>
            <span className="text-white/70 text-xs">Environment File</span>
          </div>
          <div className="inline-flex items-center gap-2">
            <div className="w-5 h-5 flex items-center justify-center">
              <div className="w-4 h-2.5 rounded-full bg-white/[0.04] border border-white/[0.06]"></div>
            </div>
            <span className="text-white/70 text-xs">Dependencies File</span>
          </div>
          <div className="inline-flex items-center gap-2">
            <div className="w-5 h-5 flex items-center justify-center">
              <div className="w-4 h-3 rounded-[2px] bg-white/[0.04] border border-white/[0.06]"></div>
            </div>
            <span className="text-white/70 text-xs">Regular File</span>
          </div>
          <div className="inline-flex items-center gap-2 mt-1">
            <div className="w-3 h-0.5 bg-white/20"></div>
            <span className="text-white/70 text-xs">Connection</span>
          </div>
        </div>
      )}

      {/* Drag instruction - outside zoom container to stay fixed */}
      {!isLoading && (
        <div
          className="absolute bottom-6 left-6 text-white/70 text-xs flex items-center gap-2 backdrop-blur-[5px] p-2 rounded-lg border border-white/10"
          style={{
            backgroundColor: "rgba(255, 255, 255, 0.03)",
            boxShadow: `
              inset 0 0.5px 0.5px 0 rgba(255, 255, 255, 0.1),
              inset 0 -0.5px 0.5px 0 rgba(0, 0, 0, 0.1),
              0 0 30px 0 rgba(255, 255, 255, 0.02)
            `,
          }}
        >
          <svg
            xmlns="http://www.w3.org/2000/svg"
            width="16"
            height="16"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M5 9l4-4 4 4" />
            <path d="M5 15l4 4 4-4" />
            <path d="M19 9l-4-4-4 4" />
            <path d="M19 15l-4 4-4-4" />
          </svg>
          Click and drag to pan canvas • Scroll to zoom
        </div>
      )}

      {/* Zoom Controls - outside zoom container to stay fixed */}
      {!isLoading && (
        <div
          className="absolute top-6 right-6 flex items-center gap-2 backdrop-blur-[5px] p-2 rounded-lg border border-white/10"
          style={{
            backgroundColor: "rgba(255, 255, 255, 0.03)",
            boxShadow: `
              inset 0 0.5px 0.5px 0 rgba(255, 255, 255, 0.1),
              inset 0 -0.5px 0.5px 0 rgba(0, 0, 0, 0.1),
              0 0 30px 0 rgba(255, 255, 255, 0.02)
            `,
            zIndex: 1000,
          }}
        >
          <button
            className="w-8 h-8 rounded-md flex items-center justify-center bg-white/10 hover:bg-white/20 transition-colors"
            onClick={zoomOut}
            aria-label="Zoom out"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="text-white/80"
            >
              <line x1="5" y1="12" x2="19" y2="12" />
            </svg>
          </button>
          <div className="text-white/80 text-xs font-medium px-1">{Math.round(zoomLevel * 100)}%</div>
          <button
            className="w-8 h-8 rounded-md flex items-center justify-center bg-white/10 hover:bg-white/20 transition-colors"
            onClick={zoomIn}
            aria-label="Zoom in"
          >
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className="text-white/80"
            >
              <line x1="12" y1="5" x2="12" y2="19" />
              <line x1="5" y1="12" x2="19" y2="12" />
            </svg>
          </button>
        </div>
        
      )}

      {/* Node Dialog */}
      {selectedNode && (
        <div 
          className="fixed inset-0 flex items-center justify-center z-50 bg-black/50 backdrop-blur-sm"
          onClick={(e) => {
            // Close dialog when clicking on the backdrop (outside the dialog content)
            if (e.target === e.currentTarget) {
              closeDialog();
            }
          }}
        >
          <div 
            className="bg-gray-800/90 rounded-xl p-6 max-w-3xl w-full shadow-2xl border border-white/10 max-h-[85vh] overflow-y-auto"
            onClick={(e) => e.stopPropagation()} // Prevent clicks inside dialog from closing it
            onWheel={(e) => e.stopPropagation()} // Stop wheel events from reaching the graph container
          >
            {/* Dialog content remains the same */}
            <div className="flex justify-between items-center mb-6">
              <div className="flex items-center gap-3">
                <div className="relative flex-shrink-0 w-8 h-8 flex items-center justify-center bg-gray-700/50 rounded-lg">
                  <Image
                    src={selectedNode.programmingLanguage ? getLanguageIcon(selectedNode.programmingLanguage) : "/icons/none.svg"}
                    alt={selectedNode.programmingLanguage || "File"}
                    width={28}
                    height={28}
                    className="object-contain"
                    onError={(e) => {
                      const target = e.target as HTMLImageElement;
                      target.src = "/icons/none.svg";
                    }}
                    priority
                  />
                </div>
                <h3 className="text-white text-xl font-medium">{selectedNode.label}</h3>
              </div>
              <button 
                onClick={closeDialog}
                className="text-white/70 hover:text-white hover:bg-white/10 rounded-full p-1.5 transition-colors"
                aria-label="Close dialog"
              >
                <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <line x1="18" y1="6" x2="6" y2="18"></line>
                  <line x1="6" y1="6" x2="18" y2="18"></line>
                </svg>
              </button>
            </div>

            <div className="text-white space-y-6">
              {/* Basic Info Card */}
              <div className="bg-white/5 rounded-lg p-4 border border-white/5">
                <h4 className="text-white/80 text-sm font-medium uppercase tracking-wider mb-3">Basic Information</h4>
                <div className="grid grid-cols-2 gap-3 text-sm">
                  <div className="flex flex-col">
                    <span className="text-white/50 text-xs">Type</span>
                    <span className="text-white/90">{selectedNode.fileType || "Unknown"}</span>
                  </div>
                  
                  {selectedNode.programmingLanguage && (
                    <div className="flex flex-col">
                      <span className="text-white/50 text-xs">Language</span>
                      <span className="text-white/90">{selectedNode.programmingLanguage}</span>
                    </div>
                  )}
                </div>
              </div>
              
              {/* Description Card */}
              {(!selectedNode.analysis || Object.keys(selectedNode.analysis).length === 0) && selectedNode.file_description && (
                <div className="bg-white/5 rounded-lg p-4 border border-white/5">
                  <h4 className="text-white/80 text-sm font-medium uppercase tracking-wider mb-3">Description</h4>
                  <p className="text-white/90 text-sm leading-relaxed">{selectedNode.file_description}</p>
                </div>
              )}
              
              {/* Analysis Card */}
              {selectedNode.analysis && Object.keys(selectedNode.analysis).length > 0 && (
                <div className="bg-white/5 rounded-lg p-4 border border-white/5">
                  <h4 className="text-white/80 text-sm font-medium uppercase tracking-wider mb-3">Analysis</h4>
                  <div className="space-y-4">
                    {Object.entries(selectedNode.analysis).map(([key, value]) => {
                      // Skip empty values, empty objects/arrays, and raw_lines
                      if (
                        value === null || 
                        value === undefined || 
                        value === "" || 
                        (typeof value === "object" && Object.keys(value).length === 0) ||
                        key === "rawc_lines" // Skip raw_lines key
                      ) {
                        return null;
                      }
                      
                      return (
                        <div key={key} className="border-b border-white/10 pb-3 last:border-0 last:pb-0">
                          <div className="font-medium text-white/80 text-sm mb-1.5 capitalize">
                            {key.replace(/_/g, ' ')}:
                          </div>
                          {typeof value === "object" ? (
                            <div className="ml-2">
                              {Array.isArray(value) ? (
                                // Handle arrays
                                <div className="space-y-2">
                                  {value.length === 0 ? (
                                    <div className="text-white/60 text-sm italic">Empty array</div>
                                  ) : (
                                    value.map((item, index) => (
                                      <div key={index} className="bg-black/20 rounded p-2">
                                        {typeof item === "object" ? (
                                          // Nested object in array
                                          <div className="space-y-1">
                                            {Object.entries(item).map(([itemKey, itemValue]) => (
                                              <div key={itemKey} className="grid grid-cols-[120px_1fr] gap-2 text-sm">
                                                <div className="text-white/60 font-medium capitalize">{itemKey.replace(/_/g, ' ')}:</div>
                                                <div className="text-white/90 break-words">
                                                  {typeof itemValue === "object" 
                                                    ? <pre className="bg-black/30 p-2 rounded text-xs font-mono overflow-x-auto whitespace-pre-wrap">{JSON.stringify(itemValue, null, 2)}</pre>
                                                    : String(itemValue)}
                                                </div>
                                              </div>
                                            ))}
                                          </div>
                                        ) : (
                                          // Simple value in array
                                          <div className="text-white/90 text-sm">{String(item)}</div>
                                        )}
                                      </div>
                                    ))
                                  )}
                                </div>
                              ) : (
                                // Handle objects
                                <div className="space-y-2 bg-black/20 rounded p-3">
                                  {Object.entries(value).map(([subKey, subValue]) => (
                                    <div key={subKey} className="grid grid-cols-[120px_1fr] gap-2 text-sm border-b border-white/5 last:border-0 pb-2 last:pb-0">
                                      <div className="text-white/60 font-medium capitalize">{subKey.replace(/_/g, ' ')}:</div>
                                      <div className="text-white/90 break-words">
                                        {typeof subValue === "object" ? (
                                          // Handle nested objects
                                          subValue === null ? (
                                            <span className="text-white/60 italic">null</span>
                                          ) : Object.keys(subValue).length === 0 ? (
                                            <span className="text-white/60 italic">empty object</span>
                                          ) : (
                                            <div className="space-y-1 bg-black/30 p-2 rounded">
                                              {Object.entries(subValue).map(([nestedKey, nestedValue]) => (
                                                <div key={nestedKey} className="grid grid-cols-[100px_1fr] gap-1 text-xs">
                                                  <div className="text-white/60 font-medium capitalize">{nestedKey.replace(/_/g, ' ')}:</div>
                                                  <div className="text-white/90">
                                                    {typeof nestedValue === "object" 
                                                      ? <pre className="bg-black/20 p-1.5 rounded text-xs font-mono overflow-x-auto whitespace-pre-wrap">{JSON.stringify(nestedValue, null, 2)}</pre>
                                                      : String(nestedValue)}
                                                  </div>
                                                </div>
                                              ))}
                                            </div>
                                          )
                                        ) : (
                                          // Simple value
                                          String(subValue)
                                        )}
                                      </div>
                                    </div>
                                  ))}
                                </div>
                              )}
                            </div>
                          ) : (
                            // Simple string/number/boolean value
                            <div className="ml-2 text-sm text-white/80 whitespace-pre-wrap">
                              {String(value)}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              )}
              
              {/* Relationships Card */}
              <div className="bg-white/5 rounded-lg p-4 border border-white/5">
                <h4 className="text-white/80 text-sm font-medium uppercase tracking-wider mb-3">
                  {selectedNode.fileType === "folder" ? "Contains" : "Parent Folder"}
                </h4>
                
                {selectedNode.fileType === "folder" ? (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {connections
                      .filter(conn => conn.from === selectedNode.id)
                      .map(conn => {
                        const childNode = nodes.find(n => n.id === conn.to);
                        return childNode ? (
                          <div key={childNode.id} className="flex items-center gap-2 p-2 rounded bg-white/5 hover:bg-white/10 transition-colors">
                            <div className="w-5 h-5 flex-shrink-0">
                              <Image
                                src={childNode.programmingLanguage ? getLanguageIcon(childNode.programmingLanguage) : "/icons/none.svg"}
                                alt={childNode.programmingLanguage || "File"}
                                width={20}
                                height={20}
                                className="object-contain"
                                onError={(e) => {
                                  const target = e.target as HTMLImageElement;
                                  target.src = "/icons/none.svg";
                                }}
                              />
                            </div>
                            <span className="text-white/90 text-sm truncate">{childNode.label}</span>
                          </div>
                        ) : null;
                      })}
                  </div>
                ) : (
                  <div className="space-y-2">
                    {connections
                      .filter(conn => conn.to === selectedNode.id)
                      .map(conn => {
                        const parentNode = nodes.find(n => n.id === conn.from);
                        return parentNode ? (
                          <div key={parentNode.id} className="flex items-center gap-2 p-2 rounded bg-white/5">
                            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-white/60">
                              <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path>
                            </svg>
                            <span className="text-white/90 text-sm">{parentNode.label}</span>
                          </div>
                        ) : null;
                      })}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Add a refresh button to your UI */}
      <button 
        onClick={refreshData}
        className="absolute top-4 left-4 bg-white/10 hover:bg-white/20 text-white/80 p-2 rounded-md flex items-center gap-2 transition-colors z-10"
      >
        <svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M21.5 2v6h-6M2.5 22v-6h6M2 11.5a10 10 0 0 1 18.8-4.3M22 12.5a10 10 0 0 1-18.8 4.2"/>
        </svg>
        <span>Refresh</span>
      </button>
    </div>
    
  )
}