import { motion, useReducedMotion } from 'motion/react'
import { Aperture, BarChart3, Database, Filter, Layers, ScanSearch, SlidersHorizontal } from 'lucide-react'

const STEPS = [
  { icon: Database, title: 'FITS okuma', text: 'SCI görüntüsü, WHT ağırlığı ve metadata; piksel değerleri korunur.' },
  { icon: Layers, title: 'Geçerli alan maskesi', text: 'Sonlu SCI pikseli ve WHT > 0.' },
  { icon: Filter, title: 'Filtreleme', text: 'Maskeli Gaussian ve Median yumuşatma.' },
  { icon: SlidersHorizontal, title: 'Arka plan ve eşik', text: 'Kaynak maskeli iki geçişli arka plan, sigma-clipping gürültü, eşikleme.' },
  { icon: ScanSearch, title: 'Yıldız tespiti', text: 'OpenCV (bağlı bileşenler) ve DAOStarFinder.' },
  { icon: Aperture, title: 'Apertür fotometrisi', text: 'Orijinal piksellerde apertür ve annulus arka planı.' },
  { icon: BarChart3, title: 'Değerlendirme', text: 'Sentetik veride bire bir eşleştirme ve metrikler.' },
]

/** Animated pipeline diagram: steps rise in one after another while light travels along the line. */
export function Workflow() {
  const reduce = useReducedMotion()
  return (
    <div className="relative">
      <div className="absolute top-[26px] right-6 left-6 hidden h-px overflow-hidden lg:block" aria-hidden>
        <div className="flow-line h-full w-full" />
      </div>
      <ol className="relative grid gap-5 sm:grid-cols-2 lg:grid-cols-7 lg:gap-3">
        {STEPS.map((s, i) => (
          <motion.li
            key={s.title}
            initial={reduce ? false : { opacity: 0, y: 24 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: '-40px' }}
            transition={{ duration: 0.6, delay: i * 0.12, ease: [0.16, 1, 0.3, 1] }}
            className="flex flex-col items-start lg:items-center lg:text-center"
          >
            <span className="relative grid size-[52px] place-items-center rounded-full border border-aqua/50 bg-night text-aqua shadow-[0_0_24px_-4px_rgba(45,212,191,0.6)]">
              <s.icon size={22} />
              <span className="absolute -top-1.5 -right-1.5 grid size-5 place-items-center rounded-full bg-gold text-[0.65rem] font-bold text-space">{i + 1}</span>
            </span>
            <h3 className="mt-3 font-display text-sm font-semibold text-white">{s.title}</h3>
            <p className="mt-1 text-xs leading-relaxed text-mist">{s.text}</p>
          </motion.li>
        ))}
      </ol>
    </div>
  )
}
