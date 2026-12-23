import { Crosshair, Eye, FileUp, FlaskConical, HardDrive, Layers, Play, RefreshCw, Scan, UploadCloud } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { ImageViewer } from '../components/ImageViewer'
import { INITIAL_VIEW } from '../lib/view'
import type { Marker, ViewState } from '../lib/view'
import { MethodGlyph } from '../components/MethodGlyph'
import { GlassCard } from '../components/ui/GlassCard'
import { ActionButton, Chip, EmptyState, ErrorState, LoadingState, NumberField, PageHeader, Segmented, Select, Slider, Switch } from '../components/ui/Controls'
import { Tag } from '../components/ui/Tag'
import { CROP_SIZES, defaultApertures } from '../lib/defaults'
import { getJson, postFile } from '../lib/http'
import { METHOD_COLOR, METHOD_LABEL, METHODS } from '../lib/types'
import type { AnalysisResult, Candidate, Method, SourceInfo, SourceListing } from '../lib/types'
import { useWorkspace } from '../state/workspace'
import type { SourceTab } from '../state/workspace'

type SuspectMode = 'all' | 'hide' | 'only'

const fmtInt = new Intl.NumberFormat('tr-TR')

function SourcePicker() {
  const { sourceTab, setSourceTab, source, setSource } = useWorkspace()
  const [listing, setListing] = useState<SourceListing | null>(null)
  const [listError, setListError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)

  const load = useCallback(
    async (id: string) => {
      setBusy(true)
      setError(null)
      try {
        setSource(await getJson<SourceInfo>(`/api/sources/${encodeURIComponent(id)}`))
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Kaynak yüklenemedi')
      } finally {
        setBusy(false)
      }
    },
    [setSource],
  )

  const current = useRef({ sourceTab, source, load })
  useLayoutEffect(() => {
    current.current = { sourceTab, source, load }
  })

  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    getJson<SourceListing>('/api/sources', controller.signal)
      .then((l) => {
        setListing(l)
        const now = current.current
        // A single local file is opened right away so the preview is ready.
        if (now.sourceTab === 'local' && !now.source && l.local.length === 1) void now.load(l.local[0].id)
      })
      .catch((e: unknown) => {
        if (!controller.signal.aborted) setListError(e instanceof Error ? e.message : 'Kaynaklar alınamadı')
      })
    return () => controller.abort()
  }, [attempt])
  const loadListing = () => {
    setListError(null)
    setAttempt((n) => n + 1)
  }

  const upload = async (file: File) => {
    const limit = listing?.max_upload_mb ?? 400
    if (!/\.(fits?|fts)$/i.test(file.name)) return setError('Yalnızca .fits, .fit veya .fts dosyaları kabul edilir.')
    if (file.size > limit * 1024 * 1024) return setError(`Dosya ${limit} MB sınırını aşıyor.`)
    setBusy(true)
    setError(null)
    try {
      setSource(await postFile<SourceInfo>(`/api/upload?filename=${encodeURIComponent(file.name)}`, file))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Yükleme başarısız')
    } finally {
      setBusy(false)
    }
  }

  const choose = (tab: SourceTab) => {
    setSourceTab(tab)
    setError(null)
    const belongs = source && (tab === 'local' ? source.id.startsWith('local:') : tab === 'synthetic' ? source.id === 'synthetic-demo' : source.kind === 'upload')
    if (!belongs) setSource(null) // never keep analysing an image from another tab
    if (tab === 'synthetic' && source?.id !== 'synthetic-demo') void load('synthetic-demo')
    if (tab === 'local' && listing?.local.length === 1 && source?.id !== listing.local[0].id) void load(listing.local[0].id)
  }

  return (
    <GlassCard className="p-5">
      <h2 className="mb-3 flex items-center gap-2 font-display text-base font-semibold text-white">
        <Layers size={16} className="text-aqua" /> Veri kaynağı
      </h2>
      <Segmented
        name="source"
        ariaLabel="Veri kaynağı"
        value={sourceTab}
        onChange={choose}
        options={[
          { value: 'local', label: 'Yerel M4', icon: HardDrive },
          { value: 'upload', label: 'FITS yükle', icon: FileUp },
          { value: 'synthetic', label: 'Sentetik', icon: FlaskConical },
        ]}
      />
      <div className="mt-4">
        {listError && <ErrorState message={listError} onRetry={loadListing} />}
        {!listError && !listing && <LoadingState text="Kaynaklar aranıyor…" />}
        {listing && sourceTab === 'local' &&
          (listing.local.length === 0 ? (
            <EmptyState icon={HardDrive} title="Yerel FITS dosyası yok" text="data/raw/ içinde dosya bulunamadı. Edinme adımları docs/DATASET.md içinde; sentetik demoyu veya dosya yüklemeyi kullanabilirsiniz." />
          ) : (
            <Select
              label="Dosya"
              value={source && listing.local.some((f) => f.id === source.id) ? source.id : ''}
              options={[
                ...(source && listing.local.some((f) => f.id === source.id) ? [] : [{ value: '', label: 'Bir dosya seçin…' }]),
                ...listing.local.map((f) => ({ value: f.id, label: `${f.name} · ${f.width}×${f.height} · ${f.size_mb} MB` })),
              ]}
              onChange={(id) => id && void load(id)}
            />
          ))}
        {listing && sourceTab === 'synthetic' && (
          <p className="text-sm text-mist">Bilinen yıldız konumlarına sahip kontrollü demo görüntü (512×512). Gerçek teleskop verisi değildir.</p>
        )}
        {listing && sourceTab === 'upload' && (
          <div
            onDragOver={(e) => {
              e.preventDefault()
              setDragging(true)
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault()
              setDragging(false)
              const f = e.dataTransfer.files[0]
              if (f) void upload(f)
            }}
            className={`rounded-xl border border-dashed p-5 text-center transition ${dragging ? 'border-aqua bg-aqua/10' : 'border-white/20'}`}
          >
            <UploadCloud className="mx-auto mb-2 text-aqua" size={26} />
            <p className="text-sm text-ink">FITS dosyasını sürükleyin veya seçin</p>
            <p className="mt-1 text-xs text-mist">.fits · .fit · .fts · en fazla {listing.max_upload_mb} MB · yükleme sunucuda doğrulanır</p>
            <input ref={fileInput} type="file" accept=".fits,.fit,.fts" className="sr-only" aria-label="FITS dosyası seç" onChange={(e) => e.target.files?.[0] && void upload(e.target.files[0])} />
            <div className="mt-3">
              <ActionButton variant="ghost" icon={FileUp} onClick={() => fileInput.current?.click()} busy={busy}>
                Dosya seç
              </ActionButton>
            </div>
          </div>
        )}
        {busy && sourceTab !== 'upload' && <LoadingState text="FITS dosyası okunuyor…" />}
        {busy && sourceTab === 'upload' && <LoadingState text="Dosya yükleniyor ve doğrulanıyor…" />}
        {error && <ErrorState message={error} onRetry={sourceTab === 'synthetic' ? () => void load('synthetic-demo') : undefined} />}
      </div>
    </GlassCard>
  )
}

