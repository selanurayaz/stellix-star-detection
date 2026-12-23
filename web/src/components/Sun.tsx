import { useEffect, useRef } from 'react'

interface Flare {
  angle: number
  span: number
  start: number
  life: number
  height: number
}

interface Ember {
  angle: number
  r: number
  speed: number
  size: number
  phase: number
}

const TAU = Math.PI * 2
const clamp = (v: number, a = 0, b = 1) => Math.min(b, Math.max(a, v))
const smooth = (a: number, b: number, v: number) => {
  const t = clamp((v - a) / (b - a))
  return t * t * (3 - 2 * t)
}

function mulberry32(seed: number) {
  return () => {
    seed |= 0
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

/**
 * Tileable convection-cell texture (Voronoi cells): bright granule centres separated by dark
 * intergranular lanes, like the photosphere's granulation.
 */
function granulation(size: number, cells: number, seed: number, lane: [number, number, number], bright: [number, number, number]) {
  const rand = mulberry32(seed)
  const jx = new Float32Array(cells * cells)
  const jy = new Float32Array(cells * cells)
  const tone = new Float32Array(cells * cells)
  for (let i = 0; i < cells * cells; i++) {
    jx[i] = rand()
    jy[i] = rand()
    tone[i] = 0.78 + 0.22 * rand()
  }
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = size
  const ctx = canvas.getContext('2d')!
  const img = ctx.createImageData(size, size)
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const u = (x / size) * cells
      const v = (y / size) * cells
      const gx = Math.floor(u)
      const gy = Math.floor(v)
      let d1 = 9
      let d2 = 9
      let b = 1
      for (let dy = -1; dy <= 1; dy++) {
        for (let dx = -1; dx <= 1; dx++) {
          const cx = gx + dx
          const cy = gy + dy
          const idx = (((cy % cells) + cells) % cells) * cells + (((cx % cells) + cells) % cells)
          const d = Math.hypot(u - (cx + jx[idx]), v - (cy + jy[idx]))
          if (d < d1) {
            d2 = d1
            d1 = d
            b = tone[idx]
          } else if (d < d2) d2 = d
        }
      }
      const lum = (0.18 + 0.82 * smooth(0, 0.42, d2 - d1)) * b
      const o = (y * size + x) * 4
      img.data[o] = lane[0] + (bright[0] - lane[0]) * lum
      img.data[o + 1] = lane[1] + (bright[1] - lane[1]) * lum
      img.data[o + 2] = lane[2] + (bright[2] - lane[2]) * lum
      img.data[o + 3] = 255
    }
  }
  ctx.putImageData(img, 0, 0)
  return canvas
}

/**
 * Decorative, cinematic golden sun: granulated photosphere with moving plasma, limb darkening, a soft
 * corona (no rays or rings), small eruptions and drifting embers. It is an illustration, not data.
 */
