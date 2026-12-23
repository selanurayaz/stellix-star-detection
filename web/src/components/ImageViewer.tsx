import { useReducedMotion } from 'motion/react'
import { Home, Minus, Plus } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { dataToPng, pngToData } from '../lib/coords'
import type { Frame } from '../lib/coords'
import { INITIAL_VIEW } from '../lib/view'
import type { Marker, MarkerShape, ViewState } from '../lib/view'

export interface Roi {
  x0: number
  y0: number
  size: number
  /** Full-image extent so the region cannot leave the image. */
  width: number
  height: number
  onChange: (x0: number, y0: number) => void
}

interface Props {
  layers: { key: string; url: string }[]
  activeKey: string
  frame: Frame
  markers?: Marker[]
  /** Changing this value replays the staggered marker reveal. */
  revealToken?: string | number
  roi?: Roi
  scanning?: boolean
  view: ViewState
  onViewChange: (v: ViewState) => void
  selectedKey?: string | null
  onSelect?: (key: string | null) => void
  label?: string
  className?: string
}

const MAX_ZOOM = 48
const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v))
const easeOutBack = (t: number) => 1 + 2.2 * Math.pow(t - 1, 3) + 1.2 * Math.pow(t - 1, 2)

function drawShape(ctx: CanvasRenderingContext2D, shape: MarkerShape, x: number, y: number, r: number) {
  ctx.beginPath()
  switch (shape) {
    case 'circle':
      ctx.arc(x, y, r, 0, Math.PI * 2)
      break
    case 'diamond':
      ctx.moveTo(x, y - r * 1.2)
      ctx.lineTo(x + r * 1.2, y)
      ctx.lineTo(x, y + r * 1.2)
      ctx.lineTo(x - r * 1.2, y)
      ctx.closePath()
      break
    case 'square':
      ctx.rect(x - r, y - r, 2 * r, 2 * r)
      break
    case 'cross':
      ctx.moveTo(x - r, y - r)
      ctx.lineTo(x + r, y + r)
      ctx.moveTo(x + r, y - r)
      ctx.lineTo(x - r, y + r)
      break
    case 'plus':
      ctx.moveTo(x - r, y)
      ctx.lineTo(x + r, y)
      ctx.moveTo(x, y - r)
      ctx.lineTo(x, y + r)
      break
  }
  ctx.stroke()
}

/**
 * Interactive astronomical image viewer: layered PNG stages with cross-fade, wheel zoom, drag pan,
 * candidate markers with an animated reveal, an optional draggable analysis region and a coordinate
 * read-out in full-frame pixels. Only display copies are shown; science data is never altered.
 */
