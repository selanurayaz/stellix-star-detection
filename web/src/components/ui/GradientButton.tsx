import { ArrowRight } from 'lucide-react'
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'

interface Props {
  to: string
  children: ReactNode
  variant?: 'primary' | 'ghost'
}

/** Navigation button: animated gradient (primary) or glass outline (ghost). */
export function GradientButton({ to, children, variant = 'primary' }: Props) {
  const base =
    'group inline-flex items-center gap-2 rounded-xl px-5 py-3 text-sm tracking-wide no-underline'
  const style =
    variant === 'primary'
      ? 'btn-gradient'
      : 'glass glass-hover text-ink font-medium hover:-translate-y-0.5'
  return (
    <Link to={to} className={`${base} ${style}`}>
      {children}
      <ArrowRight size={16} className="transition-transform duration-300 group-hover:translate-x-1" />
    </Link>
  )
}