export function Sun({ className = '' }: { className?: string }) {
  const wrapRef = useRef<HTMLDivElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const wrap = wrapRef.current
    const canvas = canvasRef.current
    const ctx = canvas?.getContext('2d')
    if (!wrap || !canvas || !ctx) return
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches

    const texA = granulation(320, 20, 11, [196, 92, 14], [255, 226, 140])
    const texB = granulation(320, 20, 29, [200, 96, 16], [255, 230, 150])
    const texC = granulation(256, 6, 53, [170, 70, 10], [255, 214, 120])
    const rand = mulberry32(7)
    const embers: Ember[] = Array.from({ length: 46 }, () => ({
      angle: rand() * TAU,
      r: 1.15 + rand() * 1.4,
      speed: 0.012 + rand() * 0.03,
      size: 0.6 + rand() * 1.5,
      phase: rand() * TAU,
    }))
    const flares: Flare[] = []
    let nextFlare = 1.2
    let cssSize = 0
    let dpr = 1
    let raf = 0
    let visible = true
    const t0 = performance.now()

    const resize = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 2)
      cssSize = wrap.clientWidth
      canvas.width = Math.floor(cssSize * dpr)
      canvas.height = Math.floor(cssSize * dpr)
      canvas.style.width = `${cssSize}px`
      canvas.style.height = `${cssSize}px`
    }

    const pattern = (tex: HTMLCanvasElement, tileCss: number, dx: number, dy: number, angle: number) => {
      const p = ctx.createPattern(tex, 'repeat')!
      const k = (tileCss * dpr) / tex.width
      p.setTransform(new DOMMatrix().translate(dx * dpr, dy * dpr).rotate(angle).scale(k, k))
      return p
    }

    const draw = (t: number) => {
      if (cssSize === 0) return
      const S = canvas.width
      const cx = S / 2
      const R = S * 0.25
      ctx.setTransform(1, 0, 0, 1, 0, 0)
      ctx.globalCompositeOperation = 'source-over'
      ctx.clearRect(0, 0, S, S)

      // --- soft corona: broad additive glows and a few large, blurry, asymmetric streamers ---
      ctx.globalCompositeOperation = 'lighter'
      const pulse = 1 + 0.035 * Math.sin(t * 0.6)
      const glow = (r0: number, r1: number, stops: [number, string][], sx = 1, sy = 1, rot = 0) => {
        ctx.save()
        ctx.translate(cx, cx)
        ctx.rotate(rot)
        ctx.scale(sx, sy)
        const g = ctx.createRadialGradient(0, 0, r0, 0, 0, r1)
        for (const [o, c] of stops) g.addColorStop(o, c)
        ctx.fillStyle = g
        ctx.beginPath()
        ctx.arc(0, 0, r1, 0, TAU)
        ctx.fill()
        ctx.restore()
      }
      glow(R * 0.9, R * 2.0 * pulse, [[0, 'rgba(167,139,250,0.11)'], [0.5, 'rgba(96,165,250,0.05)'], [1, 'rgba(96,165,250,0)']])
      glow(R * 0.95, R * 1.9 * pulse, [[0, 'rgba(255,181,71,0.42)'], [0.25, 'rgba(255,150,50,0.2)'], [0.6, 'rgba(255,110,40,0.06)'], [1, 'rgba(255,110,40,0)']])
      for (let i = 0; i < 5; i++) {
        const a = i * 1.37 + t * (0.02 + i * 0.004)
        const breath = 0.7 + 0.3 * Math.sin(t * 0.35 + i * 2)
        glow(R * 0.6, R * 1.45, [[0, `rgba(255,205,120,${0.2 * breath})`], [0.5, `rgba(255,150,60,${0.07 * breath})`], [1, 'rgba(255,150,60,0)']], 1.0 + 0.4 * (i % 2), 0.45, a)
      }

      // --- photosphere ---
      ctx.globalCompositeOperation = 'source-over'
      ctx.save()
      ctx.shadowColor = 'rgba(255,170,60,0.9)'
      ctx.shadowBlur = R * 0.18
      ctx.fillStyle = '#ffb547'
      ctx.beginPath()
      ctx.arc(cx, cx, R, 0, TAU)
      ctx.fill()
      ctx.restore()

      ctx.save()
      ctx.beginPath()
      ctx.arc(cx, cx, R, 0, TAU)
      ctx.clip()
      const base = ctx.createRadialGradient(cx - R * 0.08, cx - R * 0.08, 0, cx, cx, R)
      base.addColorStop(0, '#fff0b8')
      base.addColorStop(0.55, '#ffc457')
      base.addColorStop(0.9, '#ff9a2e')
      base.addColorStop(1, '#e8651a')
      ctx.fillStyle = base
      ctx.fillRect(0, 0, S, S)

      const tile = (R * 2) / 1.9 / dpr
      const boil = 0.5 + 0.5 * Math.sin(t * 0.55)
      ctx.globalCompositeOperation = 'soft-light'
      ctx.globalAlpha = 0.8
      ctx.fillStyle = pattern(texA, tile, t * 7, t * 1.5, 0)
      ctx.fillRect(0, 0, S, S)
      ctx.globalAlpha = 0.25 + 0.7 * boil // second pattern fades in/out: cells appear to evolve
      ctx.fillStyle = pattern(texB, tile * 1.07, -t * 5 + 40, t * 2 + 13, 7)
      ctx.fillRect(0, 0, S, S)
      ctx.globalAlpha = 0.5
      ctx.globalCompositeOperation = 'overlay'
      ctx.fillStyle = pattern(texC, tile * 4, t * 3, -t * 1.2, -12)
      ctx.fillRect(0, 0, S, S)

      // limb darkening and a warm inner glow
      ctx.globalAlpha = 1
      ctx.globalCompositeOperation = 'multiply'
      const limb = ctx.createRadialGradient(cx, cx, R * 0.35, cx, cx, R)
      limb.addColorStop(0, 'rgba(255,255,255,1)')
      limb.addColorStop(0.7, 'rgba(255,214,150,1)')
      limb.addColorStop(1, 'rgba(190,80,20,1)')
      ctx.fillStyle = limb
      ctx.fillRect(0, 0, S, S)
      ctx.globalCompositeOperation = 'lighter'
      const core = ctx.createRadialGradient(cx, cx, 0, cx, cx, R * 0.75)
      core.addColorStop(0, `rgba(255,240,190,${0.22 + 0.04 * Math.sin(t * 0.9)})`)
      core.addColorStop(1, 'rgba(255,240,190,0)')
      ctx.fillStyle = core
      ctx.fillRect(0, 0, S, S)
      ctx.restore()

      // --- eruptions: small arches of plasma that rise and fade at the limb ---
      if (!reduced && t > nextFlare && flares.length < 3) {
        flares.push({ angle: rand() * TAU, span: 0.07 + rand() * 0.09, start: t, life: 5 + rand() * 4, height: 0.08 + rand() * 0.12 })
        nextFlare = t + 2.5 + rand() * 4
      }
      if (reduced && flares.length === 0) flares.push({ angle: -0.6, span: 0.16, start: t - 2.4, life: 6, height: 0.2 })
      ctx.globalCompositeOperation = 'lighter'
      ctx.lineCap = 'round'
      for (let i = flares.length - 1; i >= 0; i--) {
        const f = flares[i]
        const p = (t - f.start) / f.life
        if (p >= 1) {
          flares.splice(i, 1)
          continue
        }
        const rise = smooth(0, 0.45, p)
        const alpha = Math.sin(Math.PI * clamp(p)) ** 0.8
        const h = R * f.height * rise
        const a0 = f.angle - f.span
        const a1 = f.angle + f.span
        const p0 = [cx + Math.cos(a0) * R * 0.985, cx + Math.sin(a0) * R * 0.985]
        const p1 = [cx + Math.cos(a1) * R * 0.985, cx + Math.sin(a1) * R * 0.985]
        const c = [cx + Math.cos(f.angle) * (R + h * 2), cx + Math.sin(f.angle) * (R + h * 2)]
        for (const [w, col] of [[R * 0.03, `rgba(255,120,40,${0.3 * alpha})`], [R * 0.012, `rgba(255,190,100,${0.5 * alpha})`], [R * 0.004, `rgba(255,240,190,${0.6 * alpha})`]] as [number, string][]) {
          ctx.strokeStyle = col
          ctx.lineWidth = w
          ctx.shadowColor = 'rgba(255,140,50,0.8)'
          ctx.shadowBlur = R * 0.05
          ctx.beginPath()
          ctx.moveTo(p0[0], p0[1])
          ctx.quadraticCurveTo(c[0], c[1], p1[0], p1[1])
          ctx.stroke()
        }
        ctx.shadowBlur = 0
        const bx = cx + Math.cos(f.angle) * R
        const by = cx + Math.sin(f.angle) * R
        const burst = ctx.createRadialGradient(bx, by, 0, bx, by, R * 0.16)
        burst.addColorStop(0, `rgba(255,236,170,${0.4 * alpha})`)
        burst.addColorStop(1, 'rgba(255,170,60,0)')
        ctx.fillStyle = burst
        ctx.beginPath()
        ctx.arc(bx, by, R * 0.16, 0, TAU)
        ctx.fill()
      }

      // --- drifting embers ---
      for (const e of embers) {
        const ang = e.angle + t * e.speed
        const r = R * (e.r + 0.08 * Math.sin(t * 0.4 + e.phase))
        const tw = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(t * 0.9 + e.phase))
        ctx.fillStyle = `rgba(255,226,160,${0.55 * tw})`
        ctx.beginPath()
        ctx.arc(cx + Math.cos(ang) * r, cx + Math.sin(ang) * r, e.size * dpr, 0, TAU)
        ctx.fill()
      }
      ctx.globalCompositeOperation = 'source-over'
    }

    const frame = (now: number) => {
      if (visible) draw((now - t0) / 1000)
      raf = requestAnimationFrame(frame)
    }

    resize()
    const ro = new ResizeObserver(() => {
      resize()
      if (reduced) draw(3)
    })
    ro.observe(wrap)
    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting
    })
    io.observe(wrap)
    if (reduced) draw(3)
    else raf = requestAnimationFrame(frame)
    // First frame even if animation frames are throttled.
    const first = window.setTimeout(() => draw((performance.now() - t0) / 1000), 60)
    return () => {
      cancelAnimationFrame(raf)
      clearTimeout(first)
      ro.disconnect()
      io.disconnect()
    }
  }, [])

  return (
    <div ref={wrapRef} className={`relative aspect-square w-full ${className}`} aria-hidden>
      <canvas ref={canvasRef} className="absolute inset-0" />
    </div>
  )
}
