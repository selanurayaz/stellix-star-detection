import type { Layout } from 'plotly.js-basic-dist-min'

/** Shared dark, transparent chart theme; callers pass only what differs. */
export const GRID = 'rgba(183,194,222,.14)'

export function chartLayout(extra: Partial<Layout>, height = 340): Partial<Layout> {
  const { xaxis, yaxis, ...rest } = extra
  return {
    height,
    margin: { l: 56, r: 16, t: 36, b: 52 },
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
    font: { color: '#e8ecf8', size: 12 },
    hoverlabel: { bgcolor: '#101b35', bordercolor: '#2dd4bf', font: { color: '#e8ecf8' } },
    legend: { orientation: 'h', y: 1.14, font: { color: '#b7c2de' } },
    transition: { duration: 500, easing: 'cubic-in-out' },
    xaxis: { gridcolor: GRID, zerolinecolor: GRID, ...xaxis },
    yaxis: { gridcolor: GRID, zerolinecolor: GRID, ...yaxis },
    ...rest,
  }
}

