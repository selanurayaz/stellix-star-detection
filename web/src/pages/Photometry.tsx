import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Download, ScanSearch } from 'lucide-react'
import { useState } from 'react'
import type { ReactNode } from 'react'
import { MethodGlyph } from '../components/MethodGlyph'
import { chartLayout } from '../lib/chart'
import { LazyPlot } from '../components/LazyPlot'
import { ActionButton, EmptyState, PageHeader, Segmented, Switch, Tip } from '../components/ui/Controls'
import { GlassCard } from '../components/ui/GlassCard'
import { GradientButton } from '../components/ui/GradientButton'
import { Tag } from '../components/ui/Tag'
import { downloadCsv } from '../lib/csv'
import { METHOD_COLOR, METHOD_LABEL, METHODS } from '../lib/types'
import type { AnalysisResult, Candidate, Method } from '../lib/types'
import { useWorkspace } from '../state/workspace'

const GOLD = '#FFB547'
const TEAL = '#2DD4BF'
const PAGE = 20

const FLAGS: { key: keyof Candidate; label: string; tip: string }[] = [
  { key: 'flag_edge', label: 'Görüntü kenarına yakın', tip: 'Apertür veya annulus görüntü sınırına taşıyor.' },
  { key: 'flag_invalid', label: 'Geçersiz/kapsama dışı piksel içeriyor', tip: 'Apertürde sonlu olmayan veya WHT = 0 piksel var.' },
  { key: 'flag_bad_background', label: 'Yetersiz arka plan pikseli', tip: 'Annulus içinde güvenilir arka plan için yeterli piksel yok.' },
  { key: 'flag_nonpositive_flux', label: 'Sıfır veya negatif akı', tip: 'Arka plan çıkarıldıktan sonra akı ≤ 0; göreli kadir hesaplanmaz.' },
]

type SortKey = 'id' | 'x' | 'y' | 'flux' | 'background' | 'rel_flux' | 'rel_mag'

const COLUMNS: { key: SortKey; label: string }[] = [
  { key: 'id', label: 'ID' },
  { key: 'x', label: 'x' },
  { key: 'y', label: 'y' },
  { key: 'flux', label: 'Apertür akısı' },
  { key: 'background', label: 'Arka plan/px' },
  { key: 'rel_flux', label: 'Göreli akı' },
  { key: 'rel_mag', label: 'Göreli kadir' },
]

const num = (v: number | null | undefined, digits = 4) => (v === null || v === undefined ? '—' : Number(v.toPrecision(digits)).toLocaleString('tr-TR', { maximumFractionDigits: 6 }))

function status(c: Candidate): { text: string; cls: string } {
  if (c.artifact_suspect) return { text: 'Şüpheli artefakt', cls: 'border-dashed border-starlight/70 text-starlight' }
  if (!c.reliable) return { text: 'Bayraklı ölçüm', cls: 'border-gold/50 text-gold' }
  return { text: 'Güvenilir ölçüm', cls: 'border-aqua/50 text-aqua' }
}

function Stat({ label, value, note }: { label: string; value: ReactNode; note?: string }) {
  return (
    <div className="rounded-xl border border-white/10 bg-space/40 p-3.5">
      <p className="text-xs tracking-wider text-mist uppercase">{label}</p>
      <p className="mt-1 font-display text-2xl font-semibold text-white tabular-nums">{value}</p>
      {note && <p className="text-xs text-mist">{note}</p>}
    </div>
  )
}

/** Histogram bins computed from the real values (the basic Plotly bundle has no histogram trace). */
function bin(values: number[], nBins = 24) {
  const lo = Math.min(...values)
  const hi = Math.max(...values)
  const width = (hi - lo) / nBins || 1
  const counts = new Array<number>(nBins).fill(0)
  for (const v of values) counts[Math.min(nBins - 1, Math.floor((v - lo) / width))]++
  return { centers: counts.map((_, i) => lo + (i + 0.5) * width), counts, width }
}

