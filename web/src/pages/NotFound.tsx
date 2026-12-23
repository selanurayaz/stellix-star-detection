import { Telescope } from 'lucide-react'
import { GlassCard } from '../components/ui/GlassCard'
import { GradientButton } from '../components/ui/GradientButton'
import { EmptyState } from '../components/ui/Controls'

export function NotFound() {
  return (
    <section className="mx-auto flex min-h-[70vh] max-w-2xl items-center px-6">
      <GlassCard className="w-full">
        <EmptyState icon={Telescope} title="Sayfa bulunamadı" text="Aradığınız sayfa mevcut değil.">
          <GradientButton to="/">Genel Bakış&apos;a dön</GradientButton>
        </EmptyState>
      </GlassCard>
    </section>
  )
}
