import createPlotlyComponent from 'react-plotly.js/factory'
import Plotly from 'plotly.js-basic-dist-min'
import type { EvaluationInfo } from '../lib/api'

const Plot = createPlotlyComponent(Plotly)

const LEVEL_NAMES: Record<string, string> = { low: 'Düşük', medium: 'Orta', high: 'Yüksek' }

/** Grouped F1 bars (mean ± std over seeds) per noise level. DAO bars are hatched, not only recoloured. */
export default function ComparisonChart({ evaluation }: { evaluation: EvaluationInfo }) {
  const levels = evaluation.levels ?? []
  const x = levels.map((l) => LEVEL_NAMES[l.level] ?? l.level)
  const trace = (method: 'opencv' | 'dao', name: string, color: string, hatch: string) => ({
    type: 'bar' as const,
    name,
    x,
    y: levels.map((l) => l.methods[method].f1),
    error_y: { type: 'data' as const, array: levels.map((l) => l.methods[method].f1_std), color: '#b7c2de' },
    marker: hatch ? { color, pattern: { shape: hatch, fgcolor: color, bgcolor: 'rgba(45,212,191,0.22)', size: 7 } } : { color },
    hovertemplate: `${name}<br>F1 = %{y:.3f}<extra></extra>`,
  })
  return (
    <Plot
      data={[trace('opencv', 'OpenCV', '#A78BFA', ''), trace('dao', 'DAOStarFinder', '#2DD4BF', '/')]}
      layout={{
        barmode: 'group',
        height: 340,
        margin: { l: 52, r: 16, t: 16, b: 48 },
        paper_bgcolor: 'rgba(0,0,0,0)',
        plot_bgcolor: 'rgba(0,0,0,0)',
        font: { color: '#e8ecf8', size: 12 },
        xaxis: { title: { text: 'Gürültü seviyesi' }, gridcolor: 'rgba(154,167,199,.12)' },
        yaxis: { title: { text: 'F1-score' }, range: [0, 1.05], gridcolor: 'rgba(154,167,199,.12)' },
        legend: { orientation: 'h', y: 1.12, font: { color: '#b7c2de' } },
      }}
      config={{ displayModeBar: false, responsive: true }}
      style={{ width: '100%' }}
    />
  )
}
