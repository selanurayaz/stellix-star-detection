import { useId } from 'react'

/** "Star Focus" mark: golden star, teal targeting corners, purple-to-teal orbits. */
export function LogoMark({ size = 40, className }: { size?: number; className?: string }) {
  const uid = useId().replace(/:/g, '')
  const a = `orbA${uid}`
  const b = `orbB${uid}`
  const g = `glow${uid}`
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" fill="none" className={className} aria-hidden="true">
      <defs>
        <linearGradient id={a} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#A78BFA" />
          <stop offset="1" stopColor="#2DD4BF" />
        </linearGradient>
        <linearGradient id={b} x1="1" y1="0" x2="0" y2="0">
          <stop offset="0" stopColor="#A78BFA" />
          <stop offset="1" stopColor="#2DD4BF" />
        </linearGradient>
        <radialGradient id={g} cx="50%" cy="50%" r="50%">
          <stop offset="0" stopColor="#FFF1C2" stopOpacity=".9" />
          <stop offset=".4" stopColor="#FFB547" stopOpacity=".5" />
          <stop offset="1" stopColor="#FFB547" stopOpacity="0" />
        </radialGradient>
      </defs>
      <ellipse cx="32" cy="32" rx="28" ry="9.5" transform="rotate(-28 32 32)" stroke={`url(#${a})`} strokeWidth="1.6" opacity=".9" />
      <ellipse cx="32" cy="32" rx="28" ry="9.5" transform="rotate(28 32 32)" stroke={`url(#${b})`} strokeWidth="1.6" opacity=".75" />
      <path
        d="M6 20V8a2 2 0 0 1 2-2h12M44 6h12a2 2 0 0 1 2 2v12M58 44v12a2 2 0 0 1-2 2H44M20 58H8a2 2 0 0 1-2-2V44"
        stroke="#2DD4BF"
        strokeWidth="3.2"
        strokeLinecap="round"
      />
      <circle cx="32" cy="32" r="17" fill={`url(#${g})`} />
      <path d="M32 13 34.6 29.4 51 32 34.6 34.6 32 51 29.4 34.6 13 32 29.4 29.4Z" fill="#FFB547" />
      <path d="M32 21.5 33.3 30.7 42.5 32 33.3 33.3 32 42.5 30.7 33.3 21.5 32 30.7 30.7Z" fill="#FFF1C2" />
      <circle cx="32" cy="32" r="2.6" fill="#fff" />
    </svg>
  )
}

const LETTERS: { d: string; x: number }[] = [
  { d: 'M19 5Q19 1 11 1Q3 1 3 7Q3 13 11 14Q19 15 19 21Q19 27 11 27Q3 27 3 23', x: 0 },
  { d: 'M1 2H21M11 2V27', x: 34 },
  { d: 'M19 2H4V27H19M4 14.5H16', x: 68 },
  { d: 'M4 2V27H19', x: 102 },
  { d: 'M4 2V27H19', x: 136 },
  { d: 'M11 2V27', x: 170 },
  { d: 'M3 2 19 27M19 2 3 27', x: 204 },
]

/** Geometric STELLIX wordmark drawn from strokes (independent of installed fonts). */
export function Wordmark({ height = 24, className }: { height?: number; className?: string }) {
  const uid = useId().replace(/:/g, '')
  return (
    <svg height={height} viewBox="0 0 228 30" fill="none" className={className} role="img" aria-label="STELLIX">
      <defs>
        <linearGradient id={`w${uid}`} gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="228" y2="0">
          <stop offset="0" stopColor="#FFF1C2" />
          <stop offset=".55" stopColor="#E9E2FF" />
          <stop offset="1" stopColor="#A78BFA" />
        </linearGradient>
      </defs>
      <g stroke={`url(#w${uid})`} strokeWidth="4" strokeLinecap="round" strokeLinejoin="round">
        {LETTERS.map((l) => (
          <path key={l.x} d={l.d} transform={`translate(${l.x} 1)`} />
        ))}
      </g>
    </svg>
  )
}

export function Logo({ markSize = 40, className }: { markSize?: number; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-3 ${className ?? ''}`}>
      <LogoMark size={markSize} />
      <Wordmark height={markSize * 0.5} />
    </span>
  )
}
