import Image from "next/image"

export default function BrokerSync() {
  const brokerLogos = [
    "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/image-goR5Boruhp0MEck3TA17S7y4iblTPQ.png", // #2 in position 1
    "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/image-1-OTNPfGl1XrD6idIszs7fQ0wHAPjWFC.png", // #6 in position 2
    "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/image-2-eZj05SDd1It1wnv1miflIfDoCnEf8b.png", // #1 in position 3
    "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/image-3-zaHpjmD1Js0WZSqyfjgVSzYzkB9rNt.png", // #5 in position 4
    "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/image-4-sYzGo4OhjNAjG5eVupCQ8Ne1imoFVT.png", // #3 in position 5
    "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/image-5-pNmvQwFYoeLmojTnjs21QtHQMRl6SW.png", // #4 in position 6
    "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/image-wqVjUmMhGLG4pQeXOsF0elCmiqLqEX.png", // New lightning bolt logo in position 7
    "https://hebbkx1anhila5yf.public.blob.vercel-storage.com/image-6-d00GKMHs0pVh9lfgq0lSKdwdpVXs7B.png", // #7 now in position 8
  ]

  const opacities = [0.01, 0.04, 0.08, 0.12, 0.24, 0.32, 0.4, 0.48]
  const shadows = [
    "0px 0px 8px 0px rgba(0,0,0,0.32), 0px 0px 8px 2px rgba(0,0,0,0.16)",
    "0px 0px 8px 0px rgba(0,0,0,0.28), 0px 0px 8px 2px rgba(0,0,0,0.14)",
    "0px 0px 8px 0px rgba(0,0,0,0.24), 0px 0px 8px 2px rgba(0,0,0,0.12)",
    "0px 0px 8px 0px rgba(0,0,0,0.20), 0px 0px 8px 2px rgba(0,0,0,0.10)",
    "0px 0px 8px 0px rgba(0,0,0,0.16), 0px 0px 8px 2px rgba(0,0,0,0.08)",
    "0px 0px 8px 0px rgba(0,0,0,0.12), 0px 0px 8px 2px rgba(0,0,0,0.06)",
    "0px 0px 8px 0px rgba(0,0,0,0.08), 0px 0px 8px 2px rgba(0,0,0,0.04)",
    "0px 0px 8px 0px rgba(0,0,0,0.04), 0px 0px 8px 2px rgba(0,0,0,0.02)",
  ]

  return (
    <div className="relative flex justify-center items-center w-full min-h-screen">
      {/* Background Image */}
      <div className="absolute inset-0 w-full h-full">
        <Image
          src="https://hebbkx1anhila5yf.public.blob.vercel-storage.com/santoshbs_multiple_green_cala_lilly_flower_on_the_same_branch_s_e75ed72b-60b2-4f9b-b0ef-6236e159967d-MCupaNQNKKI5nWzVyzYvig0qvjs0Wl.png"
          alt="Calla Lilies"
          fill
          className="object-cover"
          priority
        />
      </div>

      {/* Main Component */}
      <div className="inline-flex items-center gap-16 pl-4 pr-3 relative w-fit h-[66px] rounded-[128px] border border-transparent bg-black/[0.08] backdrop-blur-[8px] transition-colors hover:bg-white/[0.04] cursor-pointer group">
        <div
          className="absolute inset-0 rounded-[128px]"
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
        <div className="flex items-center -space-x-[12px] [&>*:nth-child(n)]:z-[8] [&>*:nth-child(n+2)]:z-[7] [&>*:nth-child(n+3)]:z-[6] [&>*:nth-child(n+4)]:z-[5] [&>*:nth-child(n+5)]:z-[4] [&>*:nth-child(n+6)]:z-[3] [&>*:nth-child(n+7)]:z-[2] [&>*:nth-child(n+8)]:z-[1]">
          {brokerLogos.map((logo, index) => (
            <div key={index} className="relative w-8 h-8">
              <Image
                src={logo || "/placeholder.svg"}
                alt={`Broker Logo ${index + 1}`}
                fill
                className="rounded-[32px] object-cover"
                style={{ boxShadow: shadows[index] }}
              />
              <div
                className="absolute inset-0 rounded-[34px]"
                style={{
                  backgroundColor: `rgba(0, 0, 0, ${opacities[index]})`,
                }}
              />
            </div>
          ))}
        </div>
        <button
          className="flex w-fit items-center justify-center whitespace-nowrap px-5 h-[42px] rounded-[64px] border border-white/[0.04] bg-[#242424] text-white transition-all group-hover:bg-[#333333] group-hover:border-white/[0.06]"
          style={{
            fontFamily: "Inter",
            fontSize: "16px",
            fontWeight: 400,
            lineHeight: "24px",
            letterSpacing: "-0.48px",
            fontFeatureSettings: "'dlig' on, 'cv01' on, 'cv09' on, 'calt' off",
          }}
        >
          Sync your broker
        </button>
      </div>
    </div>
  )
}