function Detail({ analysis, method, row }: { analysis: AnalysisResult; method: Method; row: Candidate }) {
  const { aperture_radius: ap, annulus } = analysis.params
  const half = Math.min(60, Math.max(20, Math.ceil(annulus[1]) + 6))
  const size = 2 * half + 1
  const ix = Math.round(row.x)
  const iy = Math.round(row.y)
  const cx = row.x - (ix - half) + 0.5
  const cy = size - (row.y - (iy - half) + 0.5)
  const st = status(row)
  const fields: [string, string][] = [
    ['Konum (tam çerçeve)', `x ${row.x.toFixed(2)} · y ${row.y.toFixed(2)}`],
    ['Apertür akısı', num(row.flux, 6)],
    ['Arka plan / piksel', num(row.background, 5)],
    ['Tepe piksel', num(row.peak_pixel, 6)],
    ['Göreli akı', num(row.rel_flux)],
    ['Göreli kadir', num(row.rel_mag)],
  ]
  return (
    <GlassCard className="p-5">
      <h3 className="mb-3 flex items-center gap-2 font-display text-base font-semibold text-white">
        <MethodGlyph method={method} /> Aday #{row.id} <span className="text-sm font-normal text-mist">· {METHOD_LABEL[method]}</span>
      </h3>
      <div className="grid gap-5 sm:grid-cols-[minmax(0,260px)_1fr]">
        <div>
          <div className="relative aspect-square overflow-hidden rounded-xl border border-white/10 bg-black">
            <img src={`/api/analysis/${analysis.id}/cutout.png?x=${row.x}&y=${row.y}&half=${half}`} alt={`Aday ${row.id} yakınlaştırılmış görüntü`} className="absolute inset-0 h-full w-full" style={{ imageRendering: 'pixelated' }} />
            <svg viewBox={`0 0 ${size} ${size}`} className="absolute inset-0 h-full w-full" aria-hidden>
              <circle cx={cx} cy={cy} r={ap} fill="none" stroke={GOLD} strokeWidth="0.35" />
              <circle cx={cx} cy={cy} r={annulus[0]} fill="none" stroke={TEAL} strokeWidth="0.3" strokeDasharray="1.2 0.8" />
              <circle cx={cx} cy={cy} r={annulus[1]} fill="none" stroke={TEAL} strokeWidth="0.3" strokeDasharray="1.2 0.8" />
              <path d={`M${cx - 1} ${cy}H${cx + 1}M${cx} ${cy - 1}V${cy + 1}`} stroke="#fff" strokeWidth="0.2" />
            </svg>
          </div>
          <p className="mt-2 text-xs text-mist">
            <span style={{ color: GOLD }}>●</span> apertür {ap} px · <span style={{ color: TEAL }}>◌</span> annulus {annulus[0]}–{annulus[1]} px. Gösterim kopyası; ölçüm orijinal piksellerle yapılır.
          </p>
        </div>
        <div>
          <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs ${st.cls}`}>{st.text}</span>
          <dl className="mt-3 space-y-1.5 text-sm">
            {fields.map(([k, v]) => (
              <div key={k} className="flex justify-between gap-3 border-b border-white/5 py-1">
                <dt className="text-mist">{k}</dt>
                <dd className="font-mono text-ink">{v}</dd>
              </div>
            ))}
          </dl>
          <p className="mt-3 text-xs text-mist">
            Etkin bayraklar: {FLAGS.filter((f) => row[f.key]).map((f) => f.label).join('; ') || 'yok'}.
            {row.artifact_suspect && ' Bu aday parlak bir kaynağın eksen çizgisi/halesi bölgesine düşüyor; doğrulanmış yıldız olarak sunulmaz.'}
          </p>
        </div>
      </div>
    </GlassCard>
  )
}

export function Photometry() {
  const { analysis, selected, setSelected } = useWorkspace()
  const available = METHODS.filter((m) => analysis?.tables[m])
  const [method, setMethod] = useState<Method>(selected?.method ?? 'dao')
  const [hideSuspects, setHideSuspects] = useState(false)
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: 'flux', dir: -1 })
  const [page, setPage] = useState(0)

  const active: Method = available.includes(method) ? method : (available[0] ?? 'dao')
  const all = analysis?.tables[active] ?? []
  const rows = hideSuspects ? all.filter((c) => !c.artifact_suspect) : all
  const sorted = (() => {
    const val = (c: Candidate) => c[sort.key] ?? Number.NEGATIVE_INFINITY
    return [...rows].sort((a, b) => (val(a) - val(b)) * sort.dir)
  })()

  if (!analysis) {
    return (
      <section className="mx-auto max-w-4xl px-6 py-10">
        <PageHeader title="Fotometrik Analiz" text="Apertür fotometrisi orijinal piksellerle yapılır; yalnızca göreli akı ve göreli kadir verilir." />
        <GlassCard>
          <EmptyState icon={ScanSearch} title="Henüz analiz yok" text="Fotometrik tablo, Görüntü Analizi sayfasında çalıştırdığınız gerçek analizden gelir. Önce bir analiz başlatın.">
            <GradientButton to="/goruntu-analizi">Görüntü Analizi&apos;ne git</GradientButton>
          </EmptyState>
        </GlassCard>
      </section>
    )
  }

  const reliable = rows.filter((c) => c.reliable)
  const clean = reliable.filter((c) => !c.artifact_suspect)
  const mags = clean.map((c) => c.rel_mag).filter((v): v is number => v !== null)
  const top = clean.filter((c) => (c.flux ?? 0) > 0).sort((a, b) => (b.flux ?? 0) - (a.flux ?? 0)).slice(0, 10)
  const selectedRow = selected && selected.method === active ? all.find((c) => c.id === selected.id) : undefined
  const pages = Math.max(1, Math.ceil(sorted.length / PAGE))
  const safePage = Math.min(page, pages - 1)
  const visible = sorted.slice(safePage * PAGE, (safePage + 1) * PAGE)
  const hist = mags.length > 1 ? bin(mags) : null

  const exportCsv = () =>
    downloadCsv(`stellix_photometry_${active}.csv`, rows as unknown as Record<string, unknown>[], [
      'id', 'x', 'y', 'flux', 'background', 'peak_pixel', 'rel_flux', 'rel_mag', 'reliable',
      'flag_edge', 'flag_invalid', 'flag_saturated', 'flag_bad_background', 'flag_nonpositive_flux', 'artifact_suspect',
    ])

  return (
    <section className="mx-auto max-w-[1400px] px-5 py-8 lg:px-8">
      <PageHeader
        title="Fotometrik Analiz"
        text="Apertür fotometrisi orijinal (filtrelenmemiş) piksel değerleriyle yapılır. Yalnızca göreli akı ve göreli kadir verilir; kalibrasyon olmadan mutlak parlaklık iddia edilmez."
        tag={<Tag kind={analysis.kind === 'synthetic' ? 'synthetic' : 'real'} />}
      />
      <p className="mb-4 text-sm text-mist">
        Analiz: {analysis.label} · apertür {analysis.params.aperture_radius} px · annulus {analysis.params.annulus[0]}–{analysis.params.annulus[1]} px
      </p>
      <div className="mb-5 flex flex-wrap items-center gap-4">
        <Segmented
          name="phot-method"
          ariaLabel="Algoritma"
          value={active}
          onChange={(m) => {
            setMethod(m)
            setPage(0)
          }}
          options={available.map((m) => ({ value: m, label: METHOD_LABEL[m] }))}
        />
        <Switch label="Şüpheli artefaktları gizle" checked={hideSuspects} onChange={setHideSuspects} />
      </div>

      {rows.length === 0 ? (
        <GlassCard><EmptyState title="Gösterilecek aday yok" text="Bu ayarlarla aday bulunamadı. Sigma eşiğini düşürmeyi veya şüphelileri göstermeyi deneyin." /></GlassCard>
      ) : (
        <div className="space-y-6">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Aday" value={rows.length} />
            <Stat label="Güvenilir ölçüm" value={reliable.length} note="bayraksız" />
            <Stat label="Bayraklı ölçüm" value={rows.length - reliable.length} />
            <Stat label="Şüpheli artefakt" value={rows.filter((c) => c.artifact_suspect).length} note="doğrulanmış yıldız değil" />
          </div>

          <GlassCard className="p-5">
            <h2 className="mb-3 font-display text-base font-semibold text-white">Güvenilirlik bayrakları</h2>
            <div className="grid gap-x-8 gap-y-1 sm:grid-cols-2">
              {FLAGS.map((f) => (
                <div key={f.key} className="flex items-center justify-between border-b border-white/5 py-1.5 text-sm">
                  <Tip text={f.tip}><span className="cursor-help text-ink">{f.label}</span></Tip>
                  <span className="font-mono text-aqua tabular-nums">{rows.filter((c) => c[f.key]).length}</span>
                </div>
              ))}
              <div className="flex items-center justify-between border-b border-white/5 py-1.5 text-sm">
                <Tip text="Doyma seviyesi bilinmediğinden doygun aday sayısı hesaplanamaz; sıfır sonucu da çıkarılmaz.">
                  <span className="cursor-help text-ink">Doygun</span>
                </Tip>
                <span className="text-gold">Değerlendirilemedi</span>
              </div>
            </div>
          </GlassCard>

          <div className="grid gap-6 lg:grid-cols-2">
            <GlassCard className="p-5">
              <h3 className="mb-1 text-center font-display text-sm font-semibold text-white">Parlaklık dağılımı</h3>
              {hist ? (
                <LazyPlot
                  height={340}
                  data={[{ type: 'bar', x: hist.centers, y: hist.counts, width: hist.width * 0.92, marker: { color: TEAL }, hovertemplate: 'Kadir %{x:.2f}<br>%{y} aday<extra></extra>' }]}
                  layout={chartLayout({ xaxis: { title: { text: 'Göreli kadir (0 = en parlak güvenilir aday)' } }, yaxis: { title: { text: 'Aday sayısı' } }, showlegend: false })}
                />
              ) : (
                <EmptyState title="Dağılım çizilemedi" text="Güvenilir, artefakt şüphesi olmayan yeterli ölçüm yok." />
              )}
            </GlassCard>
            <GlassCard className="p-5">
              <h3 className="mb-1 text-center font-display text-sm font-semibold text-white">En parlak 10 güvenilir aday</h3>
              {top.length > 0 ? (
                <LazyPlot
                  height={340}
                  data={[{ type: 'bar', x: top.map((c) => `#${c.id}`), y: top.map((c) => c.flux ?? 0), customdata: top.map((c) => `(${c.x.toFixed(0)}, ${c.y.toFixed(0)})`), marker: { color: GOLD }, hovertemplate: 'Aday %{x} %{customdata}<br>akı %{y:.4g}<extra></extra>' }]}
                  layout={chartLayout({ xaxis: { title: { text: 'Aday' }, type: 'category' }, yaxis: { title: { text: 'Arka planı çıkarılmış apertür akısı' } }, showlegend: false })}
                />
              ) : (
                <EmptyState title="Grafik çizilemedi" text="Pozitif akılı güvenilir aday yok." />
              )}
            </GlassCard>
          </div>
          <p className="-mt-3 text-xs text-mist">Grafikler güvenilir ve artefakt şüphesi bulunmayan adayları kullanır. Göreli kadir = −2,5·log10(akı / en parlak güvenilir adayın akısı); keyfî sıfır noktalıdır.</p>

          {selectedRow ? (
            <Detail analysis={analysis} method={active} row={selectedRow} />
          ) : (
            <GlassCard className="p-5 text-sm text-mist">Ayrıntıları, yakınlaştırılmış görüntüyü ve apertür/annulus sınırlarını görmek için tablodan bir aday seçin.</GlassCard>
          )}

          <GlassCard className="p-5">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
              <h2 className="flex items-center gap-2 font-display text-base font-semibold text-white"><MethodGlyph method={active} /> Fotometrik tablo <span className="text-sm font-normal text-mist">· {rows.length} aday</span></h2>
              <ActionButton variant="ghost" icon={Download} onClick={exportCsv}>CSV indir</ActionButton>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[760px] text-left text-sm">
                <thead>
                  <tr className="border-b border-white/10 text-xs tracking-wider text-mist uppercase">
                    {COLUMNS.map((c) => (
                      <th key={c.key} className="px-2 py-2 font-medium">
                        <button type="button" className="inline-flex items-center gap-1 hover:text-ink" onClick={() => { setSort((s) => ({ key: c.key, dir: s.key === c.key ? (s.dir === 1 ? -1 : 1) : -1 })); setPage(0) }}>
                          {c.label}
                          {sort.key === c.key && (sort.dir === 1 ? <ArrowUp size={12} /> : <ArrowDown size={12} />)}
                        </button>
                      </th>
                    ))}
                    <th className="px-2 py-2 font-medium">Durum</th>
                  </tr>
                </thead>
                <tbody>
                  {visible.map((c) => {
                    const st = status(c)
                    const isSel = selected?.method === active && selected.id === c.id
                    return (
                      <tr key={c.id} onClick={() => setSelected({ method: active, id: c.id })} className={`cursor-pointer border-b border-white/5 transition-colors hover:bg-white/5 ${isSel ? 'bg-gold/10' : ''}`} style={isSel ? { boxShadow: `inset 3px 0 0 ${METHOD_COLOR[active]}` } : undefined}>
                        <td className="px-2 py-1.5 font-mono">{c.id}</td>
                        <td className="px-2 py-1.5 font-mono">{c.x.toFixed(1)}</td>
                        <td className="px-2 py-1.5 font-mono">{c.y.toFixed(1)}</td>
                        <td className="px-2 py-1.5 font-mono">{num(c.flux, 5)}</td>
                        <td className="px-2 py-1.5 font-mono">{num(c.background, 4)}</td>
                        <td className="px-2 py-1.5 font-mono">{num(c.rel_flux, 4)}</td>
                        <td className="px-2 py-1.5 font-mono">{num(c.rel_mag, 4)}</td>
                        <td className="px-2 py-1.5"><span className={`inline-block rounded-full border px-2 py-0.5 text-xs ${st.cls}`}>{st.text}</span></td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
            <div className="mt-3 flex items-center justify-end gap-3 text-sm text-mist">
              <span>Sayfa {safePage + 1} / {pages}</span>
              <button type="button" aria-label="Önceki sayfa" disabled={safePage === 0} onClick={() => setPage(safePage - 1)} className="grid size-8 place-items-center rounded-lg border border-white/10 hover:border-aqua/60 disabled:opacity-40"><ChevronLeft size={16} /></button>
              <button type="button" aria-label="Sonraki sayfa" disabled={safePage >= pages - 1} onClick={() => setPage(safePage + 1)} className="grid size-8 place-items-center rounded-lg border border-white/10 hover:border-aqua/60 disabled:opacity-40"><ChevronRight size={16} /></button>
            </div>
          </GlassCard>
        </div>
      )}
    </section>
  )
}
