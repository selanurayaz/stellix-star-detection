export interface DatasetInfo {
  available: boolean
  file?: string
  telescope?: string | null
  instrument?: string | null
  detector?: string | null
  filter?: string | null
  target?: string | null
  exposure_s?: number | null
  unit?: string | null
  width?: number
  height?: number
  n_pixels?: number
  pixel_scale_arcsec?: number | null
  size_mb?: number
  error?: string
}

export interface MethodScores {
  precision: number
  recall: number
  f1: number
  f1_std: number
  pos_rmse: number
  detect_ms: number
}

export interface EvaluationInfo {
  available: boolean
  command?: string
  n_runs?: number
  seeds_per_level?: number
  levels?: { level: string; noise_sigma: number; methods: Record<string, MethodScores> }[]
  real_candidates?: Record<
    string,
    { candidates_before: number; suspect_artifacts: number; candidates_after: number }
  > | null
}

export interface Overview {
  dataset: DatasetInfo
  synthetic: { width: number; height: number; n_stars: number; noise_sigma: number; seed: number; fwhm: number }
  evaluation: EvaluationInfo
}

export async function fetchOverview(signal?: AbortSignal): Promise<Overview> {
  const res = await fetch('/api/overview', { signal })
  if (!res.ok) throw new Error(`API ${res.status}`)
  return (await res.json()) as Overview
}
