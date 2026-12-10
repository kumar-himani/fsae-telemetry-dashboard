import type { Analysis, Health } from './types'

export class ApiError extends Error {
  readonly status: number
  readonly problems: string[]

  constructor(status: number, message: string, problems: string[] = []) {
    super(message)
    this.status = status
    this.problems = problems
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(path, init)
  } catch {
    throw new ApiError(0, "Couldn't reach the backend. Is it running on port 8000?")
  }

  if (!response.ok) {
    // FastAPI puts error details in a "detail" field. For bad uploads it's
    // { message, problems: [...] }; otherwise it's usually a string.
    const body = await response.json().catch(() => null)
    const detail = body?.detail
    if (detail && typeof detail === 'object' && Array.isArray(detail.problems)) {
      throw new ApiError(response.status, String(detail.message), detail.problems.map(String))
    }
    const message = typeof detail === 'string' ? detail : response.statusText
    throw new ApiError(response.status, `Backend error ${response.status}: ${message}`)
  }
  return response.json() as Promise<T>
}

export const SAMPLE_CSV_URL = '/api/runs/sample/csv'

export const api = {
  health: () => request<Health>('/api/health'),
  sampleAnalysis: () => request<Analysis>('/api/runs/sample/analysis'),
  analyzeFile: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<Analysis>('/api/runs/analyze', { method: 'POST', body: form })
  },
}
