"use client"

import type React from "react"

import { useState, useEffect, useRef } from "react"

export default function MonochromeShapeWireframe() {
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

  // Handle graph dragging
  const handleMouseDown = (e: React.MouseEvent) => {
    setIsDragging(true)
    setDragStart({ x: e.clientX, y: e.clientY })
  }

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging) return

    const deltaX = e.clientX - dragStart.x
    const deltaY = e.clientY - dragStart.y

    setGraphOffset((prev) => ({
      x: prev.x + deltaX,
      y: prev.y + deltaY,
    }))

    setDragStart({ x: e.clientX, y: e.clientY })
  }

  const handleMouseUp = () => {
    setIsDragging(false)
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

  // Calculate intersection point of line with shape
  const calculateIntersection = (
    fromNode: (typeof nodes)[0],
    toNode: (typeof nodes)[0],
    containerWidth: number,
    containerHeight: number,
  ) => {
    // Convert percentages to actual pixels based on container size
    const fromX = (fromNode.x / 100) * containerWidth
    const fromY = (fromNode.y / 100) * containerHeight
    const toX = (toNode.x / 100) * containerWidth
    const toY = (toNode.y / 100) * containerHeight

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
      // Hexagon intersection - approximation
      const angle = Math.atan2(dy, dx)
      const hexRadius = fromNode.width / 2
      fromIntersectX = fromX + Math.cos(angle) * hexRadius
      fromIntersectY = fromY + Math.sin(angle) * hexRadius
    } else if (fromNode.type === "external") {
      // Diamond intersection - approximation
      const angle = Math.atan2(dy, dx)
      const diamondRadius = (fromNode.width / 2) * 0.7 // Adjust for diamond shape
      fromIntersectX = fromX + Math.cos(angle) * diamondRadius
      fromIntersectY = fromY + Math.sin(angle) * diamondRadius
    } else {
      // Rectangle or pill intersection
      const halfWidth = fromNode.width / 2
      const halfHeight = fromNode.height / 2

      // Determine which edge to intersect based on angle
      const angle = Math.atan2(dy, dx)

      // Right edge
      if (angle > -Math.PI / 4 && angle < Math.PI / 4) {
        fromIntersectX = fromX + halfWidth
        fromIntersectY = fromY + halfHeight * Math.tan(angle)
      }
      // Bottom edge
      else if (angle >= Math.PI / 4 && angle < (3 * Math.PI) / 4) {
        fromIntersectY = fromY + halfHeight
        fromIntersectX = fromX + halfWidth / Math.tan(angle)
      }
      // Left edge
      else if (angle >= (3 * Math.PI) / 4 || angle < (-3 * Math.PI) / 4) {
        fromIntersectX = fromX - halfWidth
        fromIntersectY = fromY - halfHeight * Math.tan(angle)
      }
      // Top edge
      else {
        fromIntersectY = fromY - halfHeight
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
      // Hexagon intersection - approximation
      const reverseAngle = Math.atan2(-dy, -dx)
      const hexRadius = toNode.width / 2
      toIntersectX = toX + Math.cos(reverseAngle) * hexRadius
      toIntersectY = toY + Math.sin(reverseAngle) * hexRadius
    } else if (toNode.type === "external") {
      // Diamond intersection - approximation
      const reverseAngle = Math.atan2(-dy, -dx)
      const diamondRadius = (toNode.width / 2) * 0.7 // Adjust for diamond shape
      toIntersectX = toX + Math.cos(reverseAngle) * diamondRadius
      toIntersectY = toY + Math.sin(reverseAngle) * diamondRadius
    } else {
      // Rectangle or pill intersection
      const halfWidth = toNode.width / 2
      const halfHeight = toNode.height / 2

      // Determine which edge to intersect based on angle (opposite direction)
      const reverseAngle = Math.atan2(-dy, -dx)

      // Right edge
      if (reverseAngle > -Math.PI / 4 && reverseAngle < Math.PI / 4) {
        toIntersectX = toX + halfWidth
        toIntersectY = toY + halfHeight * Math.tan(reverseAngle)
      }
      // Bottom edge
      else if (reverseAngle >= Math.PI / 4 && reverseAngle < (3 * Math.PI) / 4) {
        toIntersectY = toY + halfHeight
        toIntersectX = toX + halfWidth / Math.tan(reverseAngle)
      }
      // Left edge
      else if (reverseAngle >= (3 * Math.PI) / 4 || reverseAngle < (-3 * Math.PI) / 4) {
        toIntersectX = toX - halfWidth
        toIntersectY = toY - halfHeight * Math.tan(reverseAngle)
      }
      // Top edge
      else {
        toIntersectY = toY - halfHeight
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

  // Function to create the glassy node component with different shapes
  const GlassyNode = ({ node, isHovered }: { node: (typeof nodes)[0]; isHovered: boolean }) => {
    // Different shape based on node type
    const getNodeShape = () => {
      switch (node.type) {
        case "core":
          return (
            <div
              className={`absolute rounded-full inline-flex items-center justify-center backdrop-blur-[8px] transition-all duration-300 cursor-pointer
                bg-white/[0.08] ${isHovered ? "bg-white/[0.12] scale-105 border-white/20" : "hover:bg-white/[0.10]"}`}
              style={{
                width: `${node.width}px`,
                height: `${node.width}px`, // Use width for circle
                left: `calc(${node.x}% + ${graphOffset.x}px)`,
                top: `calc(${node.y}% + ${graphOffset.y}px)`,
                transform: "translate(-50%, -50%)",
              }}
              onMouseEnter={() => setHoveredNode(node.id)}
              onMouseLeave={() => setHoveredNode(null)}
            >
              <div
                className="absolute inset-0 rounded-full"
                style={{
                  background: `linear-gradient(to bottom, 
                    rgba(255,255,255,0.16) 0%, 
                    rgba(255,255,255,0) 35%, 
                    rgba(255,255,255,0) 65%, 
                    rgba(255,255,255,0.16) 100%
                  )`,
                  mask: "linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)",
                  maskComposite: "exclude",
                  WebkitMask: "linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)",
                  WebkitMaskComposite: "xor",
                  padding: "1.2px",
                }}
              />
              <span className="text-white font-medium text-sm">{node.label}</span>
            </div>
          )

        case "database":
          return (
            <div
              className="absolute"
              style={{
                width: `${node.width}px`,
                height: `${node.height}px`,
                left: `calc(${node.x}% + ${graphOffset.x}px)`,
                top: `calc(${node.y}% + ${graphOffset.y}px)`,
                transform: "translate(-50%, -50%)",
              }}
              onMouseEnter={() => setHoveredNode(node.id)}
              onMouseLeave={() => setHoveredNode(null)}
            >
              {/* Hexagon shape using clip-path */}
              <div
                className={`w-full h-full inline-flex items-center justify-center backdrop-blur-[8px] transition-all duration-300 cursor-pointer
                  bg-white/[0.08] ${isHovered ? "bg-white/[0.12] scale-105" : "hover:bg-white/[0.10]"}`}
                style={{
                  clipPath: "polygon(50% 0%, 100% 25%, 100% 75%, 50% 100%, 0% 75%, 0% 25%)",
                }}
              >
                <div
                  className="absolute inset-0"
                  style={{
                    clipPath: "polygon(50% 0%, 100% 25%, 100% 75%, 50% 100%, 0% 75%, 0% 25%)",
                    background: `linear-gradient(to bottom, 
                      rgba(255,255,255,0.16) 0%, 
                      rgba(255,255,255,0) 35%, 
                      rgba(255,255,255,0) 65%, 
                      rgba(255,255,255,0.16) 100%
                    )`,
                  }}
                />
                <span className="text-white font-medium text-sm">{node.label}</span>
              </div>
            </div>
          )

        case "external":
          return (
            <div
              className="absolute"
              style={{
                width: `${node.width}px`,
                height: `${node.height}px`,
                left: `calc(${node.x}% + ${graphOffset.x}px)`,
                top: `calc(${node.y}% + ${graphOffset.y}px)`,
                transform: "translate(-50%, -50%)",
              }}
              onMouseEnter={() => setHoveredNode(node.id)}
              onMouseLeave={() => setHoveredNode(null)}
            >
              {/* Diamond shape using clip-path */}
              <div
                className={`w-full h-full inline-flex items-center justify-center backdrop-blur-[8px] transition-all duration-300 cursor-pointer
                  bg-white/[0.08] ${isHovered ? "bg-white/[0.12] scale-105" : "hover:bg-white/[0.10]"}`}
                style={{
                  clipPath: "polygon(50% 0%, 100% 50%, 50% 100%, 0% 50%)",
                }}
              >
                <div
                  className="absolute inset-0"
                  style={{
                    clipPath: "polygon(50% 0%, 100% 50%, 50% 100%, 0% 50%)",
                    background: `linear-gradient(to bottom, 
                      rgba(255,255,255,0.16) 0%, 
                      rgba(255,255,255,0) 35%, 
                      rgba(255,255,255,0) 65%, 
                      rgba(255,255,255,0.16) 100%
                    )`,
                  }}
                />
                <span className="text-white font-medium text-sm">{node.label}</span>
              </div>
            </div>
          )

        case "client":
          return (
            <div
              className={`absolute inline-flex items-center justify-center rounded-[32px] backdrop-blur-[8px] transition-all duration-300 cursor-pointer
                bg-white/[0.08] ${isHovered ? "bg-white/[0.12] scale-105 border-white/20" : "hover:bg-white/[0.10]"}`}
              style={{
                width: `${node.width}px`,
                height: `${node.height}px`,
                left: `calc(${node.x}% + ${graphOffset.x}px)`,
                top: `calc(${node.y}% + ${graphOffset.y}px)`,
                transform: "translate(-50%, -50%)",
              }}
              onMouseEnter={() => setHoveredNode(node.id)}
              onMouseLeave={() => setHoveredNode(null)}
            >
              <div
                className="absolute inset-0 rounded-[32px]"
                style={{
                  background: `linear-gradient(to bottom, 
                    rgba(255,255,255,0.16) 0%, 
                    rgba(255,255,255,0) 35%, 
                    rgba(255,255,255,0) 65%, 
                    rgba(255,255,255,0.16) 100%
                  )`,
                  mask: "linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)",
                  maskComposite: "exclude",
                  WebkitMask: "linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)",
                  WebkitMaskComposite: "xor",
                  padding: "1.2px",
                }}
              />
              <span className="text-white font-medium text-sm">{node.label}</span>
            </div>
          )

        default: // service
          return (
            <div
              className={`absolute inline-flex items-center justify-center rounded-[16px] backdrop-blur-[8px] transition-all duration-300 cursor-pointer
                bg-white/[0.08] ${isHovered ? "bg-white/[0.12] scale-105 border-white/20" : "hover:bg-white/[0.10]"}`}
              style={{
                width: `${node.width}px`,
                height: `${node.height}px`,
                left: `calc(${node.x}% + ${graphOffset.x}px)`,
                top: `calc(${node.y}% + ${graphOffset.y}px)`,
                transform: "translate(-50%, -50%)",
              }}
              onMouseEnter={() => setHoveredNode(node.id)}
              onMouseLeave={() => setHoveredNode(null)}
            >
              <div
                className="absolute inset-0 rounded-[16px]"
                style={{
                  background: `linear-gradient(to bottom, 
                    rgba(255,255,255,0.16) 0%, 
                    rgba(255,255,255,0) 35%, 
                    rgba(255,255,255,0) 65%, 
                    rgba(255,255,255,0.16) 100%
                  )`,
                  mask: "linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)",
                  maskComposite: "exclude",
                  WebkitMask: "linear-gradient(#fff 0 0) content-box, linear-gradient(#fff 0 0)",
                  WebkitMaskComposite: "xor",
                  padding: "1.2px",
                }}
              />
              <span className="text-white font-medium text-sm">{node.label}</span>
            </div>
          )
      }
    }

    return getNodeShape()
  }

  return (
    <div
      ref={containerRef}
      className="relative w-full h-screen overflow-hidden cursor-move"
      style={{
        background: `
          radial-gradient(circle at ${50 + gradientPosition.x / 3}% ${50 + gradientPosition.y / 3}%, 
            rgba(40, 40, 40, 0.4) 0%, 
            rgba(0, 0, 0, 0) 50%),
          radial-gradient(circle at ${50 - gradientPosition.y / 2}% ${50 - gradientPosition.x / 2}%, 
            rgba(30, 30, 30, 0.3) 0%, 
            rgba(0, 0, 0, 0) 40%),
          radial-gradient(circle at ${50 + gradientPosition.y / 4}% ${50 - gradientPosition.x / 4}%, 
            rgba(35, 35, 35, 0.3) 0%, 
            rgba(0, 0, 0, 0) 45%),
          radial-gradient(circle at ${50 - gradientPosition.x / 5}% ${50 + gradientPosition.y / 5}%, 
            rgba(25, 25, 25, 0.3) 0%, 
            rgba(0, 0, 0, 0) 35%),
          #000000
        `,
        transition: "background 0.5s ease",
      }}
      onMouseDown={handleMouseDown}
      onMouseMove={handleMouseMove}
      onMouseUp={handleMouseUp}
    >
      {/* Connection lines - rendered as SVG */}
      <svg className="absolute inset-0 w-full h-full pointer-events-none">
        {connections.map((connection, index) => {
          const fromNode = nodes.find((n) => n.id === connection.from)
          const toNode = nodes.find((n) => n.id === connection.to)

          if (!fromNode || !toNode || !containerRef.current) return null

          const isHighlighted = hoveredNode === fromNode.id || hoveredNode === toNode.id

          // Calculate intersection points
          const containerWidth = containerRef.current.clientWidth
          const containerHeight = containerRef.current.clientHeight
          const { fromX, fromY, toX, toY } = calculateIntersection(fromNode, toNode, containerWidth, containerHeight)

          return (
            <line
              key={index}
              x1={`calc(${fromX}% + ${graphOffset.x}px)`}
              y1={`calc(${fromY}% + ${graphOffset.y}px)`}
              x2={`calc(${toX}% + ${graphOffset.x}px)`}
              y2={`calc(${toY}% + ${graphOffset.y}px)`}
              stroke={isHighlighted ? "rgba(255, 255, 255, 0.8)" : "rgba(255, 255, 255, 0.3)"}
              strokeWidth={isHighlighted ? 2 : 1}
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

      {/* Legend */}
      <div className="absolute bottom-6 right-6 flex flex-col gap-2 bg-black/50 backdrop-blur-md p-3 rounded-lg border border-white/10">
        <div className="text-white/80 text-xs font-medium mb-1">Node Types</div>
        <div className="inline-flex items-center gap-2">
          <div className="w-5 h-5 rounded-full bg-white/20 flex items-center justify-center">
            <div className="w-3 h-3 rounded-full bg-white/30"></div>
          </div>
          <span className="text-white/70 text-xs">Core System</span>
        </div>
        <div className="inline-flex items-center gap-2">
          <div className="w-5 h-5 flex items-center justify-center">
            <div className="w-4 h-3 rounded-sm bg-white/30"></div>
          </div>
          <span className="text-white/70 text-xs">Service</span>
        </div>
        <div className="inline-flex items-center gap-2">
          <div className="w-5 h-5 flex items-center justify-center">
            <div
              className="w-4 h-4 bg-white/30"
              style={{ clipPath: "polygon(50% 0%, 100% 25%, 100% 75%, 50% 100%, 0% 75%, 0% 25%)" }}
            ></div>
          </div>
          <span className="text-white/70 text-xs">Database</span>
        </div>
        <div className="inline-flex items-center gap-2">
          <div className="w-5 h-5 flex items-center justify-center">
            <div
              className="w-4 h-4 bg-white/30"
              style={{ clipPath: "polygon(50% 0%, 100% 50%, 50% 100%, 0% 50%)" }}
            ></div>
          </div>
          <span className="text-white/70 text-xs">External System</span>
        </div>
        <div className="inline-flex items-center gap-2">
          <div className="w-5 h-5 flex items-center justify-center">
            <div className="w-4 h-2.5 rounded-full bg-white/30"></div>
          </div>
          <span className="text-white/70 text-xs">Client Application</span>
        </div>
        <div className="inline-flex items-center gap-2 mt-1">
          <div className="w-3 h-0.5 bg-white/30"></div>
          <span className="text-white/70 text-xs">Connection</span>
        </div>
      </div>

      {/* Drag instruction */}
      <div className="absolute bottom-6 left-6 text-white/70 text-xs flex items-center gap-2 bg-black/50 backdrop-blur-md p-2 rounded-lg border border-white/10">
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
    </div>
  )
}

