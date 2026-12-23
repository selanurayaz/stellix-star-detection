import { Aperture, ChartColumn, FlaskConical, Info, Orbit, ScanSearch } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

export interface NavItem {
  path: string
  label: string
  icon: LucideIcon
  blurb: string
}

export const NAV_ITEMS: NavItem[] = [
  { path: '/', label: 'Genel Bakış', icon: Orbit, blurb: 'Proje ve bulguların özeti' },
  {
    path: '/goruntu-analizi',
    label: 'Görüntü Analizi',
    icon: ScanSearch,
    blurb: 'FITS yükle, ön işle, yıldız adaylarını tespit et',
  },
  {
    path: '/fotometri',
    label: 'Fotometrik Analiz',
    icon: Aperture,
    blurb: 'Apertür fotometrisi, göreli parlaklık ve bayraklar',
  },
  {
    path: '/sentetik-laboratuvar',
    label: 'Sentetik Laboratuvar',
    icon: FlaskConical,
    blurb: 'Bilinen yıldızlarla kontrollü deneyler',
  },
  {
    path: '/karsilastirma',
    label: 'Algoritma Karşılaştırması',
    icon: ChartColumn,
    blurb: 'OpenCV ve DAOStarFinder performansı',
  },
  { path: '/hakkinda', label: 'Proje Hakkında', icon: Info, blurb: 'Yöntemler, veri ve sınırlamalar' },
]
