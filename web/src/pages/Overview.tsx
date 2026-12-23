import { motion, useReducedMotion } from 'motion/react'
import {
  Aperture,
  FlaskConical,
  Image as ImageIcon,
  Layers,
  ScanSearch,
  Crosshair,
  ChartColumn,
  Telescope,
  Workflow,
} from 'lucide-react'
import { lazy, Suspense } from 'react'
import { Link } from 'react-router-dom'
import { Sun } from '../components/Sun'
import { CountUp } from '../components/ui/CountUp'
import { GlassCard } from '../components/ui/GlassCard'
import { GradientButton } from '../components/ui/GradientButton'
import { Reveal } from '../components/ui/Reveal'
import { Tag } from '../components/ui/Tag'
import { useOverview } from '../hooks/useOverview'
import type { Overview as OverviewData } from '../lib/api'

const ComparisonChart = lazy(() => import('../components/ComparisonChart'))

const MODULES = [
  { to: '/goruntu-analizi', icon: ScanSearch, title: 'Görüntü Analizi', text: 'FITS görüntüsünü ön işle, OpenCV ve DAOStarFinder ile yıldız adaylarını bul.' },
  { to: '/fotometri', icon: Aperture, title: 'Fotometrik Analiz', text: 'Apertür ve annulus ile göreli parlaklık; güvenilirlik bayrakları.' },
  { to: '/sentetik-laboratuvar', icon: FlaskConical, title: 'Sentetik Laboratuvar', text: 'Konum ve akısı bilinen yapay alanlarla TP / FP / FN deneyleri.' },
  { to: '/karsilastirma', icon: ChartColumn, title: 'Algoritma Karşılaştırması', text: 'Precision, Recall, F1, konum, fotometri ve süre sonuçları.' },
]

const STEPS = [
  { icon: ImageIcon, title: 'FITS okuma', text: 'SCI, WHT ve metadata; piksel değerleri korunur.' },
  { icon: Layers, title: 'Geçerli alan', text: 'Sonlu piksel ve WHT > 0 maskesi.' },
  { icon: Workflow, title: 'Ön işleme', text: 'Filtre, arka plan, gürültü ve sigma eşiği.' },
  { icon: Crosshair, title: 'Tespit', text: 'OpenCV veya DAOStarFinder adayları.' },
  { icon: Aperture, title: 'Fotometri', text: 'Orijinal pikseller üzerinde apertür.' },
  { icon: ChartColumn, title: 'Değerlendirme', text: 'Ground truth ile bire bir eşleştirme.' },
]

function Hero() {
  const reduce = useReducedMotion()
  const item = (i: number) => ({
    initial: reduce ? false : { opacity: 0, y: 24 },
    animate: { opacity: 1, y: 0 },
    transition: { duration: 0.8, delay: 0.15 + i * 0.12, ease: [0.16, 1, 0.3, 1] as const },
  })
  return (
    <section className="relative mx-auto grid max-w-7xl items-center gap-6 px-6 pt-10 pb-12 lg:min-h-[min(88vh,780px)] lg:grid-cols-[1.05fr_0.95fr] lg:px-10">
      <div className="relative z-10">
        <motion.p
          {...item(0)}
          className="mb-5 inline-flex items-center gap-2 rounded-full border border-aqua/30 bg-aqua/5 px-3 py-1 text-xs tracking-[0.18em] text-aqua"
        >
          <Telescope size={14} /> COSMIC OBSERVATORY
        </motion.p>
        <motion.h1
          {...item(1)}
          className="text-gradient font-display text-[clamp(3.2rem,9vw,6.6rem)] leading-none font-bold tracking-[0.12em]"
        >
          STELLIX
        </motion.h1>
        <motion.p {...item(2)} className="mt-4 font-display text-2xl font-light text-starlight sm:text-3xl">
          Evrenin ışığını keşfet.
        </motion.p>
        <motion.p {...item(3)} className="mt-6 max-w-xl text-base leading-relaxed text-mist">
          STELLIX, astronomik görüntülerde yıldızları otomatik olarak tespit eden ve parlaklıklarını
          göreli olarak ölçen akademik bir görüntü işleme projesidir. OpenCV ve Photutils
          DAOStarFinder yöntemleri, gerçek Hubble verisi ve ground truth&apos;u bilinen sentetik
          görüntüler üzerinde şeffaf biçimde karşılaştırılır.
        </motion.p>
        <motion.div {...item(4)} className="mt-9 flex flex-wrap gap-4">
          <GradientButton to="/goruntu-analizi">Görüntü Analizi</GradientButton>
          <GradientButton to="/sentetik-laboratuvar" variant="ghost">
            Sentetik Laboratuvar
          </GradientButton>
        </motion.div>
      </div>
      <motion.div
        className="relative mx-auto w-full max-w-[640px] lg:-mr-12"
        initial={reduce ? false : { opacity: 0, scale: 0.85 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 1.4, ease: [0.16, 1, 0.3, 1] }}
      >
        <Sun />
        <div className="absolute inset-x-0 bottom-2 flex justify-center">
          <Tag kind="decor" />
        </div>
      </motion.div>
    </section>
  )
}

