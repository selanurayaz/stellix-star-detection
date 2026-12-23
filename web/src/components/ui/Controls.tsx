import { motion, useReducedMotion } from 'motion/react'
import { AlertTriangle, Inbox, Loader2, RefreshCw } from 'lucide-react'
import { useId } from 'react'
import type { LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'

/** Segmented tabs with a gliding highlight. */
export function Segmented<T extends string>({
  options,
  value,
  onChange,
  name,
  ariaLabel,
}: {
  options: { value: T; label: string; icon?: LucideIcon; color?: string }[]
  value: T
  onChange: (v: T) => void
  name: string
  ariaLabel: string
}) {
  const reduce = useReducedMotion()
  return (
    <div role="tablist" aria-label={ariaLabel} className="inline-flex flex-wrap gap-1 rounded-xl border border-white/10 bg-space/60 p-1">
      {options.map((o) => {
        const active = o.value === value
        const Icon = o.icon
        return (
          <button
            key={o.value}
            type="button"
            role="tab"
            aria-selected={active}
            onClick={() => onChange(o.value)}
            className={`relative flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm transition-colors ${active ? 'text-white' : 'text-mist hover:text-ink'}`}
          >
            {active && (
              <motion.span
                layoutId={`seg-${name}`}
                className="absolute inset-0 rounded-lg border border-aqua/40 bg-aqua/15"
                transition={reduce ? { duration: 0 } : { type: 'spring', stiffness: 420, damping: 34 }}
              />
            )}
            {Icon && <Icon size={14} className="relative" />}
            <span className="relative">{o.label}</span>
          </button>
        )
      })}
    </div>
  )
}

/** Hover/focus tooltip bubble. */
export function Tip({ text, children }: { text: string; children: ReactNode }) {
  return (
    <span className="group/tip relative inline-flex">
      {children}
      <span
        role="tooltip"
        className="pointer-events-none absolute bottom-full left-1/2 z-30 mb-2 w-max max-w-64 -translate-x-1/2 rounded-lg border border-white/10 bg-night/95 px-3 py-2 text-xs leading-snug text-ink opacity-0 shadow-xl backdrop-blur transition-opacity duration-200 group-focus-within/tip:opacity-100 group-hover/tip:opacity-100"
      >
        {text}
      </span>
    </span>
  )
}

export function Slider({
  label,
  value,
  min,
  max,
  step,
  onChange,
  format = (v) => String(v),
  hint,
}: {
  label: string
  value: number
  min: number
  max: number
  step: number
  onChange: (v: number) => void
  format?: (v: number) => string
  hint?: string
}) {
  const id = useId()
  const pct = ((value - min) / (max - min)) * 100
  return (
    <div>
      <div className="mb-1.5 flex items-baseline justify-between gap-2">
        <label htmlFor={id} className="text-sm text-ink">
          {hint ? <Tip text={hint}><span className="cursor-help border-b border-dotted border-mist/60">{label}</span></Tip> : label}
        </label>
        <span className="font-mono text-sm text-aqua tabular-nums">{format(value)}</span>
      </div>
      <input
        id={id}
        type="range"
        className="range"
        min={min}
        max={max}
        step={step}
        value={value}
        style={{ ['--pct' as string]: `${pct}%` }}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </div>
  )
}

export function Select<T extends string | number>({
  label,
  value,
  options,
  onChange,
}: {
  label: string
  value: T
  options: { value: T; label: string }[]
  onChange: (v: T) => void
}) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm text-ink">
        {label}
      </label>
      <select
        id={id}
        className="field w-full"
        value={String(value)}
        onChange={(e) => {
          const picked = options.find((o) => String(o.value) === e.target.value)
          if (picked) onChange(picked.value)
        }}
      >
        {options.map((o) => (
          <option key={String(o.value)} value={String(o.value)}>
            {o.label}
          </option>
        ))}
      </select>
    </div>
  )
}

