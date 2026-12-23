import { useEffect, useState } from 'react'
import { fetchOverview } from '../lib/api'
import type { Overview } from '../lib/api'

export type OverviewState =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; data: Overview }

/** Loads the overview payload once; errors are surfaced, never replaced by invented numbers. */
export function useOverview(): OverviewState {
  const [state, setState] = useState<OverviewState>({ status: 'loading' })

  useEffect(() => {
    const controller = new AbortController()
    fetchOverview(controller.signal)
      .then((data) => setState({ status: 'ready', data }))
      .catch((err: unknown) => {
        if (controller.signal.aborted) return
        setState({ status: 'error', message: err instanceof Error ? err.message : 'bilinmeyen hata' })
      })
    return () => controller.abort()
  }, [])

  return state
}
