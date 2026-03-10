"use client"

import type React from "react"

import { useState, useEffect, useRef } from "react"

export default function EnhancedGlassWireframe() {
  // Complex node data with positions and labels
  const nodes = [
    // Core systems - Circle
    { id: 1, x: 50, y: 50, label: "Core API", width: 140, height: 140, type: "core" },

    // Main services - Rectangle
    { id: 2, x: 30, y: 25, label: "User Service", width: 130, height: 60, type: "service" },
    { id: 3, x: 70, y: 25, label: "Auth Service", width: 130, height: 60, type: "service" },
    { id: 4, x: 20, y: 50, label: "Data Service", width: 130, height: 60, type: "service" },
    { id: 5, x: 80, y: 50, label: "Notification Service", width: 150, height: 60, type: "service" },
    { id: 6, x: 30, y: 75, label: "Payment Service", width: 140, height: 60, type: "service" },
    { id: 7, x: 70, y: 75, label: "Analytics Service", width: 150, height: 60, type: "service" },

    // Databases - Hexagon
    { id: 8, x: 15, y: 35, label: "User DB", width: 100, height: 90, type: "database" },
    { id: 9, x: 85, y: 35, label: "Auth DB", width: 100, height: 90, type: "database" },
    { id: 10, x: 10, y: 65, label: "Data DB", width: 100, height: 90, type: "database" },
    { id: 11, x: 90, y: 65, label: "Analytics DB", width: 120, height: 90, type: "database" },

    // External systems - Diamond
    { id: 12, x: 50, y: 10, label: "Identity Provider", width: 150, height: 150, type: "external" },
    { id: 13, x: 15, y: 90, label: "Payment Gateway", width: 150, height: 150, type: "external" },
    { id: 14, x: 50, y: 90, label: "Email Service", width: 130, height: 130, type: "external" },
    { id: 15, x: 85, y: 90, label: "Analytics Platform", width: 160, height: 160, type: "external" },

    // Client applications - Pill
    { id: 16, x: 30, y: 5, label: "Web App", width: 110, height: 50, type: "client" },
    { id: 17, x: 50, y: 5, label: "Mobile App", width: 110, height: 50, type: "client" },
    { id: 18, x: 70, y: 5, label: "Admin Portal", width: 120, height: 50, type: "client" },

    // Additional services - Rectangle
    { id: 19, x: 5, y: 20, label: "Logging Service", width: 140, height: 60, type: "service" },
    { id: 20, x: 95, y: 20, label: "Monitoring Service", width: 160, height: 60, type: "service" },
    { id: 21, x: 5, y: 50, label: "Cache Service", width: 130, height: 60, type: "service" },
    { id: 22, x: 95, y: 50, label: "Queue Service", width: 130, height: 60, type: "service" },
    { id: 23, x: 5, y: 80, label: "Storage Service", width: 140, height: 60, type: "service" },
    { id: 24, x: 95, y: 80, label: "CDN Service", width: 120, height: 60, type: "service" },
  ]

  // Add state variables for node dragging and zoom level at the top of the component
  const [draggedNode, setDraggedNode] = useState<number | null>(null)
  const [zoomLevel, setZoomLevel] = useState<number>(1)
  const [nodePositions, setNodePositions] = useState<{ [key: number]: { x: number; y: number } }>(
    nodes.reduce((acc, node) => ({ ...acc, [node.id]: { x: node.x, y: node.y } }), {}),
  )
  const [hoveredNode, setHoveredNode] = useState<number | null>(null)
  const [gradientPosition, setGradientPosition] = useState({ x: 0, y: 0 })
  const [graphOffset, setGraphOffset] = useState({ x: 0, y: 0 })
  const [isDragging, setIsDragging] = useState(false)
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 })
  const containerRef = useRef<HTMLDivElement>(null)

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

  const handleMouseDown = (e: React.MouseEvent) => {
    setIsDragging(true)
    setDragStart({ x: e.clientX, y: e.clientY })
  }

  // Add a function to handle node dragging
  const handleNodeMouseDown = (e: React.MouseEvent, nodeId: number) => {
    e.stopPropagation() // Prevent graph dragging when dragging a node
    setDraggedNode(nodeId)
    setDragStart({ x: e.clientX, y: e.clientY })
  }

  // Update the handleMouseMove function to handle both graph and node dragging
  const handleMouseMove = (e: React.MouseEvent) => {
    if (draggedNode !== null) {
      // Node dragging
      const deltaX = e.clientX - dragStart.x
      const deltaY = e.clientY - dragStart.y

      setNodePositions((prev) => {
        const containerWidth = containerRef.current?.clientWidth || 1000
        const containerHeight = containerRef.current?.clientHeight || 800

        // Calculate new position in percentage
        const deltaXPercent = (deltaX / containerWidth) * 100
        const deltaYPercent = (deltaY / containerHeight) * 100

        return {
          ...prev,
          [draggedNode]: {
            x: Math.max(0, Math.min(100, prev[draggedNode].x + deltaXPercent)),
            y: Math.max(0, Math.min(100, prev[draggedNode].y + deltaYPercent)),
          },
        }
      })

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
    setZoomLevel((prev) => Math.min(prev + 0.1, 2.5))
  }

  const zoomOut = () => {
    setZoomLevel((prev) => Math.max(prev - 0.1, 0.5))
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

  // Complex connection data
  const connections = [
    // Core API connections
    { from: 1, to: 2 },
    { from: 1, to: 3 },
    { from: 1, to: 4 },
    { from: 1, to: 5 },
    { from: 1, to: 6 },
    { from: 1, to: 7 },

    // Database connections
    { from: 2, to: 8 },
    { from: 3, to: 9 },
    { from: 4, to: 10 },
    { from: 7, to: 11 },

    // External system connections
    { from: 2, to: 12 },
    { from: 3, to: 12 },
    { from: 6, to: 13 },
    { from: 5, to: 14 },
    { from: 7, to: 15 },

    // Client application connections
    { from: 16, to: 1 },
    { from: 17, to: 1 },
    { from: 18, to: 1 },

    // Additional service connections
    { from: 19, to: 1 },
    { from: 20, to: 1 },
    { from: 21, to: 4 },
    { from: 22, to: 5 },
    { from: 23, to: 4 },
    { from: 24, to: 5 },

    // Cross-service connections
    { from: 2, to: 5 },
    { from: 3, to: 5 },
    { from: 6, to: 7 },
    { from: 19, to: 20 },
    { from: 21, to: 22 },
    { from: 23, to: 24 },

    // More complex relationships
    { from: 16, to: 2 },
    { from: 17, to: 2 },
    { from: 18, to: 3 },
    { from: 5, to: 7 },
    { from: 4, to: 7 },
    { from: 2, to: 6 },
  ]

  // Update the calculateIntersection function to use nodePositions
  const calculateIntersection = (
    fromNode: (typeof nodes)[0],
    toNode: (typeof nodes)[0],
    containerWidth: number,
    containerHeight: number,
  ) => {
    // Convert percentages to actual pixels based on container size
    const fromPosition = nodePositions[fromNode.id]
    const toPosition = nodePositions[toNode.id]

    const fromX = (fromPosition.x / 100) * containerWidth
    const fromY = (fromPosition.y / 100) * containerHeight
    const toX = (toPosition.x / 100) * containerWidth
    const toY = (toPosition.y / 100) * containerHeight

    // Direction vector
    const dx = toX - fromX
    const dy = toY - fromY

    // Normalize direction vector
    const length = Math.sqrt(dx * dx + dy * dy)
    const ndx = dx / length
    const ndy = dy / length

    // Calculate intersections based on shape type
    let fromIntersectX = fromX
    let fromIntersectY = fromY
    let toIntersectX = toX
    let toIntersectY = toY

    // From node intersection
    if (fromNode.type === "core") {
      // Circle intersection
      const radius = fromNode.width / 2
      fromIntersectX = fromX + ndx * radius
      fromIntersectY = fromY + ndy * radius
    } else if (fromNode.type === "database") {
      // Hexagon intersection - approximation with curved edges
      const angle = Math.atan2(dy, dx)
      const hexRadius = (fromNode.width / 2) * 0.95 // Slightly reduced to account for curved edges
      fromIntersectX = fromX + Math.cos(angle) * hexRadius
      fromIntersectY = fromY + Math.sin(angle) * hexRadius
    } else if (fromNode.type === "external") {
      // Diamond intersection - approximation with curved edges
      const angle = Math.atan2(dy, dx)
      const diamondRadius = (fromNode.width / 2) * 0.65 // Adjusted for diamond shape with curved edges
      fromIntersectX = fromX + Math.cos(angle) * diamondRadius
      fromIntersectY = fromY + Math.sin(angle) * diamondRadius
    } else {
      // Rectangle or pill intersection
      const halfWidth = fromNode.width / 2
      const halfHeight = fromNode.height / 2
      const borderRadius = fromNode.type === "client" ? 25 : 16 // Pill has larger border radius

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
    if (toNode.type === "core") {
      // Circle intersection
      const radius = toNode.width / 2
      const reverseAngle = Math.atan2(-dy, -dx)
      toIntersectX = toX + Math.cos(reverseAngle) * radius
      toIntersectY = toY + Math.sin(reverseAngle) * radius
    } else if (toNode.type === "database") {
      // Hexagon intersection - approximation with curved edges
      const reverseAngle = Math.atan2(-dy, -dx)
      const hexRadius = (toNode.width / 2) * 0.95 // Slightly reduced to account for curved edges
      toIntersectX = toX + Math.cos(reverseAngle) * hexRadius
      toIntersectY = toY + Math.sin(reverseAngle) * hexRadius
    } else if (toNode.type === "external") {
      // Diamond intersection - approximation with curved edges
      const reverseAngle = Math.atan2(-dy, -dx)
      const diamondRadius = (toNode.width / 2) * 0.65 // Adjusted for diamond shape with curved edges
      toIntersectX = toX + Math.cos(reverseAngle) * diamondRadius
      toIntersectY = toY + Math.sin(reverseAngle) * diamondRadius
    } else {
      // Rectangle or pill intersection
      const halfWidth = toNode.width / 2
      const halfHeight = toNode.height / 2
      const borderRadius = toNode.type === "client" ? 25 : 16 // Pill has larger border radius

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

    // Convert back to percentage
    return {
      fromX: (fromIntersectX / containerWidth) * 100,
      fromY: (fromIntersectY / containerHeight) * 100,
      toX: (toIntersectX / containerWidth) * 100,
      toY: (toIntersectY / containerHeight) * 100,
    }
  }

  // Update the GlassyNode component to use nodePositions and handle node dragging
  const GlassyNode = ({ node, isHovered }: { node: (typeof nodes)[0]; isHovered: boolean }) => {
    // Get the current position from nodePositions state
    const position = nodePositions[node.id]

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
      left: `calc(${position.x}% + ${graphOffset.x}px)`,
      top: `calc(${position.y}% + ${graphOffset.y}px)`,
      transform: `translate(-50%, -50%)`,
      transformOrigin: "center",
      cursor: draggedNode === node.id ? "grabbing" : "grab",
    })

    // Different shape based on node type
    const getNodeShape = () => {
      switch (node.type) {
        case "core":
          return (
            <div
              className={`absolute rounded-full inline-flex items-center justify-center transition-all duration-300
                ${isHovered ? "scale-105" : ""}`}
              style={{
                width: `${node.width}px`,
                height: `${node.width}px`, // Use width for circle
                ...getPositionStyle(),
                ...glassStyles,
              }}
              onMouseEnter={() => setHoveredNode(node.id)}
              onMouseLeave={() => setHoveredNode(null)}
              onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
            >
              <div className="absolute inset-0 rounded-full" style={highlightStyles} />
              <span className="text-white/90 font-medium text-sm z-10 relative">{node.label}</span>
            </div>
          )

        case "database": {
          // Create a container for the hexagon
          return (
            <div
              className="absolute"
              style={{
                width: `${node.width}px`,
                height: `${node.height}px`,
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
                <span className="text-white/90 font-medium text-sm z-10">{node.label}</span>
              </div>
            </div>
          )
        }

        case "external": {
          // Create a container for the diamond
          return (
            <div
              className="absolute"
              style={{
                width: `${node.width}px`,
                height: `${node.height}px`,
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
                <span className="text-white/90 font-medium text-sm z-10">{node.label}</span>
              </div>
            </div>
          )
        }

        case "client":
          return (
            <div
              className={`absolute inline-flex items-center justify-center rounded-[32px] transition-all duration-300
                ${isHovered ? "scale-105" : ""}`}
              style={{
                width: `${node.width}px`,
                height: `${node.height}px`,
                ...getPositionStyle(),
                ...glassStyles,
              }}
              onMouseEnter={() => setHoveredNode(node.id)}
              onMouseLeave={() => setHoveredNode(null)}
              onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
            >
              <div className="absolute inset-0 rounded-[32px]" style={highlightStyles} />
              <span className="text-white/90 font-medium text-sm z-10 relative">{node.label}</span>
            </div>
          )

        default: // service
          return (
            <div
              className={`absolute inline-flex items-center justify-center rounded-[16px] transition-all duration-300
                ${isHovered ? "scale-105" : ""}`}
              style={{
                width: `${node.width}px`,
                height: `${node.height}px`,
                ...getPositionStyle(),
                ...glassStyles,
              }}
              onMouseEnter={() => setHoveredNode(node.id)}
              onMouseLeave={() => setHoveredNode(null)}
              onMouseDown={(e) => handleNodeMouseDown(e, node.id)}
            >
              <div className="absolute inset-0 rounded-[16px]" style={highlightStyles} />
              <span className="text-white/90 font-medium text-sm z-10 relative">{node.label}</span>
            </div>
          )
      }
    }

    return getNodeShape()
  }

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
      }}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
    >
      {/* Zoom container - apply zoom transformation to this wrapper */}
      <div
        className="absolute inset-0 origin-center"
        style={{
          transform: `scale(${zoomLevel})`,
          width: `${100 / zoomLevel}%`,
          height: `${100 / zoomLevel}%`,
          left: `${50 - 50 / zoomLevel}%`,
          top: `${50 - 50 / zoomLevel}%`,
        }}
      >
        {/* Connection lines - rendered as SVG */}
        <svg className="absolute inset-0 w-full h-full pointer-events-none">
          {connections.map((connection, index) => {
            const fromNode = nodes.find((n) => n.id === connection.from)
            const toNode = nodes.find((n) => n.id === connection.to)

            if (!fromNode || !toNode || !containerRef.current) return null

            const isHighlighted = hoveredNode === fromNode.id || hoveredNode === toNode.id

            // Calculate intersection points
            const containerWidth = containerRef.current.clientWidth / zoomLevel
            const containerHeight = containerRef.current.clientHeight / zoomLevel
            const { fromX, fromY, toX, toY } = calculateIntersection(fromNode, toNode, containerWidth, containerHeight)

            return (
              <line
                key={index}
                x1={`calc(${fromX}% + ${graphOffset.x}px)`}
                y1={`calc(${fromY}% + ${graphOffset.y}px)`}
                x2={`calc(${toX}% + ${graphOffset.x}px)`}
                y2={`calc(${toY}% + ${graphOffset.y}px)`}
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

      {/* Legend - outside zoom container to stay fixed */}
      <div
        className="absolute bottom-6 right-6 flex flex-col gap-2 backdrop-blur-[5px] p-3 rounded-lg border border-white/10"
        style={{
          backgroundColor: "rgba(255, 255, 255, 0.03)",
          boxShadow: `
            inset 0 0.5px 0.5px 0 rgba(255, 255, 255, 0.1),
            inset 0 -0.5px 0.5px 0 rgba(0, 0, 0, 0.1),
            0 0 30px 0 rgba(255, 255, 255, 0.02)
          `,
        }}
      >
        <div className="text-white/80 text-xs font-medium mb-1">Node Types</div>
        <div className="inline-flex items-center gap-2">
          <div className="w-5 h-5 rounded-full bg-white/[0.04] border border-white/[0.06] flex items-center justify-center">
            <div className="w-3 h-3 rounded-full bg-white/[0.15]"></div>
          </div>
          <span className="text-white/70 text-xs">Core System</span>
        </div>
        <div className="inline-flex items-center gap-2">
          <div className="w-5 h-5 flex items-center justify-center">
            <div className="w-4 h-3 rounded-[4px] bg-white/[0.04] border border-white/[0.06]"></div>
          </div>
          <span className="text-white/70 text-xs">Service</span>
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
          <span className="text-white/70 text-xs">Database</span>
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
          <span className="text-white/70 text-xs">External System</span>
        </div>
        <div className="inline-flex items-center gap-2">
          <div className="w-5 h-5 flex items-center justify-center">
            <div className="w-4 h-2.5 rounded-full bg-white/[0.04] border border-white/[0.06]"></div>
          </div>
          <span className="text-white/70 text-xs">Client Application</span>
        </div>
        <div className="inline-flex items-center gap-2 mt-1">
          <div className="w-3 h-0.5 bg-white/20"></div>
          <span className="text-white/70 text-xs">Connection</span>
        </div>
      </div>

      {/* Drag instruction - outside zoom container to stay fixed */}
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
        Click and drag to move the graph
      </div>

      {/* Zoom Controls - outside zoom container to stay fixed */}
      <div
        className="absolute top-6 right-6 flex items-center gap-2 backdrop-blur-[5px] p-2 rounded-lg border border-white/10"
        style={{
          backgroundColor: "rgba(255, 255, 255, 0.03)",
          boxShadow: `
            inset 0 0.5px 0.5px 0 rgba(255, 255, 255, 0.1),
            inset 0 -0.5px 0.5px 0 rgba(0, 0, 0, 0.1),
            0 0 30px 0 rgba(255, 255, 255, 0.02)
          `,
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
    </div>
  )
}