function SectionTitle({ eyebrow, title, text }: { eyebrow: string; title: string; text?: string }) {
  return (
    <Reveal className="mb-8">
      <p className="text-xs tracking-[0.22em] text-aqua">{eyebrow}</p>
      <h2 className="mt-2 font-display text-3xl font-semibold text-white">{title}</h2>
      {text && <p className="mt-2 max-w-2xl text-mist">{text}</p>}
    </Reveal>
  )
}

interface Stat {
  label: string
  note: string
  value?: number
  decimals?: number
  suffix?: string
}

function buildStats(data: OverviewData): Stat[] {
  const { dataset, evaluation } = data
  const stats: Stat[] = []
  if (dataset.available && dataset.n_pixels) {
    stats.push({
      label: 'Gerçek M4 görüntüsü',
      value: dataset.n_pixels / 1e6,
      decimals: 2,
      suffix: ' Mpiksel',
      note: `${dataset.width} × ${dataset.height} piksel · ${dataset.instrument}/${dataset.detector} ${dataset.filter ?? ''}`,
    })
    if (dataset.exposure_s) {
      stats.push({ label: 'Toplam pozlama', value: dataset.exposure_s, suffix: ' s', note: 'FITS başlığı EXPTIME' })
    }
  }
  if (evaluation.available && evaluation.n_runs) {
    stats.push({
      label: 'Değerlendirme çalıştırması',
      value: evaluation.n_runs,
      note: `${evaluation.seeds_per_level} seed × 3 gürültü × 2 yöntem (sentetik)`,
    })
    const low = evaluation.levels?.[0]
    if (low) {
      stats.push({
        label: 'OpenCV F1 · düşük gürültü',
        value: low.methods.opencv.f1,
        decimals: 3,
        note: `DAOStarFinder: ${low.methods.dao.f1.toFixed(3).replace('.', ',')} · sentetik ortalama`,
      })
    }
  }
  const real = evaluation.real_candidates
  if (real?.opencv) {
    stats.push({
      label: 'M4 yıldız adayı (kesit)',
      value: real.opencv.candidates_before,
      note: `OpenCV · DAO: ${real.dao?.candidates_before ?? '—'} · doğruluk metriği değildir`,
    })
  }
  return stats
}

/** Balanced rows: 3 per row on wide screens, a trailing pair (or single) shares the last row evenly. */
function statSpan(i: number, n: number): string {
  const rest = n % 3
  const inLast = i >= n - rest
  const wide = inLast && rest === 2 ? 'lg:col-span-3' : inLast && rest === 1 ? 'lg:col-span-6' : 'lg:col-span-2'
  return `${wide} ${n % 2 === 1 && i === n - 1 ? 'sm:col-span-2' : ''}`
}

