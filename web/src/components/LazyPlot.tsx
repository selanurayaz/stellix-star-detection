import { lazy, Suspense } from 'react'
import type { Data, Layout } from 'plotly.js-basic-dist-min'

const Plot = lazy(() => import('./Plot'))

/** Plotly chart whose ~1 MB bundle is only fetched when a chart is first shown. */
export function LazyPlot({ data, layout, height = 340 }: { data: Data[]; layout: Partial<Layout>; height?: number }) {
  return (
    <Suspense fallback={<div className="grid place-items-center text-sm text-mist" style={{ height }}>Grafik yükleniyor…</div>}>
      <Plot data={data} layout={layout} />
    </Suspense>
  )
}
