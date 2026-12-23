import { BarChart3, Download, Info } from 'lucide-react'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { MethodGlyph } from '../components/MethodGlyph'
import { chartLayout } from '../lib/chart'
import { LazyPlot } from '../components/LazyPlot'
import { ActionButton, EmptyState, ErrorState, LoadingState, PageHeader, Segmented } from '../components/ui/Controls'
import { GlassCard } from '../components/ui/GlassCard'
import { Reveal } from '../components/ui/Reveal'
import { Tag } from '../components/ui/Tag'
import { downloadCsv } from '../lib/csv'
import { getJson } from '../lib/http'
import { METHOD_COLOR, METHOD_LABEL, METHODS } from '../lib/types'
import type { ComparisonData, Method } from '../lib/types'

type Row = Record<string, number | string>
const LEVELS = ['low', 'medium', 'high']
const LEVEL_NAME: Record<string, string> = { low: 'Düşük', medium: 'Orta', high: 'Yüksek' }
const TEAL_FILL = 'rgba(45,212,191,0.28)'

const METRICS: { key: string; label: string; unit: string; lowerBetter: boolean; digits: number }[] = [
  { key: 'precision', label: 'Precision', unit: '', lowerBetter: false, digits: 3 },
  { key: 'recall', label: 'Recall', unit: '', lowerBetter: false, digits: 3 },
  { key: 'f1', label: 'F1', unit: '', lowerBetter: false, digits: 3 },
  { key: 'pos_rmse', label: 'Konum RMSE', unit: 'px', lowerBetter: true, digits: 3 },
  { key: 'phot_mae', label: 'Foto. MAE', unit: 'e⁻', lowerBetter: true, digits: 0 },
  { key: 'phot_rmse', label: 'Foto. RMSE', unit: 'e⁻', lowerBetter: true, digits: 0 },
  { key: 'flux_abs_rel_err_pct_mean', label: '|Göreli akı hatası|', unit: '%', lowerBetter: true, digits: 2 },
  { key: 'detect_seconds', label: 'Tespit süresi', unit: 's', lowerBetter: true, digits: 4 },
  { key: 'total_seconds', label: 'Ön işleme + tespit', unit: 's', lowerBetter: true, digits: 3 },
]

function useComparison() {
  const [state, setState] = useState<{ status: 'loading' } | { status: 'error'; message: string } | { status: 'ready'; data: ComparisonData }>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    getJson<ComparisonData>('/api/comparison', controller.signal)
      .then((data) => setState({ status: 'ready', data }))
      .catch((e: unknown) => {
        if (!controller.signal.aborted) setState({ status: 'error', message: e instanceof Error ? e.message : 'Sonuçlar alınamadı' })
      })
    return () => controller.abort()
  }, [attempt])
  const load = useCallback(() => {
    setState({ status: 'loading' })
    setAttempt((n) => n + 1)
  }, [])
  return { state, load }
}

function barChart(summary: Row[], metric: string, ylabel: string, log = false, range?: [number, number]) {
  const val = (m: Method, suffix: string) => LEVELS.map((lv) => Number(summary.find((r) => r.level === lv && r.method === m)?.[`${metric}_${suffix}`] ?? NaN))
  const data = METHODS.map((m) => ({
    type: 'bar' as const,
    name: METHOD_LABEL[m],
    x: LEVELS.map((l) => LEVEL_NAME[l]),
    y: val(m, 'mean'),
    error_y: { type: 'data' as const, array: val(m, 'std'), color: '#b7c2de', thickness: 1.2 },
    marker: m === 'opencv' ? { color: METHOD_COLOR.opencv } : { color: METHOD_COLOR.dao, pattern: { shape: '/' as const, fgcolor: METHOD_COLOR.dao, bgcolor: TEAL_FILL, size: 7 } },
    hovertemplate: `${METHOD_LABEL[m]}<br>%{x}: %{y:.4g}<extra></extra>`,
  }))
  const layout = chartLayout({
    barmode: 'group',
    xaxis: { title: { text: 'Gürültü seviyesi' } },
    yaxis: { title: { text: ylabel }, type: log ? 'log' : 'linear', ...(range ? { range } : {}) },
  })
  return { data, layout }
}