export function ImageViewer({
  layers,
  activeKey,
  frame,
  markers = [],
  revealToken,
  roi,
  scanning = false,
  view,
  onViewChange,
  selectedKey,
  onSelect,
  label,
  className = '',
}: Props) {
  const reduce = useReducedMotion()
  const boxRef = useRef<HTMLDivElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [box, setBox] = useState({ w: 0, h: 0 })
  const [readout, setReadout] = useState<{ x: number; y: number } | null>(null)
  const progress = useRef(1)
  const [grabbing, setGrabbing] = useState(false)

  const pw = frame.width
  const ph = frame.height
  const fit = box.w > 0 ? Math.min(box.w / pw, box.h / ph) : 1
  const k = fit * view.zoom
  const tx = box.w / 2 - view.cx * pw * k
  const ty = box.h / 2 - view.cy * ph * k

  // Latest values for event handlers (avoids re-binding native listeners on every frame).
  const live = useRef({ view, k, tx, ty, box, frame, roi, markers, onViewChange, onSelect, pw, ph, fit })
  useLayoutEffect(() => {
    live.current = { view, k, tx, ty, box, frame, roi, markers, onViewChange, onSelect, pw, ph, fit }
  })

  useLayoutEffect(() => {
    const el = boxRef.current
    if (!el) return
    const ro = new ResizeObserver(() => setBox({ w: el.clientWidth, h: el.clientHeight }))
    ro.observe(el)
    setBox({ w: el.clientWidth, h: el.clientHeight })
    return () => ro.disconnect()
  }, [])

  const draw = useCallback(() => {
    const canvas = canvasRef.current
    const l = live.current
    if (!canvas || l.box.w === 0) return
    const dpr = window.devicePixelRatio || 1
    if (canvas.width !== Math.round(l.box.w * dpr) || canvas.height !== Math.round(l.box.h * dpr)) {
      canvas.width = Math.round(l.box.w * dpr)
      canvas.height = Math.round(l.box.h * dpr)
    }
    const ctx = canvas.getContext('2d')
    if (!ctx) return
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
    ctx.clearRect(0, 0, l.box.w, l.box.h)
    const toScreen = (x: number, y: number) => {
      const { u, v } = dataToPng(l.frame, x, y)
      return { sx: u * l.k + l.tx, sy: v * l.k + l.ty }
    }

    if (l.roi) {
      const a = toScreen(l.roi.x0 - 0.5, l.roi.y0 + l.roi.size - 0.5)
      const b = toScreen(l.roi.x0 + l.roi.size - 0.5, l.roi.y0 - 0.5)
      const w = b.sx - a.sx
      const h = b.sy - a.sy
      ctx.fillStyle = 'rgba(5,8,22,0.55)'
      ctx.beginPath()
      ctx.rect(0, 0, l.box.w, l.box.h)
      ctx.rect(a.sx, a.sy, w, h)
      ctx.fill('evenodd')
      ctx.strokeStyle = '#2DD4BF'
      ctx.lineWidth = 1.5
      ctx.shadowColor = '#2DD4BF'
      ctx.shadowBlur = 12
      ctx.strokeRect(a.sx, a.sy, w, h)
      ctx.shadowBlur = 0
      const c = Math.min(18, w / 3, h / 3)
      ctx.lineWidth = 3
      ctx.beginPath()
      for (const [cx, cy, dx, dy] of [
        [a.sx, a.sy, 1, 1],
        [a.sx + w, a.sy, -1, 1],
        [a.sx, a.sy + h, 1, -1],
        [a.sx + w, a.sy + h, -1, -1],
      ]) {
        ctx.moveTo(cx + dx * c, cy)
        ctx.lineTo(cx, cy)
        ctx.lineTo(cx, cy + dy * c)
      }
      ctx.stroke()
    }

    const n = l.markers.length
    const p = progress.current
    ctx.lineWidth = 1.8
    l.markers.forEach((m, i) => {
      const { sx, sy } = toScreen(m.x, m.y)
      if (sx < -20 || sy < -20 || sx > l.box.w + 20 || sy > l.box.h + 20) return
      const t = clamp((p - (0.6 * i) / Math.max(n, 1)) / 0.4, 0, 1)
      if (t <= 0) return
      const r = (m.size ?? 7) * easeOutBack(t)
      ctx.globalAlpha = t
      ctx.strokeStyle = m.color
      ctx.shadowColor = m.color
      ctx.shadowBlur = 6
      drawShape(ctx, m.shape, sx, sy, r)
      if (m.suspect) {
        ctx.shadowBlur = 0
        ctx.strokeStyle = '#FFF1C2'
        ctx.lineWidth = 1
        ctx.setLineDash([3, 3])
        ctx.beginPath()
        ctx.arc(sx, sy, r + 5, 0, Math.PI * 2)
        ctx.stroke()
        ctx.setLineDash([])
        ctx.lineWidth = 1.8
      }
      ctx.globalAlpha = 1
    })
    ctx.shadowBlur = 0
    if (selectedKey) {
      const m = l.markers.find((q) => q.key === selectedKey)
      if (m) {
        const { sx, sy } = toScreen(m.x, m.y)
        ctx.strokeStyle = '#FFB547'
        ctx.shadowColor = '#FFB547'
        ctx.shadowBlur = 14
        ctx.lineWidth = 2
        ctx.beginPath()
        ctx.arc(sx, sy, (m.size ?? 7) + 8, 0, Math.PI * 2)
        ctx.stroke()
        ctx.shadowBlur = 0
      }
    }
  }, [selectedKey])

  // Redraw on any view/marker/region change.
  useEffect(() => {
    draw()
  }, [draw, view, box, markers, roi?.x0, roi?.y0, roi?.size, frame, selectedKey])

  // Staggered reveal of markers whenever the token changes.
  useEffect(() => {
    if (reduce || revealToken === undefined) {
      progress.current = 1
      draw()
      return
    }
    progress.current = 0
    const start = performance.now()
    let raf = 0
    const tick = () => {
      progress.current = clamp((performance.now() - start) / 1100, 0, 1)
      draw()
      if (progress.current < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    // Finish even if frames are throttled (background tab, headless runs).
    const done = window.setTimeout(() => {
      progress.current = 1
      draw()
    }, 1300)
    return () => {
      cancelAnimationFrame(raf)
      clearTimeout(done)
      progress.current = 1
    }
  }, [revealToken, reduce, draw])

  const setZoomAt = useCallback((factor: number, mx: number, my: number) => {
    const l = live.current
    const zoom = clamp(l.view.zoom * factor, 1, MAX_ZOOM)
    const k2 = l.fit * zoom
    const pu = (mx - l.tx) / l.k
    const pv = (my - l.ty) / l.k
    const tx2 = mx - pu * k2
    const ty2 = my - pv * k2
    l.onViewChange({ zoom, cx: (l.box.w / 2 - tx2) / (l.pw * k2), cy: (l.box.h / 2 - ty2) / (l.ph * k2) })
  }, [])

  useEffect(() => {
    const el = boxRef.current
    if (!el) return
    const onWheel = (e: WheelEvent) => {
      e.preventDefault()
      const rect = el.getBoundingClientRect()
      setZoomAt(Math.exp(-e.deltaY * 0.0016), e.clientX - rect.left, e.clientY - rect.top)
    }
    el.addEventListener('wheel', onWheel, { passive: false })
    return () => el.removeEventListener('wheel', onWheel)
  }, [setZoomAt])

  const drag = useRef<{ mode: 'pan' | 'roi'; sx: number; sy: number; moved: number; x0?: number; y0?: number } | null>(null)

  const local = (e: React.PointerEvent) => {
    const rect = boxRef.current!.getBoundingClientRect()
    return { mx: e.clientX - rect.left, my: e.clientY - rect.top }
  }

  const insideRoi = (mx: number, my: number) => {
    const l = live.current
    if (!l.roi) return false
    const a = dataToPng(l.frame, l.roi.x0 - 0.5, l.roi.y0 + l.roi.size - 0.5)
    const b = dataToPng(l.frame, l.roi.x0 + l.roi.size - 0.5, l.roi.y0 - 0.5)
    return mx >= a.u * l.k + l.tx && mx <= b.u * l.k + l.tx && my >= a.v * l.k + l.ty && my <= b.v * l.k + l.ty
  }

  const onPointerDown = (e: React.PointerEvent) => {
    const { mx, my } = local(e)
    e.currentTarget.setPointerCapture(e.pointerId)
    const roiHit = insideRoi(mx, my)
    drag.current = { mode: roiHit ? 'roi' : 'pan', sx: mx, sy: my, moved: 0, x0: roi?.x0, y0: roi?.y0 }
    setGrabbing(true)
  }

  const onPointerMove = (e: React.PointerEvent) => {
    const { mx, my } = local(e)
    const l = live.current
    const { u, v } = { u: (mx - l.tx) / l.k, v: (my - l.ty) / l.k }
    const d = pngToData(l.frame, u, v)
    if (u >= 0 && v >= 0 && u <= l.pw && v <= l.ph) setReadout(d)
    else setReadout(null)
    const g = drag.current
    if (!g) return
    const dx = mx - g.sx
    const dy = my - g.sy
    g.moved = Math.max(g.moved, Math.hypot(dx, dy))
    if (g.mode === 'pan') {
      l.onViewChange({
        zoom: l.view.zoom,
        cx: l.view.cx - (mx - g.sx) / (l.pw * l.k),
        cy: l.view.cy - (my - g.sy) / (l.ph * l.k),
      })
      g.sx = mx
      g.sy = my
    } else if (l.roi && g.x0 !== undefined && g.y0 !== undefined) {
      const x0 = clamp(Math.round(g.x0 + (dx / l.k) * l.frame.stride), 0, Math.max(l.roi.width - l.roi.size, 0))
      const y0 = clamp(Math.round(g.y0 - (dy / l.k) * l.frame.stride), 0, Math.max(l.roi.height - l.roi.size, 0))
      l.roi.onChange(x0, y0)
    }
  }

  const onPointerUp = (e: React.PointerEvent) => {
    const g = drag.current
    drag.current = null
    setGrabbing(false)
    if (!g || g.moved > 4 || !onSelect) return
    const { mx, my } = local(e)
    const l = live.current
    let best: string | null = null
    let bestD = 14
    for (const m of l.markers) {
      const { u, v } = dataToPng(l.frame, m.x, m.y)
      const d = Math.hypot(u * l.k + l.tx - mx, v * l.k + l.ty - my)
      if (d < bestD) {
        bestD = d
        best = m.key
      }
    }
    onSelect(best)
  }

  const cursor = grabbing ? 'grabbing' : 'crosshair'
  const reset = () => onViewChange(INITIAL_VIEW)
  const zoomBy = (f: number) => setZoomAt(f, box.w / 2, box.h / 2)

  return (
    <div
      ref={boxRef}
      className={`relative overflow-hidden rounded-2xl border border-white/10 bg-black ${className}`}
      style={{ touchAction: 'none', cursor }}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerLeave={() => setReadout(null)}
      role="img"
      aria-label={label ? `${label}: etkileşimli astronomik görüntü` : 'Etkileşimli astronomik görüntü'}
    >
      <div
        className="absolute top-0 left-0 will-change-transform"
        style={{ width: pw, height: ph, transform: `translate(${tx}px, ${ty}px) scale(${k})`, transformOrigin: '0 0' }}
      >
        {layers.map((layer) => (
          <img
            key={layer.key}
            src={layer.url}
            alt=""
            draggable={false}
            className="absolute top-0 left-0 max-w-none select-none"
            style={{
              width: pw,
              height: ph,
              opacity: layer.key === activeKey ? 1 : 0,
              transition: reduce ? 'none' : 'opacity 450ms ease',
              imageRendering: k > 3 ? 'pixelated' : 'auto',
            }}
          />
        ))}
      </div>
      <canvas ref={canvasRef} className="pointer-events-none absolute inset-0 h-full w-full" />
      {scanning && <div className="scan-overlay" aria-hidden />}
      {label && (
        <span className="pointer-events-none absolute top-3 left-3 rounded-full border border-white/10 bg-space/70 px-3 py-1 text-xs font-medium text-ink backdrop-blur">
          {label}
        </span>
      )}
      <div className="absolute top-3 right-3 flex flex-col gap-1.5" onPointerDown={(e) => e.stopPropagation()}>
        <ViewButton label="Yakınlaştır" onClick={() => zoomBy(1.5)}><Plus size={15} /></ViewButton>
        <ViewButton label="Uzaklaştır" onClick={() => zoomBy(1 / 1.5)}><Minus size={15} /></ViewButton>
        <ViewButton label="Görünümü sıfırla" onClick={reset}><Home size={15} /></ViewButton>
      </div>
      <div className="pointer-events-none absolute bottom-3 left-3 rounded-full border border-white/10 bg-space/70 px-3 py-1 font-mono text-xs text-ink tabular-nums backdrop-blur">
        {readout ? `x ${readout.x.toFixed(1)} · y ${readout.y.toFixed(1)}` : 'imleci görüntü üzerine getirin'} · {view.zoom.toFixed(1)}×
      </div>
    </div>
  )
}

function ViewButton({ label, onClick, children }: { label: string; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      onClick={onClick}
      className="grid size-8 place-items-center rounded-lg border border-white/10 bg-space/70 text-ink backdrop-blur transition hover:border-aqua/60 hover:text-aqua"
    >
      {children}
    </button>
  )
}
