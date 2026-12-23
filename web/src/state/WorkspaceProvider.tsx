import { useCallback, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { DEFAULT_LAB_FORM, formForSource } from '../lib/defaults'
import { postJson } from '../lib/http'
import type { AnalysisForm, AnalysisResult, LabForm, LabResult, SourceInfo } from '../lib/types'
import { WorkspaceContext } from './workspace'
import type { Selection, SourceTab } from './workspace'

const message = (err: unknown) => (err instanceof Error ? err.message : 'Bilinmeyen hata')

export function WorkspaceProvider({ children }: { children: ReactNode }) {
  const [sourceTab, setSourceTab] = useState<SourceTab>('local')
  const [source, setSourceState] = useState<SourceInfo | null>(null)
  const [form, setForm] = useState<AnalysisForm>(() => formForSource(null))
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null)
  const [analysisBusy, setAnalysisBusy] = useState(false)
  const [analysisError, setAnalysisError] = useState<string | null>(null)
  const [analysisToken, setAnalysisToken] = useState(0)
  const [selected, setSelected] = useState<Selection | null>(null)
  const [labForm, setLabForm] = useState<LabForm>(DEFAULT_LAB_FORM)
  const [lab, setLab] = useState<LabResult | null>(null)
  const [labBusy, setLabBusy] = useState(false)
  const [labError, setLabError] = useState<string | null>(null)
  const [labToken, setLabToken] = useState(0)

  // Id of the source the user currently has selected; results of any other source are discarded.
  const sourceId = useRef<string | null>(null)

  const setSource = useCallback((s: SourceInfo | null) => {
    if ((s?.id ?? null) !== sourceId.current) {
      // A different image: the old analysis, selection and region no longer apply.
      sourceId.current = s?.id ?? null
      setAnalysis(null)
      setSelected(null)
      setAnalysisError(null)
      if (s) setForm((prev) => formForSource(s, prev))
    }
    setSourceState(s)
  }, [])

  const runAnalysis = useCallback(async () => {
    if (!source) return false
    let ok = false
    setAnalysisBusy(true)
    setAnalysisError(null)
    try {
      const result = await postJson<AnalysisResult>('/api/analysis', { source_id: source.id, ...form })
      if (sourceId.current !== source.id) return false // the user switched images meanwhile
      setAnalysis(result)
      setSelected(null)
      setAnalysisToken((t) => t + 1)
      ok = true
    } catch (err) {
      setAnalysisError(message(err))
    } finally {
      setAnalysisBusy(false)
    }
    return ok
  }, [source, form])

  const runLab = useCallback(async () => {
    setLabBusy(true)
    setLabError(null)
    try {
      setLab(await postJson<LabResult>('/api/lab', labForm))
      setLabToken((t) => t + 1)
    } catch (err) {
      setLabError(message(err))
    } finally {
      setLabBusy(false)
    }
  }, [labForm])

  const value = useMemo(
    () => ({
      sourceTab, setSourceTab, source, setSource, form, setForm, analysis, analysisBusy, analysisError,
      runAnalysis, analysisToken, selected, setSelected, labForm, setLabForm, lab, labBusy, labError, runLab, labToken,
    }),
    [sourceTab, source, setSource, form, analysis, analysisBusy, analysisError, runAnalysis, analysisToken, selected, labForm, lab, labBusy, labError, runLab, labToken],
  )
  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>
}