export function NumberField({
  label,
  value,
  min,
  max,
  step = 1,
  onChange,
}: {
  label: string
  value: number
  min: number
  max: number
  step?: number
  onChange: (v: number) => void
}) {
  const id = useId()
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm text-ink">
        {label}
      </label>
      <input
        id={id}
        type="number"
        className="field w-full tabular-nums"
        value={value}
        min={min}
        max={max}
        step={step}
        onChange={(e) => {
          const v = Number(e.target.value)
          if (Number.isFinite(v)) onChange(Math.min(max, Math.max(min, v)))
        }}
      />
    </div>
  )
}

export function Switch({ label, checked, onChange }: { label: string; checked: boolean; onChange: (v: boolean) => void }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      onClick={() => onChange(!checked)}
      className="flex items-center gap-2.5 text-sm text-ink"
    >
      <span className={`relative h-5 w-9 rounded-full border transition-colors ${checked ? 'border-aqua/60 bg-aqua/30' : 'border-white/15 bg-white/5'}`}>
        <span className={`absolute top-0.5 size-3.5 rounded-full transition-all ${checked ? 'left-[1.1rem] bg-aqua shadow-[0_0_8px_#2dd4bf]' : 'left-0.5 bg-mist'}`} />
      </span>
      {label}
    </button>
  )
}

/** Toggle chip for choosing algorithms; the marker symbol is shown next to the name. */
export function Chip({ active, onClick, color, children }: { active: boolean; onClick: () => void; color: string; children: ReactNode }) {
  return (
    <button
      type="button"
      aria-pressed={active}
      onClick={onClick}
      className={`flex items-center gap-2 rounded-full border px-3.5 py-1.5 text-sm transition ${active ? 'text-white' : 'text-mist hover:text-ink'}`}
      style={{ borderColor: active ? color : 'rgba(255,255,255,.14)', background: active ? `${color}22` : 'transparent', boxShadow: active ? `0 0 16px -4px ${color}` : 'none' }}
    >
      {children}
    </button>
  )
}

export function ActionButton({
  children,
  onClick,
  busy = false,
  disabled = false,
  variant = 'primary',
  icon: Icon,
}: {
  children: ReactNode
  onClick: () => void
  busy?: boolean
  disabled?: boolean
  variant?: 'primary' | 'ghost'
  icon?: LucideIcon
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={busy || disabled}
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-5 py-2.5 text-sm tracking-wide disabled:cursor-not-allowed disabled:opacity-50 ${variant === 'primary' ? 'btn-gradient' : 'glass glass-hover text-ink font-medium'}`}
    >
      {busy ? <Loader2 size={16} className="animate-spin" /> : Icon && <Icon size={16} />}
      {children}
    </button>
  )
}

export function LoadingState({ text = 'Yükleniyor…' }: { text?: string }) {
  return (
    <div role="status" className="flex items-center justify-center gap-3 p-10 text-mist">
      <Loader2 className="animate-spin text-aqua" size={20} />
      {text}
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="flex flex-col items-center gap-3 p-8 text-center">
      <AlertTriangle className="text-gold" size={26} />
      <p className="max-w-md text-ink">{message}</p>
      {onRetry && (
        <ActionButton variant="ghost" icon={RefreshCw} onClick={onRetry}>
          Yeniden dene
        </ActionButton>
      )}
    </div>
  )
}

export function EmptyState({ icon: Icon = Inbox, title, text, children }: { icon?: LucideIcon; title: string; text?: string; children?: ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-2 p-10 text-center">
      <Icon className="text-aqua" size={30} />
      <h3 className="font-display text-lg font-semibold text-white">{title}</h3>
      {text && <p className="max-w-md text-mist">{text}</p>}
      {children && <div className="mt-3">{children}</div>}
    </div>
  )
}

export function PageHeader({ title, text, tag }: { title: string; text: string; tag?: ReactNode }) {
  return (
    <header className="mb-6">
      <h1 className="font-display text-3xl font-semibold tracking-tight text-white md:text-4xl">{title}</h1>
      <p className="mt-2 max-w-3xl text-mist">{text}</p>
      {tag && <div className="mt-3">{tag}</div>}
    </header>
  )
}