function Stats({ data }: { data: OverviewData }) {
  const stats = buildStats(data)
  if (stats.length === 0) {
    return <GlassCard className="p-6 text-mist">Gösterilecek kayıtlı istatistik bulunamadı.</GlassCard>
  }
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
      {stats.map((s, i) => (
        <Reveal key={s.label} index={i} className={statSpan(i, stats.length)}>
          <GlassCard interactive className="h-full p-6">
            <p className="text-xs tracking-wider text-mist uppercase">{s.label}</p>
            <p className="mt-3 font-display text-4xl font-semibold text-starlight">
              {s.value !== undefined && <CountUp value={s.value} decimals={s.decimals} suffix={s.suffix} />}
            </p>
            <p className="mt-2 text-sm text-mist">{s.note}</p>
          </GlassCard>
        </Reveal>
      ))}
    </div>
  )
}

function PreviewCard({ kind, title, caption }: { kind: 'real' | 'synthetic'; title: string; caption: string }) {
  return (
    <GlassCard interactive className="overflow-hidden p-4">
      <div className="mb-3 flex items-center justify-between gap-3">
        <h3 className="font-display text-lg font-semibold text-white">{title}</h3>
        <Tag kind={kind} />
      </div>
      <div className="relative aspect-square overflow-hidden rounded-xl bg-black">
        <img
          src={`/api/previews/${kind}`}
          alt={title}
          loading="lazy"
          className="h-full w-full object-contain transition-transform duration-700 hover:scale-[1.03]"
          onError={(e) => {
            e.currentTarget.style.display = 'none'
            e.currentTarget.nextElementSibling?.classList.remove('hidden')
          }}
        />
        <p className="absolute inset-0 hidden items-center justify-center p-6 text-center text-sm text-mist">
          Önizleme yüklenemedi. {kind === 'real' ? 'data/raw/ içinde FITS dosyası bulunmalı (docs/DATASET.md).' : 'API çalışıyor mu?'}
        </p>
      </div>
      <p className="mt-3 text-sm text-mist">{caption}</p>
    </GlassCard>
  )
}