function Chart({ summary, metric, ylabel, title, log, range }: { summary: Row[]; metric: string; ylabel: string; title: string; log?: boolean; range?: [number, number] }) {
  const { data, layout } = useMemo(() => barChart(summary, metric, ylabel, log, range), [summary, metric, ylabel, log, range])
  return <GlassCard className="p-4"><h3 className="mb-1 text-center font-display text-sm font-semibold text-white">{title}</h3><LazyPlot data={data} layout={layout} height={320} /></GlassCard>
}

function NoiseLines({ summary }: { summary: Row[] }) {
  const dashes = { precision: 'dot', recall: 'dash', f1: 'solid' } as const
  const data = METHODS.flatMap((m) =>
    (['precision', 'recall', 'f1'] as const).map((k) => {
      const rows = LEVELS.map((lv) => summary.find((r) => r.level === lv && r.method === m)!)
      return {
        type: 'scatter' as const,
        mode: 'lines+markers' as const,
        name: `${METHOD_LABEL[m]} ${k === 'f1' ? 'F1' : k === 'recall' ? 'Recall' : 'Precision'}`,
        x: rows.map((r) => Number(r.noise_sigma)),
        y: rows.map((r) => Number(r[`${k}_mean`])),
        error_y: { type: 'data' as const, array: rows.map((r) => Number(r[`${k}_std`])), thickness: 1 },
        line: { color: METHOD_COLOR[m], dash: dashes[k], width: 2 },
        marker: { color: METHOD_COLOR[m], symbol: m === 'opencv' ? ('circle' as const) : ('diamond' as const), size: 9 },
      }
    }),
  )
  const layout = chartLayout({ xaxis: { title: { text: 'Gaussian gürültü σ [e⁻]' } }, yaxis: { title: { text: 'Skor' }, range: [0, 1.05] }, legend: { orientation: 'h', y: 1.18, font: { color: '#b7c2de' } } }, 420)
  return <GlassCard className="p-4"><h3 className="mb-1 text-center font-display text-sm font-semibold text-white">Gürültü seviyesine göre performans</h3><LazyPlot data={data} layout={layout} height={420} /></GlassCard>
}

/** Plain-language findings derived only from the saved numbers (nothing hand-written about results). */
function findings(summary: Row[]) {
  const value = (lv: string, m: Method, key: string) => Number(summary.find((r) => r.level === lv && r.method === m)?.[`${key}_mean`])
  const wins: Record<Method, { strong: string[]; weak: string[] }> = { opencv: { strong: [], weak: [] }, dao: { strong: [], weak: [] } }
  const lines: string[] = []
  for (const metric of METRICS) {
    const better = (lv: string): Method | null => {
      const a = value(lv, 'opencv', metric.key)
      const b = value(lv, 'dao', metric.key)
      if (a === b) return null
      return (metric.lowerBetter ? a < b : a > b) ? 'opencv' : 'dao'
    }
    const winners = LEVELS.map(better)
    const first = winners[0]
    if (winners.every((w) => w === null)) {
      const v = value('low', 'opencv', metric.key).toLocaleString('tr-TR', { maximumFractionDigits: metric.digits })
      lines.push(`${metric.label}: iki yöntem de her seviyede aynı değeri aldı (${v}${metric.unit ? ' ' + metric.unit : ''}); bu ölçüte göre fark yok.`)
      continue
    }
    const range = (m: Method) => {
      const v = LEVELS.map((lv) => value(lv, m, metric.key))
      const fmt = (x: number) => x.toLocaleString('tr-TR', { maximumFractionDigits: metric.digits })
      return `${fmt(Math.min(...v))}–${fmt(Math.max(...v))}${metric.unit ? ' ' + metric.unit : ''}`
    }
    if (first && winners.every((w) => w === first)) {
      const loser: Method = first === 'opencv' ? 'dao' : 'opencv'
      wins[first].strong.push(metric.label)
      wins[loser].weak.push(metric.label)
      lines.push(`${metric.label}: ${METHOD_LABEL[first]} her üç gürültü seviyesinde ${metric.lowerBetter ? 'daha düşük' : 'daha yüksek'} (${METHOD_LABEL[first]} ${range(first)} · ${METHOD_LABEL[loser]} ${range(loser)}).`)
    } else {
      lines.push(`${metric.label}: üstün yöntem gürültü seviyesine göre değişiyor (OpenCV ${range('opencv')} · DAOStarFinder ${range('dao')}).`)
    }
  }
  return { wins, lines }
}

