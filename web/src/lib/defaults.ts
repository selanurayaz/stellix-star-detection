import type { AnalysisForm, LabForm, SourceInfo } from './types'

/** Default aperture radius and annulus for a FWHM (same rule as the Python engine's UI). */
export function defaultApertures(fwhm: number) {
  const r = (v: number) => Math.round(v * 100) / 100
  return { aperture_radius: r(1.5 * fwhm), annulus_inner: r(2.5 * fwhm), annulus_outer: r(4 * fwhm) }
}

export const CROP_SIZES = [250, 500, 1000, 1500, 2000]

export function formForSource(source: SourceInfo | null, previous?: AnalysisForm): AnalysisForm {
  const fwhm = source?.default_fwhm ?? 2.5
  const region = source?.default_region
  const big = source ? Math.max(source.width, source.height) > 1500 : true
  return {
    methods: previous?.methods ?? ['opencv', 'dao'],
    n_sigma: previous?.n_sigma ?? 5,
    fwhm,
    gaussian_sigma: Math.round((fwhm / 2) * 100) / 100,
    box_size: 64,
    ...defaultApertures(fwhm),
    region: {
      mode: big ? 'crop' : 'full',
      size: region?.size ?? 1000,
      y0: region?.y0 ?? 0,
      x0: region?.x0 ?? 0,
    },
  }
}

export const DEFAULT_LAB_FORM: LabForm = {
  n_stars: 100,
  size: 512,
  fwhm: 3,
  noise_level: 'medium',
  custom_sigma: 8,
  seed: 2024,
  n_sigma: 5,
}
