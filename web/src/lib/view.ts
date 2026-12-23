export type MarkerShape = 'circle' | 'diamond' | 'square' | 'cross' | 'plus'

export interface Marker {
  key: string
  x: number
  y: number
  shape: MarkerShape
  color: string
  size?: number
  /** Dashed outer ring for artefact-suspect candidates (shape is unchanged). */
  suspect?: boolean
}

/** Zoom relative to "fit" and the view centre as fractions of the preview size. */
export interface ViewState {
  zoom: number
  cx: number
  cy: number
}


export const INITIAL_VIEW: ViewState = { zoom: 1, cx: 0.5, cy: 0.5 }
