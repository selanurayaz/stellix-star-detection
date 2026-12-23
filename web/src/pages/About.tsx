import { ExternalLink, GraduationCap } from 'lucide-react'
import { GlassCard } from '../components/ui/GlassCard'
import { PageHeader } from '../components/ui/Controls'
import { Reveal } from '../components/ui/Reveal'
import { Tag } from '../components/ui/Tag'
import { Workflow } from '../components/Workflow'

const TECH: [string, string[]][] = [
  ['Görüntü işleme motoru (Python 3.13)', ['NumPy', 'SciPy', 'Astropy', 'Photutils', 'OpenCV', 'pandas']],
  ['API', ['FastAPI', 'Uvicorn', 'Pydantic']],
  ['Arayüz', ['React 19', 'TypeScript', 'Vite', 'Tailwind CSS', 'Motion', 'Plotly.js', 'Canvas API', 'Lucide']],
  ['Kalite', ['pytest', 'Ruff', 'Vitest', 'ESLint']],
]

function Section({ title, children, index = 0 }: { title: string; children: React.ReactNode; index?: number }) {
  return (
    <Reveal index={index}>
      <GlassCard className="h-full p-6">
        <h2 className="mb-3 font-display text-lg font-semibold text-white">{title}</h2>
        <div className="space-y-3 text-sm leading-relaxed text-mist [&_strong]:text-ink">{children}</div>
      </GlassCard>
    </Reveal>
  )
}

