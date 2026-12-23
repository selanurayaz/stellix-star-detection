import { useInView, useReducedMotion } from 'motion/react'
import { useEffect, useRef, useState } from 'react'

interface Props {
  value: number
  decimals?: number
  suffix?: string
  duration?: number
}

const formatter = (decimals: number) =>
  new Intl.NumberFormat('tr-TR', { minimumFractionDigits: decimals, maximumFractionDigits: decimals })

const easeOutExpo = (p: number) => (p >= 1 ? 1 : 1 - Math.pow(2, -10 * p))

/** Number that counts up once when it scrolls into view (instant with reduced motion). */
export function CountUp({ value, decimals = 0, suffix = '', duration = 1.8 }: Props) {
  const ref = useRef<HTMLSpanElement>(null)
  const inView = useInView(ref, { once: true, margin: '-40px' })
  const reduce = useReducedMotion()
  // The real value is shown from the start; the count-up only decorates it once visible.
  const [progress, setProgress] = useState(1)

  useEffect(() => {
    if (!inView || reduce) return
    let raf = 0
    const start = performance.now()
    const tick = () => {
      const p = Math.min((performance.now() - start) / (duration * 1000), 1)
      setProgress(easeOutExpo(p))
      if (p < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    // If frames are throttled the final value is still guaranteed.
    const done = window.setTimeout(() => setProgress(1), duration * 1000 + 250)
    return () => {
      cancelAnimationFrame(raf)
      clearTimeout(done)
      setProgress(1)
    }
  }, [inView, reduce, duration])

  return (
    <span ref={ref} className="tabular-nums" aria-label={formatter(decimals).format(value) + suffix}>
      {formatter(decimals).format(value * progress)}
      {suffix}
    </span>
  )
}
