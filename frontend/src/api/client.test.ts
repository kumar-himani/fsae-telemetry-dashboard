import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from './client'

function mockFetch(response: Partial<Response> | Error) {
  const fn =
    response instanceof Error
      ? vi.fn().mockRejectedValue(response)
      : vi.fn().mockResolvedValue({ ok: true, status: 200, statusText: 'OK', ...response })
  vi.stubGlobal('fetch', fn)
  return fn
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('api client', () => {
  it('loads the sample analysis', async () => {
    const fetch = mockFetch({ json: async () => ({ summary: { peak_temp_c: 57.2 } }) })
    const analysis = await api.sampleAnalysis()
    expect(fetch).toHaveBeenCalledWith('/api/runs/sample/analysis', undefined)
    expect(analysis.summary.peak_temp_c).toBe(57.2)
  })

  it('uploads a file as form data', async () => {
    const fetch = mockFetch({ json: async () => ({}) })
    const file = new File(['time_s\n0\n'], 'run.csv', { type: 'text/csv' })
    await api.analyzeFile(file)

    const [url, init] = fetch.mock.calls[0]
    expect(url).toBe('/api/runs/analyze')
    expect(init.method).toBe('POST')
    expect((init.body as FormData).get('file')).toBe(file)
  })

  it("keeps the backend's list of problems for a bad file", async () => {
    mockFetch({
      ok: false,
      status: 422,
      json: async () => ({ detail: { message: "That file couldn't be analyzed.", problems: ['Missing column: soc_pct.'] } }),
    })
    const error = (await api.analyzeFile(new File([''], 'bad.csv')).catch((e: unknown) => e)) as ApiError
    expect(error.message).toBe("That file couldn't be analyzed.")
    expect(error.problems).toEqual(['Missing column: soc_pct.'])
  })

  it('uses a plain error message for other failures', async () => {
    mockFetch({ ok: false, status: 413, statusText: 'Too Large', json: async () => ({ detail: 'That file is over 10 MB.' }) })
    await expect(api.analyzeFile(new File([''], 'big.csv'))).rejects.toThrow('Backend error 413: That file is over 10 MB.')
  })

  it('explains when the backend is not running', async () => {
    mockFetch(new TypeError('Failed to fetch'))
    const error = await api.health().catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).message).toContain('Is it running on port 8000?')
  })
})

describe('deployed site', () => {
  afterEach(() => {
    vi.unstubAllEnvs()
    vi.resetModules()
  })

  it('sends requests to the backend address in VITE_API_URL', async () => {
    vi.stubEnv('VITE_API_URL', 'https://fsae-api.onrender.com/')
    vi.resetModules()
    const client = await import('./client')
    const fetch = mockFetch({ json: async () => ({}) })

    await client.api.sampleAnalysis()
    expect(fetch).toHaveBeenCalledWith('https://fsae-api.onrender.com/api/runs/sample/analysis', undefined)
    expect(client.SAMPLE_CSV_URL).toBe('https://fsae-api.onrender.com/api/runs/sample/csv')
  })
})
