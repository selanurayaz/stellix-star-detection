interface Props {
  kind: 'real' | 'synthetic' | 'decor'
}

const STYLES = {
  real: { cls: 'border-cosmic/50 text-cosmic', text: 'GERÇEK VERİ · MAST HST/ACS' },
  synthetic: { cls: 'border-nebula/50 text-nebula', text: 'SENTETİK VERİ · teleskop verisi değildir' },
  decor: { cls: 'border-gold/40 text-gold', text: 'DEKORATİF GÖRSEL · bilimsel veri değildir' },
} as const

/** Badge that keeps real data, synthetic data and illustrations clearly apart. */
export function Tag({ kind }: Props) {
  const s = STYLES[kind]
  return (
    <span
      className={`inline-block rounded-full border px-2.5 py-0.5 text-[0.68rem] font-medium tracking-[0.12em] ${s.cls}`}
    >
      {s.text}
    </span>
  )
}
