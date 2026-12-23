/**
 * Mapping between full-frame data coordinates (x right, y up, pixel centres at integers) and the
 * pixel grid of a down-sampled, vertically flipped PNG preview (u right, v down).
 */
export interface Frame {
  /** Full-frame coordinates of the first preview column/row. */
  ox: number
  oy: number
  stride: number
  /** Preview size in preview pixels. */
  width: number
  height: number
}

export function dataToPng(f: Frame, x: number, y: number): { u: number; v: number } {
  return { u: (x - f.ox) / f.stride + 0.5, v: f.height - ((y - f.oy) / f.stride + 0.5) }
}

export function pngToData(f: Frame, u: number, v: number): { x: number; y: number } {
  return { x: f.ox + (u - 0.5) * f.stride, y: f.oy + (f.height - v - 0.5) * f.stride }
}
