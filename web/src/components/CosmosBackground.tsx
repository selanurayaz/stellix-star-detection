import { useEffect, useRef } from 'react'

interface Star {
  x: number
  y: number
  r: number
  depth: number // 0.15 (far) .. 1 (near)
  phase: number
  speed: number
  tint: string
}

interface Shooting {
  x: number
  y: number
  vx: number
  vy: number
  life: number
}

const TINTS = ['255,255,255', '255,241,194', '190,215,255', '215,200,255']

/** Living universe: depth-layered drifting stars, twinkling, pointer parallax, shooting stars. */
export function CosmosBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d')
    if (!canvas || !ctx) return
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    let width = 0
    let height = 0
    let stars: Star[] = []
    const shooting: Shooting[] = []
    const pointer = { x: 0, y: 0, sx: 0, sy: 0 }
    let nextShooting = 5000 + Math.random() * 6000
    let raf = 0
    let last = performance.now()
    let elapsed = 0

    const build = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5)
      width = window.innerWidth
      height = window.innerHeight
      canvas.width = Math.floor(width * dpr)
      canvas.height = Math.floor(height * dpr)
      canvas.style.width = `${width}px`
      canvas.style.height = `${height}px`
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      const count = Math.min(Math.round((width * height) / 4200), 520)
      stars = Array.from({ length: count }, () => {
        const depth = 0.15 + Math.pow(Math.random(), 1.8) * 0.85
        return {
          x: Math.random() * width,
          y: Math.random() * height,
          r: 0.3 + depth * 1.25 + (Math.random() < 0.04 ? 0.7 : 0),
          depth,
          phase: Math.random() * Math.PI * 2,
          speed: 0.25 + Math.random() * 0.9,
          tint: TINTS[Math.floor(Math.random() * TINTS.length)],
        }
      })
    }

    const draw = (dt: number) => {
      elapsed += dt
      const t = elapsed / 1000
      pointer.sx += (pointer.x - pointer.sx) * 0.04
      pointer.sy += (pointer.y - pointer.sy) * 0.04
      ctx.clearRect(0, 0, width, height)

      for (const s of stars) {
        if (!reduced) {
          s.y += s.depth * 0.012 * dt // very slow downward drift
          s.x += s.depth * 0.004 * dt
          if (s.y > height + 4) s.y = -4
          if (s.x > width + 4) s.x = -4
        }
        const px = s.x - pointer.sx * 22 * s.depth
        const py = s.y - pointer.sy * 16 * s.depth
        const twinkle = reduced ? 0 : Math.sin(t * s.speed + s.phase)
        const alpha = Math.min(1, 0.35 + s.depth * 0.45 + twinkle * 0.22)
        ctx.fillStyle = `rgba(${s.tint},${alpha.toFixed(3)})`
        ctx.beginPath()
        ctx.arc(px, py, s.r, 0, Math.PI * 2)
        ctx.fill()
        if (s.r > 1.5) {
          ctx.fillStyle = `rgba(${s.tint},${(alpha * 0.12).toFixed(3)})`
          ctx.beginPath()
          ctx.arc(px, py, s.r * 3.2, 0, Math.PI * 2)
          ctx.fill()
        }
      }

      if (!reduced) {
        nextShooting -= dt
        if (nextShooting <= 0 && shooting.length < 2) {
          const fromLeft = Math.random() < 0.5
          shooting.push({
            x: fromLeft ? Math.random() * width * 0.5 : width * (0.5 + Math.random() * 0.5),
            y: Math.random() * height * 0.4,
            vx: (fromLeft ? 1 : -1) * (0.55 + Math.random() * 0.35),
            vy: 0.22 + Math.random() * 0.18,
            life: 1,
          })
          nextShooting = 7000 + Math.random() * 9000 // rare
        }
        for (let i = shooting.length - 1; i >= 0; i--) {
          const m = shooting[i]
          m.x += m.vx * dt
          m.y += m.vy * dt
          m.life -= dt / 1100
          if (m.life <= 0) {
            shooting.splice(i, 1)
            continue
          }
          const tail = 130
          const len = Math.hypot(m.vx, m.vy)
          const g = ctx.createLinearGradient(m.x, m.y, m.x - (m.vx / len) * tail, m.y - (m.vy / len) * tail)
          g.addColorStop(0, `rgba(255,241,194,${(0.9 * m.life).toFixed(3)})`)
          g.addColorStop(1, 'rgba(167,139,250,0)')
          ctx.strokeStyle = g
          ctx.lineWidth = 1.6
          ctx.beginPath()
          ctx.moveTo(m.x, m.y)
          ctx.lineTo(m.x - (m.vx / len) * tail, m.y - (m.vy / len) * tail)
          ctx.stroke()
        }
      }
    }

    const loop = (now: number) => {
      const dt = Math.min(now - last, 60)
      last = now
      draw(dt)
      raf = requestAnimationFrame(loop)
    }

    const onMove = (e: PointerEvent) => {
      pointer.x = e.clientX / width - 0.5
      pointer.y = e.clientY / height - 0.5
    }

    build()
    if (reduced) {
      draw(0)
    } else {
      raf = requestAnimationFrame(loop)
      window.addEventListener('pointermove', onMove, { passive: true })
    }
    const onResize = () => {
      build()
      if (reduced) draw(0)
    }
    window.addEventListener('resize', onResize)
    return () => {
      cancelAnimationFrame(raf)
      window.removeEventListener('resize', onResize)
      window.removeEventListener('pointermove', onMove)
    }
  }, [])

  return (
    <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_50%_-10%,#101b35_0%,#070c20_45%,#050816_100%)]" />
      <div
        className="nebula"
        style={{
          width: '55vw', height: '55vw', left: '-12vw', top: '-18vw',
          background: 'radial-gradient(circle, rgba(167,139,250,.55), transparent 65%)',
          animation: 'drift-a 38s ease-in-out infinite',
        }}
      />
      <div
        className="nebula"
        style={{
          width: '50vw', height: '50vw', right: '-14vw', top: '12vh',
          background: 'radial-gradient(circle, rgba(96,165,250,.45), transparent 65%)',
          animation: 'drift-b 46s ease-in-out infinite',
        }}
      />
      <div
        className="nebula"
        style={{
          width: '48vw', height: '40vw', left: '22vw', bottom: '-20vw',
          background: 'radial-gradient(circle, rgba(45,212,191,.35), transparent 65%)',
          animation: 'drift-a 52s ease-in-out infinite reverse',
        }}
      />
      <canvas ref={canvasRef} className="absolute inset-0" />
      {/* Keeps the area behind scientific content calm and readable. */}
      <div className="absolute inset-0 bg-[radial-gradient(ellipse_at_center,transparent_30%,rgba(5,8,22,.55)_100%)]" />
    </div>
  )
}
