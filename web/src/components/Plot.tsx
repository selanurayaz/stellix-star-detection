import createPlotlyComponent from 'react-plotly.js/factory'
import Plotly from 'plotly.js-basic-dist-min'
import type { Data, Layout } from 'plotly.js-basic-dist-min'

const PlotlyPlot = createPlotlyComponent(Plotly)

interface Props {
  data: Data[]
  layout: Partial<Layout>
}

/** Interactive Plotly chart (loaded lazily by `LazyPlot`). */
export default function Plot({ data, layout }: Props) {
  return (
    <PlotlyPlot
      data={data}
      layout={layout}
      config={{ displayModeBar: false, responsive: true }}
      style={{ width: '100%' }}
      useResizeHandler
    />
  )
}
