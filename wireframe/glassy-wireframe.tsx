"use client"

import type React from "react"

import { useState, useEffect, useRef } from "react"

export default function GlassyWireframe() {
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

  // Node data with positions and labels
  const nodes = [
    { id: 1, x: 50, y: 30, label: "Dashboard", width: 120, height: 60 },
    { id: 2, x: 25, y: 60, label: "Accounts", width: 120, height: 60 },
    { id: 3, x: 75, y: 60, label: "Transactions", width: 120, height: 60 },
    { id: 4, x: 15, y: 85, label: "Stocks", width: 120, height: 60 },
    { id: 5, x: 35, y: 85, label: "Crypto", width: 120, height: 60 },
    { id: 6, x: 65, y: 85, label: "Forex", width: 120, height: 60 },
    { id: 7, x: 85, y: 85, label: "Commodities", width: 120, height: 60 },
  ]

  // Connection data - defines which nodes are connected
  const connections = [
    { from: 1, to: 2 },
    { from: 1, to: 3 },
    { from: 2, to: 4 },
    { from: 2, to: 5 },
    { from: 3, to: 6 },
    { from: 3, to: 7 },
  ]

  // Calculate intersection point of line with rectangle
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

    // Half dimensions of the nodes
    const fromWidth = fromNode.width / 2
    const fromHeight = fromNode.height / 2
    const toWidth = toNode.width / 2
    const toHeight = toNode.height / 2

    // Direction vector
    const dx = toX - fromX
    const dy = toY - fromY

    // Normalize direction vector
    const length = Math.sqrt(dx * dx + dy * dy)
    const ndx = dx / length
    const ndy = dy / length

    // Calculate from node intersection
    let fromIntersectX, fromIntersectY

    // Determine which edge to intersect based on angle
    const angle = Math.atan2(dy, dx)

    // Right edge
    if (angle > -Math.PI / 4 && angle < Math.PI / 4) {
      fromIntersectX = fromX + fromWidth
      fromIntersectY = fromY + fromHeight * Math.tan(angle)
    }
    // Bottom edge
    else if (angle >= Math.PI / 4 && angle < (3 * Math.PI) / 4) {
      fromIntersectY = fromY + fromHeight
      fromIntersectX = fromX + fromWidth / Math.tan(angle)
    }
    // Left edge
    else if (angle >= (3 * Math.PI) / 4 || angle < (-3 * Math.PI) / 4) {
      fromIntersectX = fromX - fromWidth
      fromIntersectY = fromY - fromHeight * Math.tan(angle)
    }
    // Top edge
    else {
      fromIntersectY = fromY - fromHeight
      fromIntersectX = fromX - fromWidth / Math.tan(angle)
    }

    // Calculate to node intersection (reverse direction)
    let toIntersectX, toIntersectY

    // Determine which edge to intersect based on angle (opposite direction)
    const reverseAngle = Math.atan2(-dy, -dx)

    // Right edge
    if (reverseAngle > -Math.PI / 4 && reverseAngle < Math.PI / 4) {
      toIntersectX = toX + toWidth
      toIntersectY = toY + toHeight * Math.tan(reverseAngle)
    }
    // Bottom edge
    else if (reverseAngle >= Math.PI / 4 && reverseAngle < (3 * Math.PI) / 4) {
      toIntersectY = toY + toHeight
      toIntersectX = toX + toWidth / Math.tan(reverseAngle)
    }
    // Left edge
    else if (reverseAngle >= (3 * Math.PI) / 4 || reverseAngle < (-3 * Math.PI) / 4) {
      toIntersectX = toX - toWidth
      toIntersectY = toY - toHeight * Math.tan(reverseAngle)
    }
    // Top edge
    else {
      toIntersectY = toY - toHeight
      toIntersectX = toX - toWidth / Math.tan(reverseAngle)
    }

    // Convert back to percentage
    return {
      fromX: (fromIntersectX / containerWidth) * 100,
      fromY: (fromIntersectY / containerHeight) * 100,
      toX: (toIntersectX / containerWidth) * 100,
      toY: (toIntersectY / containerHeight) * 100,
    }
  }

  // Function to create the glassy node component
  const GlassyNode = ({ node, isHovered }: { node: (typeof nodes)[0]; isHovered: boolean }) => {
    return (
      <div
        className={`absolute inline-flex items-center justify-center rounded-[16px] border border-transparent bg-black/[0.08] backdrop-blur-[8px] transition-all duration-300 cursor-pointer
          ${isHovered ? "bg-white/[0.12] scale-105" : "hover:bg-white/[0.04]"}`}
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

  return (
    <div
      className="relative flex justify-center items-center w-full min-h-screen overflow-hidden"
      style={{
        background: `
          radial-gradient(circle at ${50 + gradientPosition.x / 3}% ${50 + gradientPosition.y / 3}%, 
            rgba(79, 70, 229, 0.4) 0%, 
            rgba(0, 0, 0, 0) 50%),
          radial-gradient(circle at ${50 - gradientPosition.y / 2}% ${50 - gradientPosition.x / 2}%, 
            rgba(236, 72, 153, 0.4) 0%, 
            rgba(0, 0, 0, 0) 40%),
          radial-gradient(circle at ${50 + gradientPosition.y / 4}% ${50 - gradientPosition.x / 4}%, 
            rgba(16, 185, 129, 0.4) 0%, 
            rgba(0, 0, 0, 0) 45%),
          radial-gradient(circle at ${50 - gradientPosition.x / 5}% ${50 + gradientPosition.y / 5}%, 
            rgba(245, 158, 11, 0.4) 0%, 
            rgba(0, 0, 0, 0) 35%),
          #0f172a
        `,
        transition: "background 0.5s ease",
      }}
    >
      {/* Wireframe Container */}
      <div
        ref={containerRef}
        className="relative w-full max-w-4xl h-[600px] rounded-[24px] border border-white/10 bg-black/20 backdrop-blur-md p-6 cursor-move"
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

        {/* Title */}
        <div className="absolute top-6 left-6 text-white text-xl font-semibold">Broker Integration Map</div>

        {/* Legend */}
        <div className="absolute bottom-6 right-6 flex items-center gap-4">
          <div className="inline-flex items-center gap-2">
            <div className="w-3 h-3 rounded-full bg-white/30"></div>
            <span className="text-white/70 text-xs">Primary Node</span>
          </div>
          <div className="inline-flex items-center gap-2">
            <div className="w-3 h-0.5 bg-white/30"></div>
            <span className="text-white/70 text-xs">Connection</span>
          </div>
        </div>

        {/* Drag instruction */}
        <div className="absolute bottom-6 left-6 text-white/50 text-xs flex items-center gap-2">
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
    </div>
  )
}