function ParamsPanel({ onRun }: { onRun: () => void }) {
  const { source, form, setForm, analysisBusy, analysisError } = useWorkspace()
  const maxSize = source ? Math.min(source.width, source.height) : 2000
  const size = Math.min(form.region.size, maxSize)
  const toggleMethod = (m: Method) =>
    setForm((f) => {
      const has = f.methods.includes(m)
      const methods = has ? f.methods.filter((x) => x !== m) : [...f.methods, m]
      return { ...f, methods: METHODS.filter((x) => methods.includes(x)) }
    })
  const setRegion = (patch: Partial<typeof form.region>) => setForm((f) => ({ ...f, region: { ...f.region, ...patch } }))
  const annulusOk = form.annulus_inner > form.aperture_radius && form.annulus_outer > form.annulus_inner
  const problem = !source ? 'Önce bir veri kaynağı seçin.' : form.methods.length === 0 ? 'En az bir algoritma seçin.' : !annulusOk ? 'Annulus apertürün dışında olmalı (iç > apertür, dış > iç).' : null
  const sizeOptions = [...new Set([...CROP_SIZES.filter((s) => s <= maxSize), size])].sort((a, b) => a - b)

  return (
    <GlassCard className="space-y-5 p-5">
      <h2 className="flex items-center gap-2 font-display text-base font-semibold text-white">
        <Crosshair size={16} className="text-aqua" /> Analiz parametreleri
      </h2>
      <div>
        <p className="mb-2 text-sm text-ink">Algoritmalar</p>
        <div className="flex flex-wrap gap-2">
          {METHODS.map((m) => (
            <Chip key={m} active={form.methods.includes(m)} color={METHOD_COLOR[m]} onClick={() => toggleMethod(m)}>
              <MethodGlyph method={m} /> {METHOD_LABEL[m]}
            </Chip>
          ))}
        </div>
      </div>
      <Slider label="Sigma eşiği" value={form.n_sigma} min={2} max={10} step={0.5} format={(v) => `${v.toFixed(1)} σ`} onChange={(v) => setForm((f) => ({ ...f, n_sigma: v }))} hint="Arka plan gürültüsünün kaç katı üzerindeki pikseller yıldız adayı sayılır." />
      <Slider
        label="FWHM"
        value={form.fwhm}
        min={1.5}
        max={8}
        step={0.1}
        format={(v) => `${v.toFixed(1)} px`}
        onChange={(v) => setForm((f) => ({ ...f, fwhm: v, gaussian_sigma: Math.round((v / 2) * 100) / 100, ...defaultApertures(v) }))}
        hint="Yıldız profilinin yarı-maksimum genişliği. Değiştirmek Gaussian σ ve apertür yarıçaplarını varsayılana çeker."
      />
      <div className="space-y-3">
        <p className="text-sm text-ink">Bölge</p>
        <Segmented name="region" ariaLabel="Bölge" value={form.region.mode} onChange={(mode) => setRegion({ mode })} options={[{ value: 'crop', label: 'Kesit' }, { value: 'full', label: 'Tam görüntü' }]} />
        {form.region.mode === 'crop' ? (
          <div className="grid grid-cols-3 gap-3">
            <Select label="Boyut" value={size} options={sizeOptions.map((s) => ({ value: s, label: `${s} px` }))} onChange={(v) => setRegion({ size: v })} />
            <NumberField label="Başlangıç y" value={form.region.y0} min={0} max={Math.max((source?.height ?? 1) - size, 0)} onChange={(v) => setRegion({ y0: v })} />
            <NumberField label="Başlangıç x" value={form.region.x0} min={0} max={Math.max((source?.width ?? 1) - size, 0)} onChange={(v) => setRegion({ x0: v })} />
          </div>
        ) : (
          source && source.width * source.height > 4_000_000 && (
            <p className="rounded-lg border border-gold/40 bg-gold/10 p-3 text-xs text-ink">Tam görüntü analizi çok bellek ve zaman gerektirir; mümkünse kesit kullanın. Median önizlemesi büyük görüntüde atlanır.</p>
          )
        )}
      </div>
      <details className="group rounded-xl border border-white/10 p-3">
        <summary className="cursor-pointer text-sm text-ink select-none">Gelişmiş: ön işleme ve fotometri</summary>
        <div className="mt-4 space-y-4">
          <Slider label="Gaussian σ" value={form.gaussian_sigma} min={0.5} max={4} step={0.05} format={(v) => `${v.toFixed(2)} px`} onChange={(v) => setForm((f) => ({ ...f, gaussian_sigma: v }))} />
          <Select label="Arka plan kutusu" value={form.box_size} options={[32, 64, 128].map((b) => ({ value: b, label: `${b} px` }))} onChange={(v) => setForm((f) => ({ ...f, box_size: v as 32 | 64 | 128 }))} />
          <div className="grid grid-cols-3 gap-3">
            <NumberField label="Apertür" value={form.aperture_radius} min={1} max={30} step={0.25} onChange={(v) => setForm((f) => ({ ...f, aperture_radius: v }))} />
            <NumberField label="Annulus iç" value={form.annulus_inner} min={2} max={40} step={0.25} onChange={(v) => setForm((f) => ({ ...f, annulus_inner: v }))} />
            <NumberField label="Annulus dış" value={form.annulus_outer} min={3} max={60} step={0.25} onChange={(v) => setForm((f) => ({ ...f, annulus_outer: v }))} />
          </div>
        </div>
      </details>
      {(problem || analysisError) && <p role="alert" className="rounded-lg border border-gold/40 bg-gold/10 p-3 text-sm text-ink">{problem ?? analysisError}</p>}
      {source && <p className="text-xs text-mist">Analiz edilecek görüntü: <span className="text-ink">{source.label}</span></p>}
      <ActionButton onClick={onRun} busy={analysisBusy} disabled={problem !== null} icon={Play}>
        {analysisBusy ? 'Analiz çalışıyor…' : 'Analizi başlat'}
      </ActionButton>
    </GlassCard>
  )
}

