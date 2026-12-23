import { Download, FlaskConical, Play } from 'lucide-react'
import { useState } from 'react'
import { ImageViewer } from '../components/ImageViewer'
import { INITIAL_VIEW } from '../lib/view'
import type { Marker, MarkerShape, ViewState } from '../lib/view'
import { MethodGlyph } from '../components/MethodGlyph'
import { ActionButton, EmptyState, ErrorState, NumberField, PageHeader, Select, Slider, Switch } from '../components/ui/Controls'
import { GlassCard } from '../components/ui/GlassCard'
import { Tag } from '../components/ui/Tag'
import { downloadCsv } from '../lib/csv'
import { METHOD_COLOR, METHOD_LABEL, METHODS } from '../lib/types'
import type { LabForm, LabMethodResult, LabResult, Method } from '../lib/types'
import { useWorkspace } from '../state/workspace'

const CLASS_STYLE: Record<'tp' | 'fp' | 'fn', { label: string; shape: MarkerShape; color: string; glyph: string }> = {
  tp: { label: 'TP', shape: 'circle', color: '#34D399', glyph: '○' },
  fp: { label: 'FP', shape: 'cross', color: '#F87171', glyph: '✕' },
  fn: { label: 'FN', shape: 'square', color: '#FFB547', glyph: '□' },
}

const f = (v: number | null | undefined, d = 3) => (v === null || v === undefined ? '—' : v.toLocaleString('tr-TR', { maximumFractionDigits: d }))

function metricsRows(lab: LabResult) {
  return METHODS.filter((m) => lab.methods[m]).map((m) => {
    const r = lab.methods[m] as LabMethodResult
    const x = r.metrics
    return {
      Algoritma: METHOD_LABEL[m],
      TP: x.tp, FP: x.fp, FN: x.fn,
      Precision: x.precision, Recall: x.recall, F1: x.f1,
      'Konum RMSE [px]': x.pos_rmse,
      'Foto. MAE [e-]': x.phot_mae,
      'Göreli akı hatası [%]': x.flux_abs_rel_err_pct_mean,
      'Foto. dışı bırakılan': x.phot_n_excluded,
      'Tespit [ms]': r.detect_seconds * 1000,
      'Ön işleme + tespit [s]': r.total_seconds,
    }
  })
}

function LabForm() {
  const { labForm, setLabForm, runLab, labBusy, labError } = useWorkspace()
  const set = <K extends keyof LabForm>(k: K, v: LabForm[K]) => setLabForm((p) => ({ ...p, [k]: v }))
  return (
    <GlassCard className="space-y-5 p-5">
      <h2 className="flex items-center gap-2 font-display text-base font-semibold text-white"><FlaskConical size={16} className="text-aqua" /> Deney parametreleri</h2>
      <Slider label="Yıldız sayısı" value={labForm.n_stars} min={5} max={500} step={5} onChange={(v) => set('n_stars', v)} />
      <Select label="Görüntü boyutu" value={labForm.size} options={[128, 256, 512, 768, 1024].map((s) => ({ value: s, label: `${s} × ${s} piksel` }))} onChange={(v) => set('size', v)} />
      <Slider label="FWHM" value={labForm.fwhm} min={2} max={6} step={0.1} format={(v) => `${v.toFixed(1)} px`} onChange={(v) => set('fwhm', v)} hint="Yapay yıldızların Gaussian PSF genişliği (yarı-maksimum tam genişlik)." />
      <Select label="Gürültü seviyesi" value={labForm.noise_level} options={[{ value: 'low', label: 'Düşük (σ = 2)' }, { value: 'medium', label: 'Orta (σ = 8)' }, { value: 'high', label: 'Yüksek (σ = 25)' }, { value: 'custom', label: 'Özel' }]} onChange={(v) => set('noise_level', v)} />
      {labForm.noise_level === 'custom' && <Slider label="Özel Gaussian σ" value={labForm.custom_sigma} min={0} max={60} step={0.5} format={(v) => `${v.toFixed(1)} e⁻`} onChange={(v) => set('custom_sigma', v)} hint="Okuma gürültüsünün standart sapması; Poisson foton gürültüsü ayrıca eklenir." />}
      <NumberField label="Random seed" value={labForm.seed} min={0} max={10_000_000} onChange={(v) => set('seed', Math.round(v))} />
      <Slider label="Tespit sigma eşiği" value={labForm.n_sigma} min={2} max={10} step={0.5} format={(v) => `${v.toFixed(1)} σ`} onChange={(v) => set('n_sigma', v)} />
      {labError && <p role="alert" className="rounded-lg border border-gold/40 bg-gold/10 p-3 text-sm text-ink">{labError}</p>}
      <ActionButton onClick={() => void runLab()} busy={labBusy} icon={Play}>{labBusy ? 'Üretiliyor ve analiz ediliyor…' : 'Üret ve algoritmaları çalıştır'}</ActionButton>
    </GlassCard>
  )
}

