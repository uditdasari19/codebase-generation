import FileSystemDiagram from "@/components/file-system-diagram"

export const metadata = {
  title: "File System Visualization",
  description: "Interactive file system visualization with glassmorphism effect",
}

export default function FileSystemPage() {
  return (
    <main className="w-full h-screen overflow-hidden bg-black">
      <FileSystemDiagram />
    </main>
  )
}