function markersFor(analysis: AnalysisResult, method: Method, mode: SuspectMode): Marker[] {
  const rows = analysis.tables[method] ?? []
  const shape = method === 'opencv' ? 'circle' : 'diamond'
  return rows
    .filter((c: Candidate) => (mode === 'all' ? true : mode === 'hide' ? !c.artifact_suspect : c.artifact_suspect))
    .map((c) => ({ key: `${method}:${c.id}`, x: c.x, y: c.y, shape, color: METHOD_COLOR[method], suspect: c.artifact_suspect }))
}

export function ImageAnalysis() {
  const ws = useWorkspace()
  const { source, form, analysis, analysisBusy, selected, setSelected } = ws
  const [modeState, setMode] = useState<'select' | 'result'>(analysis ? 'result' : 'select')
  const mode = analysis ? modeState : 'select'
  const [views, setViews] = useState<Record<'select' | 'result', ViewState>>({ select: INITIAL_VIEW, result: INITIAL_VIEW })
  const [stage, setStage] = useState('original')
  const [shown, setShown] = useState<Record<Method, boolean>>({ opencv: true, dao: true })
  const [suspectMode, setSuspectMode] = useState<SuspectMode>('all')
  const [sideBySide, setSideBySide] = useState(false)

  const run = async () => {
    if (await ws.runAnalysis()) setMode('result')
  }

  const view = views[mode]
  const setView = (v: ViewState) => setViews((s) => ({ ...s, [mode]: v }))
  const resultMethods = useMemo(() => METHODS.filter((m) => analysis?.tables[m]), [analysis])
  const canSplit = resultMethods.length === 2

  const selectKey = selected ? `${selected.method}:${selected.id}` : null
  const onSelect = (key: string | null) => {
    if (!key) return setSelected(null)
    const [method, id] = key.split(':')
    setSelected({ method: method as Method, id: Number(id) })
  }

  const selectedRow = selected ? analysis?.tables[selected.method]?.find((c) => c.id === selected.id) : undefined

  let viewers: React.ReactNode
  if (mode === 'result' && analysis) {
    const frame = { ox: analysis.origin.x, oy: analysis.origin.y, stride: analysis.stride, width: analysis.stage_size.width, height: analysis.stage_size.height }
    const layers = analysis.stages.map((s) => ({ key: s.key, url: `/api/analysis/${analysis.id}/stages/${s.key}.png` }))
    const common = { layers, activeKey: stage, frame, view, onViewChange: setView, scanning: analysisBusy, revealToken: `${analysis.id}`, selectedKey: selectKey, onSelect, className: 'h-full w-full' }
    viewers =
      sideBySide && canSplit ? (
        <div className="grid h-full gap-3 md:grid-cols-2">
          {resultMethods.map((m) => (
            <ImageViewer key={m} {...common} markers={markersFor(analysis, m, suspectMode)} label={METHOD_LABEL[m]} />
          ))}
        </div>
      ) : (
        <ImageViewer {...common} markers={resultMethods.filter((m) => shown[m]).flatMap((m) => markersFor(analysis, m, suspectMode))} label={`${analysis.label} · ${stage === 'original' ? 'Orijinal' : analysis.stages.find((s) => s.key === stage)?.label}`} />
      )
  } else if (source) {
    const frame = { ox: 0, oy: 0, stride: source.preview.stride, width: source.preview.width, height: source.preview.height }
    const size = Math.min(form.region.size, source.width, source.height)
    viewers = (
      <ImageViewer
        className="h-full w-full"
        layers={[{ key: 'preview', url: `/api/sources/${encodeURIComponent(source.id)}/preview.png` }]}
        activeKey="preview"
        frame={frame}
        view={view}
        onViewChange={setView}
        scanning={analysisBusy}
        label={`${source.label} · kesit seçimi`}
        roi={form.region.mode === 'crop' ? { x0: form.region.x0, y0: form.region.y0, size, width: source.width, height: source.height, onChange: (x0, y0) => ws.setForm((f) => ({ ...f, region: { ...f.region, x0, y0 } })) } : undefined}
      />
    )
  } else {
    viewers = <EmptyState icon={Scan} title="Görüntü seçilmedi" text="Sağdan bir veri kaynağı seçin: yerel M4, yüklenen FITS veya sentetik demo." />
  }

  return (
    <section className="mx-auto max-w-[1500px] px-5 py-8 lg:px-8">
      <PageHeader
        title="Görüntü Analizi"
        text="FITS görüntüsünü seçin, analiz edilecek kesiti işaretleyin, parametreleri ayarlayın ve gerçek motor çıktısını inceleyin. Görüntüler yalnızca gösterim kopyalarıdır; ölçümler orijinal piksellerle yapılır."
        tag={source && <Tag kind={source.kind === 'synthetic' ? 'synthetic' : 'real'} />}
      />
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_400px]">
        <div className="min-w-0 space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <Segmented
              name="mode"
              ariaLabel="Görünüm"
              value={mode}
              onChange={setMode}
              options={[
                { value: 'select', label: 'Kesit seçimi', icon: Scan },
                ...(analysis ? [{ value: 'result' as const, label: 'Sonuç', icon: Eye }] : []),
              ]}
            />
            {mode === 'result' && analysis && (
              <>
                <Segmented name="stage" ariaLabel="Aşama" value={stage} onChange={setStage} options={analysis.stages.map((s) => ({ value: s.key, label: s.label }))} />
              </>
            )}
          </div>
          <div className="h-[64vh] min-h-[420px]">{viewers}</div>
          {mode === 'select' && source && (
            <p className="text-xs text-mist">Turkuaz çerçeveyi sürükleyerek analiz edilecek kesiti taşıyın; tekerlek ile yakınlaştırın, sürükleyerek kaydırın. Konum tam çerçeve piksel koordinatıdır.</p>
          )}
          {mode === 'result' && analysis && (
            <GlassCard className="space-y-4 p-5">
              <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
                {resultMethods.map((m) => (
                  <Chip key={m} active={shown[m] && !sideBySide} color={METHOD_COLOR[m]} onClick={() => setShown((s) => ({ ...s, [m]: !s[m] }))}>
                    <MethodGlyph method={m} /> {METHOD_LABEL[m]}
                  </Chip>
                ))}
                <Segmented name="suspect" ariaLabel="Şüpheli artefaktlar" value={suspectMode} onChange={setSuspectMode} options={[{ value: 'all', label: 'Hepsi' }, { value: 'hide', label: 'Şüphelileri gizle' }, { value: 'only', label: 'Yalnızca şüpheliler' }]} />
                {canSplit && <Switch label="Yan yana karşılaştır" checked={sideBySide} onChange={setSideBySide} />}
              </div>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {resultMethods.map((m) => {
                  const rows = analysis.tables[m] ?? []
                  return (
                    <div key={m} className="rounded-xl border border-white/10 bg-space/40 p-3.5" style={{ borderColor: `${METHOD_COLOR[m]}55` }}>
                      <p className="flex items-center gap-1.5 text-xs tracking-wider text-mist uppercase"><MethodGlyph method={m} /> {METHOD_LABEL[m]} adayları</p>
                      <p className="mt-1 font-display text-2xl font-semibold text-white tabular-nums">{fmtInt.format(rows.length)}</p>
                      <p className="text-xs text-mist">{(analysis.timings[m] * 1000).toFixed(0)} ms tespit · {rows.filter((c) => c.artifact_suspect).length} şüpheli</p>
                    </div>
                  )
                })}
                <div className="rounded-xl border border-white/10 bg-space/40 p-3.5">
                  <p className="text-xs tracking-wider text-mist uppercase">Ön işleme süresi</p>
                  <p className="mt-1 font-display text-2xl font-semibold text-white tabular-nums">{analysis.timings.preprocess.toFixed(2)} s</p>
                  <p className="text-xs text-mist">gerçek çalışma süresi</p>
                </div>
                <div className="rounded-xl border border-white/10 bg-space/40 p-3.5">
                  <p className="text-xs tracking-wider text-mist uppercase">Gürültü σ</p>
                  <p className="mt-1 font-display text-2xl font-semibold text-white tabular-nums">{analysis.noise.toPrecision(4)}</p>
                  <p className="text-xs text-mist">{fmtInt.format(analysis.n_valid)} geçerli piksel</p>
                </div>
              </div>
              <p className="text-xs text-mist">
                Sayılar yıldız <strong>adaylarıdır</strong>; referans katalog olmadığı için doğruluk ölçüsü değildir. Kesik halkalı adaylar şüpheli artefakttır (bleed, kırınım, hale) — buluşsal bir işarettir, gerçek yıldızları da içerebilir.
                Bölge başlangıcı (satır, sütun) = ({analysis.origin.y}, {analysis.origin.x}) · {analysis.shape.width}×{analysis.shape.height} px.
              </p>
              {analysis.notes.map((n) => <p key={n} className="rounded-lg border border-gold/40 bg-gold/10 p-3 text-sm text-ink">{n}</p>)}
              {selectedRow && selected && (
                <div className="flex flex-wrap items-center gap-x-6 gap-y-2 rounded-xl border border-gold/40 bg-gold/5 p-3.5 text-sm">
                  <span className="flex items-center gap-1.5 text-white"><MethodGlyph method={selected.method} /> Aday #{selectedRow.id}</span>
                  <span className="font-mono text-ink">x {selectedRow.x.toFixed(1)} · y {selectedRow.y.toFixed(1)}</span>
                  <span className="text-mist">akı {selectedRow.flux?.toPrecision(5) ?? '—'}</span>
                  <span className="text-mist">{selectedRow.artifact_suspect ? 'şüpheli artefakt' : selectedRow.reliable ? 'güvenilir ölçüm' : 'bayraklı ölçüm'}</span>
                  <Link to="/fotometri" className="ml-auto text-aqua hover:underline">Fotometrik ayrıntı →</Link>
                </div>
              )}
            </GlassCard>
          )}
          {source && source.metadata.length > 0 && (
            <GlassCard className="p-5">
              <details>
                <summary className="cursor-pointer font-display text-base font-semibold text-white select-none">Metadata ({source.metadata.length} alan)</summary>
                <dl className="mt-3 grid gap-x-6 gap-y-1.5 text-sm sm:grid-cols-2">
                  {source.metadata.map((m) => (
                    <div key={m.key} className="flex justify-between gap-3 border-b border-white/5 py-1">
                      <dt className="text-mist">{m.key}</dt>
                      <dd className="text-right text-ink">{m.value}</dd>
                    </div>
                  ))}
                </dl>
              </details>
            </GlassCard>
          )}
          {source && (
            <p className="text-xs text-mist">
              {source.label} · {source.width} × {source.height} piksel · {source.dtype} · {source.has_weight ? 'WHT mevcut' : 'WHT yok (yalnızca sonlu piksel maskesi)'}
            </p>
          )}
        </div>
        <div className="space-y-4">
          <SourcePicker />
          <ParamsPanel onRun={() => void run()} />
          {analysis && (
            <p className="flex items-center gap-2 text-xs text-mist">
              <RefreshCw size={12} /> Sonuçlar sayfalar arasında korunur; Fotometrik Analiz bu sonucu kullanır.
            </p>
          )}
        </div>
      </div>
    </section>
  )
}
