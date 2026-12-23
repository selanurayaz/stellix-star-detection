export type Method = 'opencv' | 'dao'

export const METHOD_LABEL: Record<Method, string> = { opencv: 'OpenCV', dao: 'DAOStarFinder' }
/** Brand purple for OpenCV, teal for DAOStarFinder. */
export const METHOD_COLOR: Record<Method, string> = { opencv: '#A78BFA', dao: '#2DD4BF' }
export const METHODS: Method[] = ['opencv', 'dao']

export interface SourceListing {
  local: { id: string; name: string; width: number; height: number; size_mb: number; filter: string | null; target: string | null }[]
  synthetic: { id: string; name: string }
  max_upload_mb: number
}

export interface SourceInfo {
  id: string
  label: string
  kind: 'real' | 'upload' | 'synthetic'
  width: number
  height: number
  dtype: string
  has_weight: boolean
  metadata: { key: string; value: string }[]
  default_fwhm: number
  preview: { stride: number; width: number; height: number }
  default_region: { y0: number; x0: number; size: number }
}

export interface RegionParams {
  mode: 'crop' | 'full'
  size: number
  y0: number
  x0: number
}

export interface AnalysisForm {
  methods: Method[]
  n_sigma: number
  fwhm: number
  gaussian_sigma: number
  box_size: 32 | 64 | 128
  aperture_radius: number
  annulus_inner: number
  annulus_outer: number
  region: RegionParams
}

export interface Candidate {
  id: number
  x: number
  y: number
  flux: number | null
  background: number | null
  peak_pixel: number | null
  rel_flux: number | null
  rel_mag: number | null
  reliable: boolean
  flag_edge: boolean
  flag_invalid: boolean
  flag_saturated: boolean
  flag_bad_background: boolean
  flag_nonpositive_flux: boolean
  artifact_suspect: boolean
}

export interface AnalysisResult {
  id: string
  label: string
  kind: 'real' | 'upload' | 'synthetic'
  origin: { x: number; y: number }
  shape: { width: number; height: number }
  stride: number
  stage_size: { width: number; height: number }
  stages: { key: string; label: string }[]
  timings: Record<string, number>
  noise: number
  n_valid: number
  notes: string[]
  params: {
    n_sigma: number
    fwhm: number
    aperture_radius: number
    annulus: [number, number]
    gaussian_sigma: number
    box_size: number
  }
  tables: Partial<Record<Method, Candidate[]>>
}

export interface LabForm {
  n_stars: number
  size: number
  fwhm: number
  noise_level: 'low' | 'medium' | 'high' | 'custom'
  custom_sigma: number
  seed: number
  n_sigma: number
}

export interface TruthStar {
  id: number
  x: number
  y: number
  flux: number
  peak_amplitude: number
  fwhm: number
}

export type TruthClass = 'tp' | 'fp' | 'other'

export interface LabMethodResult {
  detections: { id: number; x: number; y: number; flux: number | null; rel_mag: number | null; cls: TruthClass }[]
  false_negatives: number[]
  metrics: Record<string, number | null>
  detect_seconds: number
  total_seconds: number
}

export interface LabResult {
  id: string
  size: number
  stride: number
  n_truth: number
  noise_sigma: number
  preprocess_seconds: number
  truth: TruthStar[]
  methods: Partial<Record<Method, LabMethodResult>>
}

export interface ComparisonData {
  available: boolean
  command?: string
  n_runs?: number
  seeds_per_level?: number
  summary?: Record<string, number | string>[]
  runs?: Record<string, number | string>[]
  real_m4?: {
    methods: Record<string, { candidates_before: number; suspect_artifacts: number; candidates_after: number; detect_seconds: number }>
  } | null
}
