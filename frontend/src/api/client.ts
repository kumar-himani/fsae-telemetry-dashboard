import type { Alert, Health, SensorHealth, Summary, Temperatures } from './types'

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function getJson<T>(path: string): Promise<T> {
  let response: Response
  try {
    response = await fetch(path)
  } catch {
    throw new ApiError(0, "Couldn't reach the backend. Is it running on port 8000?")
  }

  if (!response.ok) {
    // FastAPI puts error messages in a "detail" field
    const body = await response.json().catch(() => null)
    const detail = typeof body?.detail === 'string' ? body.detail : response.statusText
    throw new ApiError(response.status, `Backend error ${response.status}: ${detail}`)
  }
  return response.json() as Promise<T>
}

export const api = {
  health: () => getJson<Health>('/api/health'),
  summary: () => getJson<Summary>('/api/runs/sample/summary'),
  alerts: () => getJson<Alert[]>('/api/runs/sample/alerts'),
  sensors: () => getJson<SensorHealth[]>('/api/runs/sample/sensors'),
  temperatures: (every = 1) => getJson<Temperatures>(`/api/runs/sample/temperatures?every=${every}`),
}
