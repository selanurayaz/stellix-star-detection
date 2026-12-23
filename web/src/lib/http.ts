/** Error with a user-facing Turkish message (from the API's `detail` when available). */
export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

async function failure(res: Response): Promise<ApiError> {
  let message = `Sunucu hatası (${res.status})`
  try {
    const body = (await res.json()) as { detail?: unknown }
    if (typeof body.detail === 'string') message = body.detail
    else if (Array.isArray(body.detail)) message = 'Geçersiz parametre: ' + body.detail.map((d: { msg?: string }) => d.msg).join('; ')
  } catch {
    /* body was not JSON */
  }
  return new ApiError(message, res.status)
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(url, init)
  } catch (err) {
    if (init?.signal?.aborted) throw err
    throw new ApiError('API sunucusuna ulaşılamıyor. `uvicorn stellix.api.main:app --port 8000` çalışıyor mu?', 0)
  }
  if (!res.ok) throw await failure(res)
  return (await res.json()) as T
}

export const getJson = <T,>(url: string, signal?: AbortSignal) => request<T>(url, { signal })

export const postJson = <T,>(url: string, body: unknown, signal?: AbortSignal) =>
  request<T>(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })

export const postFile = <T,>(url: string, file: File, signal?: AbortSignal) =>
  request<T>(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/octet-stream' },
    body: file,
    signal,
  })