function Results({ lab }: { lab: LabResult }) {
  const [showTruth, setShowTruth] = useState(false)
  const [view, setView] = useState<ViewState>(INITIAL_VIEW)
  const [showTable, setShowTable] = useState(false)
  const stride = lab.stride
  const side = Math.ceil(lab.size / stride)
  const frame = { ox: 0, oy: 0, stride, width: side, height: side }
  const truthById = new Map(lab.truth.map((t) => [t.id, t]))
  const methods = METHODS.filter((m) => lab.methods[m])
  const layers = [{ key: 'img', url: `/api/lab/${lab.id}/image.png` }]

  const markers = (m: Method): Marker[] => {
    const r = lab.methods[m] as LabMethodResult
    const out: Marker[] = []
    for (const d of r.detections) {
      if (d.cls === 'other') continue
      const s = CLASS_STYLE[d.cls]
      out.push({ key: `${m}:${d.cls}:${d.id}`, x: d.x, y: d.y, shape: s.shape, color: s.color, size: d.cls === 'fp' ? 6 : 8 })
    }
    for (const id of r.false_negatives) {
      const t = truthById.get(id)
      if (t) out.push({ key: `${m}:fn:${id}`, x: t.x, y: t.y, shape: 'square', color: CLASS_STYLE.fn.color, size: 9 })
    }
    if (showTruth) for (const t of lab.truth) out.push({ key: `${m}:truth:${t.id}`, x: t.x, y: t.y, shape: 'plus', color: '#FFF1C2', size: 3 })
    return out
  }

  const rows = metricsRows(lab)
  return (
    <div className="space-y-6">
      <GlassCard className="space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <p className="text-sm text-mist">{lab.n_truth} gerçek yıldız · gürültü σ = {lab.noise_sigma} e⁻ · eşleştirme toleransı 2 piksel (bire bir)</p>
          <Switch label="Gerçek yıldız konumlarını göster" checked={showTruth} onChange={setShowTruth} />
        </div>
        <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm text-ink">
          {(['tp', 'fp', 'fn'] as const).map((c) => (
            <span key={c} className="flex items-center gap-1.5"><span style={{ color: CLASS_STYLE[c].color }} className="text-base leading-none">{CLASS_STYLE[c].glyph}</span> {CLASS_STYLE[c].label}{c === 'tp' ? ' (doğru tespit)' : c === 'fp' ? ' (yanlış alarm)' : ' (kaçırılan yıldız)'}</span>
          ))}
          {showTruth && <span className="flex items-center gap-1.5"><span className="text-starlight">+</span> Gerçek konum</span>}
        </div>
        <div className={`grid gap-3 ${methods.length > 1 ? 'md:grid-cols-2' : ''}`}>
          {methods.map((m) => (
            <div key={m} className="space-y-2">
              <ImageViewer className="aspect-square w-full" layers={layers} activeKey="img" frame={frame} markers={markers(m)} view={view} onViewChange={setView} revealToken={lab.id} label={METHOD_LABEL[m]} />
            </div>
          ))}
        </div>
      </GlassCard>

      <div className="grid gap-3 sm:grid-cols-2">
        {methods.map((m) => {
          const x = (lab.methods[m] as LabMethodResult).metrics
          return (
            <GlassCard key={m} className="p-5" style={{ borderColor: `${METHOD_COLOR[m]}66` }}>
              <h3 className="mb-3 flex items-center gap-2 font-display text-base font-semibold text-white"><MethodGlyph method={m} /> {METHOD_LABEL[m]}</h3>
              <div className="grid grid-cols-4 gap-2">
                {([['Precision', x.precision, 3], ['Recall', x.recall, 3], ['F1', x.f1, 3], ['Konum RMSE', x.pos_rmse, 3]] as const).map(([k, v, d]) => (
                  <div key={k}>
                    <p className="text-[0.7rem] tracking-wider text-mist uppercase">{k}</p>
                    <p className="font-display text-xl font-semibold text-white tabular-nums">{f(v, d)}{k === 'Konum RMSE' && <span className="text-xs text-mist"> px</span>}</p>
                  </div>
                ))}
              </div>
              <p className="mt-3 text-xs text-mist">TP {x.tp} · FP {x.fp} · FN {x.fn} · tespit {((lab.methods[m] as LabMethodResult).detect_seconds * 1000).toFixed(0)} ms</p>
            </GlassCard>
          )
        })}
      </div>

      <GlassCard className="p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h3 className="font-display text-base font-semibold text-white">Metrik tablosu</h3>
          <ActionButton variant="ghost" icon={Download} onClick={() => downloadCsv('stellix_lab_metrics.csv', rows)}>Metrikleri CSV indir</ActionButton>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-left text-sm">
            <thead><tr className="border-b border-white/10 text-xs tracking-wider text-mist uppercase">{Object.keys(rows[0]).map((k) => <th key={k} className="px-2 py-2 font-medium">{k}</th>)}</tr></thead>
            <tbody>{rows.map((r) => <tr key={r.Algoritma} className="border-b border-white/5">{Object.entries(r).map(([k, v]) => <td key={k} className="px-2 py-1.5 font-mono">{typeof v === 'number' ? f(v, 4) : v}</td>)}</tr>)}</tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-mist">Fotometrik hatalar yalnızca eşleşen ve güvenilir ölçümü olan yıldızlar üzerinden hesaplanır; dışarıda kalan sayısı tabloda belirtilir.</p>
      </GlassCard>

      <GlassCard className="p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="font-display text-base font-semibold text-white">Ground truth tablosu <span className="text-sm font-normal text-mist">· {lab.truth.length} yıldız</span></h3>
          <div className="flex gap-2">
            <ActionButton variant="ghost" onClick={() => setShowTable((s) => !s)}>{showTable ? 'Tabloyu gizle' : 'Tabloyu göster'}</ActionButton>
            <ActionButton variant="ghost" icon={Download} onClick={() => downloadCsv('stellix_lab_truth.csv', lab.truth as unknown as Record<string, unknown>[])}>CSV indir</ActionButton>
          </div>
        </div>
        {showTable && (
          <div className="mt-3 max-h-96 overflow-auto">
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 bg-night"><tr className="text-xs tracking-wider text-mist uppercase">{['ID', 'x', 'y', 'Akı', 'Tepe genlik', 'FWHM'].map((h) => <th key={h} className="px-2 py-2 font-medium">{h}</th>)}</tr></thead>
              <tbody>{lab.truth.map((t) => <tr key={t.id} className="border-b border-white/5 font-mono"><td className="px-2 py-1">{t.id}</td><td className="px-2 py-1">{t.x.toFixed(2)}</td><td className="px-2 py-1">{t.y.toFixed(2)}</td><td className="px-2 py-1">{f(t.flux, 1)}</td><td className="px-2 py-1">{f(t.peak_amplitude, 1)}</td><td className="px-2 py-1">{t.fwhm.toFixed(2)}</td></tr>)}</tbody>
            </table>
          </div>
        )}
      </GlassCard>
    </div>
  )
}

export function SyntheticLab() {
  const { lab, labBusy, labError, runLab } = useWorkspace()
  return (
    <section className="mx-auto max-w-[1500px] px-5 py-8 lg:px-8">
      <PageHeader title="Sentetik Laboratuvar" text="Gerçek konum ve akıları bilinen yapay yıldız alanları üretin, iki algoritmayı çalıştırın ve sonuçları ground truth ile karşılaştırın. Hesaplamalar Python motorunda yapılır." tag={<Tag kind="synthetic" />} />
      <div className="grid gap-6 xl:grid-cols-[360px_minmax(0,1fr)]">
        <LabForm />
        <div className="min-w-0">
          {lab ? <Results lab={lab} /> : labError ? <GlassCard><ErrorState message={labError} onRetry={() => void runLab()} /></GlassCard> : (
            <GlassCard className="relative overflow-hidden">
              {labBusy && <div className="scan-overlay" aria-hidden />}
              <EmptyState icon={FlaskConical} title="Henüz deney yok" text="Parametreleri seçip “Üret ve algoritmaları çalıştır” düğmesine basın. Sonuçlar yalnızca gerçek motor çıktısından gelir." />
            </GlassCard>
          )}
        </div>
      </div>
    </section>
  )
}
