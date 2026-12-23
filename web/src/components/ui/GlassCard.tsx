import type { HTMLAttributes, MouseEvent, ReactNode } from 'react'

interface Props extends HTMLAttributes<HTMLDivElement> {
  children: ReactNode
  interactive?: boolean
}

/** Glass panel with a lit border; interactive cards also get a pointer-following spotlight. */
export function GlassCard({ children, interactive = false, className = '', onMouseMove, ...rest }: Props) {
  const handleMove = (e: MouseEvent<HTMLDivElement>) => {
    if (interactive) {
      const rect = e.currentTarget.getBoundingClientRect()
      e.currentTarget.style.setProperty('--mx', `${e.clientX - rect.left}px`)
      e.currentTarget.style.setProperty('--my', `${e.clientY - rect.top}px`)
    }
    onMouseMove?.(e)
  }
  return (
    <div
      {...rest}
      onMouseMove={handleMove}
      className={`relative glass ${interactive ? 'glass-hover spotlight' : ''} ${className}`}
    >
      {children}
    </div>
  )
}
