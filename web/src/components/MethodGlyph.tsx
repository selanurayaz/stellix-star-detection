import type { Method } from '../lib/types'
import { METHOD_COLOR } from '../lib/types'

/** Marker symbol of a method (ring for OpenCV, diamond for DAOStarFinder): colour is never the only cue. */
export function MethodGlyph({ method, size = 14 }: { method: Method; size?: number }) {
  const c = METHOD_COLOR[method]
  return (
    <svg width={size} height={size} viewBox="0 0 14 14" aria-hidden>
      {method === 'opencv' ? (
        <circle cx="7" cy="7" r="5" fill="none" stroke={c} strokeWidth="1.8" />
      ) : (
        <path d="M7 1.2 12.8 7 7 12.8 1.2 7Z" fill="none" stroke={c} strokeWidth="1.8" />
      )}
    </svg>
  )
}
