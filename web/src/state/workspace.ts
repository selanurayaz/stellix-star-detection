import { createContext, useContext } from 'react'
import type { AnalysisForm, AnalysisResult, LabForm, LabResult, SourceInfo } from '../lib/types'

export type SourceTab = 'local' | 'upload' | 'synthetic'

export interface Selection {
  method: 'opencv' | 'dao'
  id: number
}

export interface Workspace {
  sourceTab: SourceTab
  setSourceTab: (t: SourceTab) => void
  source: SourceInfo | null
  setSource: (s: SourceInfo | null) => void
  form: AnalysisForm
  setForm: (f: AnalysisForm | ((prev: AnalysisForm) => AnalysisForm)) => void
  analysis: AnalysisResult | null
  analysisBusy: boolean
  analysisError: string | null
  runAnalysis: () => Promise<boolean>
  /** Bumped after every finished analysis so views can replay their reveal animation. */
  analysisToken: number
  selected: Selection | null
  setSelected: (s: Selection | null) => void
  labForm: LabForm
  setLabForm: (f: LabForm | ((prev: LabForm) => LabForm)) => void
  lab: LabResult | null
  labBusy: boolean
  labError: string | null
  runLab: () => Promise<void>
  labToken: number
}

export const WorkspaceContext = createContext<Workspace | null>(null)

/** Shared analysis state: results survive navigation between pages. */
export function useWorkspace(): Workspace {
  const ctx = useContext(WorkspaceContext)
  if (!ctx) throw new Error('useWorkspace must be used inside WorkspaceProvider')
  return ctx
}