export function About() {
  return (
    <section className="mx-auto max-w-6xl px-5 py-8 lg:px-8">
      <PageHeader title="Proje Hakkında" text="STELLIX, Sayısal Görüntü İşleme dersi kapsamında geliştirilen, astronomik görüntülerde otomatik yıldız tespiti ve göreli fotometrik analiz projesidir." />
      <div className="space-y-6">
        <Reveal>
          <GlassCard className="p-6">
            <h2 className="mb-3 font-display text-lg font-semibold text-white">Amaç ve kapsam</h2>
            <p className="text-sm leading-relaxed text-mist">
              Amaç, astronomik görüntülerde yıldızları otomatik olarak tespit etmek, parlaklıklarını <strong className="text-ink">göreli</strong> olarak ölçmek ve iki
              farklı tespit yaklaşımını (OpenCV ve DAOStarFinder) kontrollü deneylerle karşılaştırmaktır. Kapsam; FITS okuma, ön işleme, tespit, apertür fotometrisi,
              sentetik veri üretimi ve nicel değerlendirmeyi içerir. Kalibre mutlak parlaklık ölçümü ve kataloglama kapsam dışıdır.
            </p>
          </GlassCard>
        </Reveal>

        <Reveal>
          <GlassCard className="p-6">
            <h2 className="mb-6 font-display text-lg font-semibold text-white">Görüntü işleme iş akışı</h2>
            <Workflow />
          </GlassCard>
        </Reveal>

        <div className="grid gap-6 md:grid-cols-2">
          <Section title="Veri kaynağı: NASA/STScI MAST" index={0}>
            <p>
              Gerçek veri, MAST arşivinden (Mikulski Archive for Space Telescopes, STScI) alınan Hubble ACS/WFC F606W filtresiyle çekilmiş Messier 4 görüntüsüdür
              (<code>jbqj01020_drc.fits</code>, Proposal ID 12602). Dosya yaklaşık 215 MB olduğundan Git’e eklenmez; edinme adımları <code>docs/DATASET.md</code> içindedir.
            </p>
            <a href="https://mast.stsci.edu/" target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 text-aqua hover:underline">
              MAST arşivi <ExternalLink size={14} />
            </a>
          </Section>
          <Section title="Gerçek ve sentetik veri ayrımı" index={1}>
            <p><Tag kind="real" /></p>
            <p>Gerçek görüntüde referans katalog bulunmadığından Precision, Recall veya F1-score <strong>hesaplanmaz</strong>; yalnızca yıldız adayı sayıları verilir.</p>
            <p><Tag kind="synthetic" /></p>
            <p>Sentetik görüntülerde konum ve akılar bilinir; kontrollü doğruluk deneyleri yalnızca bunlarla yapılır ve gerçek teleskop verisi olarak sunulmaz.</p>
          </Section>
          <Section title="OpenCV ile tespit" index={0}>
            <p>
              Görüntü Gaussian ile yumuşatılır, arka plan çıkarılır ve gürültünün belirli bir katı (sigma eşiği) üzerindeki pikseller ikili maskeye dönüştürülür.
              Bağlı bileşen analizi bölgeleri bulur; her bölgenin yerel maksimumu ve şekil özellikleri (alan, dairesellik) adayı tanımlar. Yakın tepeler ayrıştırılır.
            </p>
          </Section>
          <Section title="DAOStarFinder ile tespit" index={1}>
            <p>
              Photutils’in DAOStarFinder algoritması, görüntüyü verilen FWHM’e sahip bir Gaussian çekirdekle evrişir ve eşiğin üzerindeki yerel yoğunluk maksimumlarını arar.
              Her aday için keskinlik (sharpness) ve yuvarlaklık (roundness) ölçütleri, yıldız benzeri olmayan tepeleri eler.
            </p>
          </Section>
          <Section title="Apertür fotometrisi" index={0}>
            <p>
              Her aday çevresinde dairesel bir apertürdeki piksel toplamından, bir annulus (halka) içinden kestirilen arka plan çıkarılır. Ölçüm <strong>orijinal</strong> piksellerde
              yapılır. Sonuç, en parlak güvenilir adaya göre göreli akı ve göreli kadir olarak verilir. Kenar, geçersiz piksel, yetersiz arka plan ve sıfır/negatif akı bayraklanır.
            </p>
          </Section>
          <Section title="Deney metodolojisi" index={1}>
            <p>
              3 gürültü seviyesi × 10 random seed × 2 algoritma = 60 çalıştırma. İki algoritma aynı görüntüleri alır; parametreler sonuçlara göre ayarlanmaz.
              Tespitler gerçek konumlarla 2 piksel toleransla <strong>bire bir</strong> eşleştirilir (Hungarian); TP/FP/FN, Precision, Recall, F1, konum RMSE, fotometrik hata ve süre raporlanır.
            </p>
          </Section>
        </div>

        <Reveal>
          <GlassCard className="p-6">
            <h2 className="mb-4 font-display text-lg font-semibold text-white">Kullanılan teknolojiler</h2>
            <div className="space-y-3">
              {TECH.map(([group, items]) => (
                <div key={group} className="flex flex-wrap items-center gap-2">
                  <span className="mr-2 w-52 text-sm text-mist">{group}</span>
                  {items.map((t) => <span key={t} className="rounded-full border border-white/15 bg-white/5 px-3 py-1 text-xs text-ink">{t}</span>)}
                </div>
              ))}
            </div>
          </GlassCard>
        </Reveal>

        <Reveal>
          <GlassCard className="border-gold/30 p-6">
            <h2 className="mb-3 font-display text-lg font-semibold text-white">Sınırlamalar</h2>
            <ul className="list-disc space-y-2 pl-5 text-sm leading-relaxed text-mist">
              <li>Sentetik değerlendirmede yıldızlar yalın Gaussian PSF’tir; artefakt ve kalabalık alan etkileri yoktur, bu yüzden Precision gerçek veriye genellenemez.</li>
              <li>Gerçek görüntüde bleed sütunları, kırınım çizgileri ve parlak yıldız haleleri sahte adaylar üretir; artefakt işareti buluşsaldır ve gerçek yıldızları da işaretleyebilir.</li>
              <li>Fotometri göreli ve kalibrasyonsuzdur; mutlak parlaklık veya luminosity iddiası yoktur.</li>
              <li>Gerçek veri için FWHM ve apertür değerleri varsayımdır, ölçülmemiştir; doyma seviyesi bilinmediğinden doygunluk <strong className="text-ink">değerlendirilemez</strong>.</li>
              <li>Genel Bakış sayfasındaki Güneş ve arka plan yalnızca dekoratif görsellerdir, bilimsel veri değildir.</li>
            </ul>
          </GlassCard>
        </Reveal>

        <Reveal>
          <GlassCard className="flex flex-wrap items-center justify-between gap-4 p-6">
            <div>
              <p className="flex items-center gap-2 text-sm text-mist"><GraduationCap size={16} className="text-aqua" /> Geliştirici</p>
              <p className="font-display text-xl font-semibold text-white">Selanur Ayaz</p>
              <p className="text-xs text-mist">Sayısal Görüntü İşleme dersi projesi</p>
            </div>
            <a href="https://github.com/selanurayaz/stellix-star-detection" target="_blank" rel="noreferrer" className="btn-gradient inline-flex items-center gap-2 rounded-xl px-5 py-3 text-sm no-underline">
              GitHub deposu <ExternalLink size={15} />
            </a>
          </GlassCard>
        </Reveal>
      </div>
    </section>
  )
}