export function Overview() {
  const state = useOverview()
  const data = state.status === 'ready' ? state.data : null
  const ds = data?.dataset
  return (
    <div className="pb-24">
      <Hero />

      <div className="mx-auto max-w-7xl space-y-24 px-6 lg:px-10">
        {state.status === 'error' && (
          <GlassCard className="border-gold/40 p-5 text-sm text-mist">
            <strong className="text-gold">API&apos;ye ulaşılamadı ({state.message}).</strong> Sayısal
            veriler ve önizlemeler için API&apos;yi başlatın:{' '}
            <code>uvicorn stellix.api.main:app --port 8000</code>
          </GlassCard>
        )}

        <section>
          <SectionTitle eyebrow="PROJE İSTATİSTİKLERİ" title="Gerçek çalıştırmalardan sayılar" text="Değerler yerel FITS başlıklarından ve kaydedilmiş deney çıktılarından okunur; hiçbiri örnek veri değildir." />
          {data ? (
            <Stats data={data} />
          ) : (
            <GlassCard className="p-6 text-mist">{state.status === 'loading' ? 'Yükleniyor…' : 'İstatistikler alınamadı.'}</GlassCard>
          )}
        </section>

        <section>
          <SectionTitle eyebrow="MODÜLLER" title="Analiz modülleri" text="Her modül, mevcut Python analiz motorunu kullanır; arayüz algoritma yeniden yazmaz." />
          <div className="grid gap-4 sm:grid-cols-2">
            {MODULES.map((m, i) => (
              <Reveal key={m.to} index={i}>
                <Link to={m.to} className="block no-underline">
                  <GlassCard interactive className="group h-full p-6">
                    <m.icon className="text-aqua transition-transform duration-500 group-hover:scale-110 group-hover:rotate-6" size={28} />
                    <h3 className="mt-4 font-display text-xl font-semibold text-white">{m.title}</h3>
                    <p className="mt-2 text-mist">{m.text}</p>
                    <span className="mt-4 inline-block text-sm text-nebula transition-transform group-hover:translate-x-1">Aç →</span>
                  </GlassCard>
                </Link>
              </Reveal>
            ))}
          </div>
        </section>

        <section>
          <SectionTitle eyebrow="GÖRÜNTÜLER" title="Gerçek ve sentetik veri" text="Görüntüler siyah zeminde, yalnızca gösterim için normalize edilmiştir; bilimsel piksel değerleri değiştirilmez." />
          <div className="grid gap-5 md:grid-cols-2">
            <Reveal>
              <PreviewCard
                kind="real"
                title="Messier 4 · HST/ACS F606W"
                caption={
                  ds?.available
                    ? `${ds.file} · ${ds.telescope} ${ds.instrument}/${ds.detector} · pozlama ${ds.exposure_s} s · önizleme 1/4 çözünürlükte.`
                    : 'Yerel FITS dosyası bulunamadı.'
                }
              />
            </Reveal>
            <Reveal index={1}>
              <PreviewCard
                kind="synthetic"
                title="Sentetik yıldız alanı"
                caption={
                  data
                    ? `${data.synthetic.width} × ${data.synthetic.height}, ${data.synthetic.n_stars} yıldız, Gaussian PSF (FWHM ${data.synthetic.fwhm}), seed ${data.synthetic.seed}. Konum ve akılar bilinir.`
                    : 'Konum ve akıları bilinen yapay görüntü.'
                }
              />
            </Reveal>
          </div>
        </section>

        <section>
          <SectionTitle eyebrow="İŞ AKIŞI" title="Analiz hattı" />
          <div className="relative grid gap-4 sm:grid-cols-2 lg:grid-cols-6">
            <motion.div
              className="absolute top-9 right-8 left-8 hidden h-px origin-left bg-gradient-to-r from-gold via-nebula to-aqua lg:block"
              initial={{ scaleX: 0 }}
              whileInView={{ scaleX: 1 }}
              viewport={{ once: true }}
              transition={{ duration: 1.6, ease: 'easeOut' }}
            />
            {STEPS.map((s, i) => (
              <Reveal key={s.title} index={i}>
                <div className="relative text-center lg:px-1">
                  <div className="glass relative z-10 mx-auto flex h-[72px] w-[72px] items-center justify-center rounded-full">
                    <s.icon className="text-starlight" size={26} />
                  </div>
                  <p className="mt-3 text-[0.65rem] tracking-[0.2em] text-aqua">ADIM {i + 1}</p>
                  <h3 className="mt-1 font-display font-semibold text-white">{s.title}</h3>
                  <p className="mt-1 text-sm text-mist">{s.text}</p>
                </div>
              </Reveal>
            ))}
          </div>
        </section>

        <section>
          <SectionTitle eyebrow="KARŞILAŞTIRMA" title="Algoritma performansı (özet)" text="Sentetik görüntülerde, her gürültü seviyesinde birden çok seed ile ölçülmüş F1-score ortalaması ± standart sapma." />
          <Reveal>
            <GlassCard className="p-6">
              <div className="mb-3 flex items-center justify-between gap-3">
                <Tag kind="synthetic" />
                <Link to="/karsilastirma" className="text-sm text-nebula no-underline hover:text-starlight">
                  Ayrıntılar →
                </Link>
              </div>
              {data?.evaluation.available ? (
                <Suspense fallback={<p className="p-8 text-mist">Grafik yükleniyor…</p>}>
                  <ComparisonChart evaluation={data.evaluation} />
                </Suspense>
              ) : (
                <p className="p-6 text-mist">
                  Kayıtlı deney sonucu bulunamadı. Üretmek için:{' '}
                  <code>{data?.evaluation.command ?? 'python scripts/run_evaluation.py'}</code>
                </p>
              )}
              <p className="mt-3 text-sm text-mist">
                Gerçek M4 görüntüsü için referans katalog olmadığından Precision, Recall veya F1
                hesaplanmaz; yalnızca yıldız adayı sayıları raporlanır.
              </p>
            </GlassCard>
          </Reveal>
        </section>
      </div>
    </div>
  )
}