function SummaryTable({ summary }: { summary: Row[] }) {
  const cols = [...METRICS]
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[1000px] text-left text-sm">
        <thead><tr className="border-b border-white/10 text-xs tracking-wider text-mist uppercase"><th className="px-2 py-2">Gürültü</th><th className="px-2 py-2">Yöntem</th>{cols.map((c) => <th key={c.key} className="px-2 py-2 font-medium">{c.label}{c.unit ? ` [${c.unit}]` : ''}</th>)}<th className="px-2 py-2">Seed</th></tr></thead>
        <tbody>
          {summary.map((r) => (
            <tr key={`${r.level}-${r.method}`} className="border-b border-white/5">
              <td className="px-2 py-1.5">{LEVEL_NAME[String(r.level)]}</td>
              <td className="px-2 py-1.5"><span className="flex items-center gap-1.5"><MethodGlyph method={r.method as Method} /> {METHOD_LABEL[r.method as Method]}</span></td>
              {cols.map((c) => <td key={c.key} className="px-2 py-1.5 font-mono">{Number(r[`${c.key}_mean`]).toPrecision(4)} ± {Number(r[`${c.key}_std`]).toPrecision(2)}</td>)}
              <td className="px-2 py-1.5 font-mono">{r.n_runs}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function Comparison() {
  const { state, load } = useComparison()
  const [tab, setTab] = useState<'prf' | 'pos' | 'time' | 'tables'>('prf')

  return (
    <section className="mx-auto max-w-[1400px] px-5 py-8 lg:px-8">
      <PageHeader title="Algoritma Karşılaştırması" text="Sentetik görüntülerde, her gürültü seviyesinde çok sayıda seed ile elde edilen kayıtlı deney sonuçları (ortalama ± standart sapma). İki algoritma aynı görüntüleri aldı; parametreler sonuçlara göre ayarlanmadı." tag={<Tag kind="synthetic" />} />
      {state.status === 'loading' && <GlassCard><LoadingState text="Kayıtlı sonuçlar okunuyor…" /></GlassCard>}
      {state.status === 'error' && <GlassCard><ErrorState message={state.message} onRetry={load} /></GlassCard>}
      {state.status === 'ready' && !state.data.available && (
        <GlassCard>
          <EmptyState icon={BarChart3} title="Deney sonuçları bulunamadı" text="Kayıtlı sonuçlar results/evaluation/ içinde olmalı. Üretmek için proje kökünde (sanal ortam etkinken) çalıştırın:">
            <code className="rounded-lg bg-space/80 px-3 py-2 text-aqua">{state.data.command}</code>
          </EmptyState>
          <div className="pb-6 text-center"><ActionButton variant="ghost" onClick={load}>Yeniden dene</ActionButton></div>
        </GlassCard>
      )}
      {state.status === 'ready' && state.data.available && <Loaded data={state.data} tab={tab} setTab={setTab} />}
    </section>
  )
}

function Loaded({ data, tab, setTab }: { data: ComparisonData; tab: 'prf' | 'pos' | 'time' | 'tables'; setTab: (t: 'prf' | 'pos' | 'time' | 'tables') => void }) {
  const summary = useMemo(() => (data.summary ?? []) as Row[], [data.summary])
  const runs = (data.runs ?? []) as Row[]
  const { wins, lines } = useMemo(() => findings(summary), [summary])
  const real = data.real_m4?.methods

  return (
    <div className="space-y-6">
      <p className="text-sm text-mist">{data.n_runs} kayıtlı deney · her seviyede {data.seeds_per_level} farklı random seed · 3 gürültü seviyesi × 2 algoritma.</p>
      <Segmented
        name="cmp-tab"
        ariaLabel="Karşılaştırma bölümü"
        value={tab}
        onChange={setTab}
        options={[{ value: 'prf', label: 'Precision / Recall / F1' }, { value: 'pos', label: 'Konum ve fotometri' }, { value: 'time', label: 'Çalışma süresi' }, { value: 'tables', label: 'Tablolar' }]}
      />
      {tab === 'prf' && (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-3">
            {['precision', 'recall', 'f1'].map((k, i) => (
              <Reveal key={k} index={i}><Chart summary={summary} metric={k} ylabel={METRICS.find((m) => m.key === k)!.label} title={METRICS.find((m) => m.key === k)!.label} range={[0, 1.05]} /></Reveal>
            ))}
          </div>
          <Reveal><NoiseLines summary={summary} /></Reveal>
        </div>
      )}
      {tab === 'pos' && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Chart summary={summary} metric="pos_rmse" ylabel="Piksel" title="Konum RMSE" />
          <Chart summary={summary} metric="flux_abs_rel_err_pct_mean" ylabel="%" title="Ortalama |göreli akı hatası|" />
          <Chart summary={summary} metric="phot_mae" ylabel="e⁻" title="Fotometrik MAE" />
          <Chart summary={summary} metric="phot_rmse" ylabel="e⁻" title="Fotometrik RMSE" />
          <p className="text-xs text-mist lg:col-span-2">Fotometrik hatalar eşleşen ve güvenilir ölçümlü yıldızlarda hesaplanır; dışarıda kalanlar runs tablosundaki phot_n_excluded sütunundadır.</p>
        </div>
      )}
      {tab === 'time' && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Chart summary={summary} metric="detect_seconds" ylabel="saniye (log)" title="Yalnızca tespit" log />
          <Chart summary={summary} metric="total_seconds" ylabel="saniye (log)" title="Ön işleme dahil toplam" log />
          <p className="text-xs text-mist lg:col-span-2">Süreler tekrarlı ölçümlerin medyanıdır; ön işleme iki yöntem için ortaktır. Logaritmik eksen kullanılır.</p>
        </div>
      )}
      {tab === 'tables' && (
        <div className="space-y-4">
          <GlassCard className="p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-3"><h2 className="font-display text-base font-semibold text-white">Özet (ortalama ± std)</h2><ActionButton variant="ghost" icon={Download} onClick={() => downloadCsv('stellix_summary.csv', summary)}>Özet CSV indir</ActionButton></div>
            <SummaryTable summary={summary} />
          </GlassCard>
          <GlassCard className="p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-3"><h2 className="font-display text-base font-semibold text-white">Deney bazlı tablo <span className="text-sm font-normal text-mist">· {runs.length} satır</span></h2><ActionButton variant="ghost" icon={Download} onClick={() => downloadCsv('stellix_runs.csv', runs)}>Deney CSV indir</ActionButton></div>
            <div className="max-h-96 overflow-auto">
              <table className="w-full min-w-[900px] text-left text-sm">
                <thead className="sticky top-0 bg-night"><tr className="text-xs tracking-wider text-mist uppercase">{['level', 'seed', 'method', 'tp', 'fp', 'fn', 'precision', 'recall', 'f1', 'pos_rmse', 'phot_mae', 'detect_seconds'].map((h) => <th key={h} className="px-2 py-2 font-medium">{h}</th>)}</tr></thead>
                <tbody>{runs.map((r, i) => <tr key={i} className="border-b border-white/5 font-mono">{['level', 'seed', 'method', 'tp', 'fp', 'fn', 'precision', 'recall', 'f1', 'pos_rmse', 'phot_mae', 'detect_seconds'].map((h) => <td key={h} className="px-2 py-1">{typeof r[h] === 'number' ? Number(r[h]).toPrecision(4) : r[h]}</td>)}</tr>)}</tbody>
              </table>
            </div>
          </GlassCard>
        </div>
      )}

      <Reveal>
        <GlassCard className="p-6">
          <h2 className="mb-1 font-display text-lg font-semibold text-white">Sonuçlara dayalı değerlendirme</h2>
          <p className="mb-4 text-sm text-mist">Aşağıdaki cümleler yukarıdaki kayıtlı sayılardan otomatik türetilmiştir; yalnızca sentetik, Gaussian PSF’li görüntüler için geçerlidir.</p>
          <div className="grid gap-4 md:grid-cols-2">
            {METHODS.map((m) => (
              <div key={m} className="rounded-xl border bg-space/40 p-4" style={{ borderColor: `${METHOD_COLOR[m]}66` }}>
                <h3 className="flex items-center gap-2 font-display font-semibold text-white"><MethodGlyph method={m} /> {METHOD_LABEL[m]}</h3>
                <p className="mt-2 text-sm text-ink"><strong className="text-aqua">Güçlü yönler</strong> (3 seviyede de önde): {wins[m].strong.length ? wins[m].strong.join(', ') : 'tutarlı bir üstünlük yok'}.</p>
                <p className="mt-1 text-sm text-ink"><strong className="text-gold">Zayıf yönler</strong> (3 seviyede de geride): {wins[m].weak.length ? wins[m].weak.join(', ') : 'tutarlı bir zayıflık yok'}.</p>
              </div>
            ))}
          </div>
          <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-mist">{lines.map((l) => <li key={l}>{l}</li>)}</ul>
        </GlassCard>
      </Reveal>

      <Reveal>
        <GlassCard className="p-6">
          <div className="mb-2 flex items-center gap-3"><h2 className="font-display text-lg font-semibold text-white">Gerçek M4 görüntüsü</h2><Tag kind="real" /></div>
          <p className="mb-4 flex gap-2 rounded-lg border border-cosmic/40 bg-cosmic/10 p-3 text-sm text-ink"><Info size={18} className="shrink-0 text-cosmic" /> Gerçek M4 görüntüsü için referans katalog bulunmadığından Precision, Recall veya F1-score hesaplanmaz. Aşağıdaki sayılar yalnızca yıldız adayı sayısıdır.</p>
          {real ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[560px] text-left text-sm">
                <thead><tr className="border-b border-white/10 text-xs tracking-wider text-mist uppercase">{['Yöntem', 'Aday (önce)', 'Şüpheli artefakt', 'Aday (sonra)', 'Tespit [s]'].map((h) => <th key={h} className="px-2 py-2 font-medium">{h}</th>)}</tr></thead>
                <tbody>{Object.entries(real).map(([m, v]) => <tr key={m} className="border-b border-white/5"><td className="px-2 py-1.5"><span className="flex items-center gap-1.5"><MethodGlyph method={m as Method} /> {METHOD_LABEL[m as Method]}</span></td><td className="px-2 py-1.5 font-mono">{v.candidates_before}</td><td className="px-2 py-1.5 font-mono">{v.suspect_artifacts}</td><td className="px-2 py-1.5 font-mono">{v.candidates_after}</td><td className="px-2 py-1.5 font-mono">{v.detect_seconds.toPrecision(3)}</td></tr>)}</tbody>
              </table>
              <p className="mt-3 text-xs text-mist">Artefakt filtresi gerçek yıldızları da işaretleyebilir; doğruluk artışı iddia edilmez.</p>
            </div>
          ) : <p className="text-sm text-mist">Gerçek M4 aday sayıları kayıtlı değil (real_and_run_info.json bulunamadı).</p>}
        </GlassCard>
      </Reveal>
    </div>
  )
}
