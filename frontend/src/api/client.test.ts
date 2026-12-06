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
  it('requests the right URL and returns the JSON body', async () => {
    const fetch = mockFetch({ json: async () => ({ peak_temp_c: 57.2 }) })
    const summary = await api.summary()
    expect(fetch).toHaveBeenCalledWith('/api/runs/sample/summary')
    expect(summary.peak_temp_c).toBe(57.2)
  })

  it('passes the downsampling option for temperatures', async () => {
    const fetch = mockFetch({ json: async () => ({}) })
    await api.temperatures(5)
    expect(fetch).toHaveBeenCalledWith('/api/runs/sample/temperatures?every=5')
  })

  it("uses the backend's error detail when a request fails", async () => {
    mockFetch({ ok: false, status: 500, statusText: 'Server Error', json: async () => ({ detail: 'Sample data missing' }) })
    await expect(api.summary()).rejects.toThrow('Backend error 500: Sample data missing')
  })

  it('explains when the backend is not running', async () => {
    mockFetch(new TypeError('Failed to fetch'))
    const error = await api.health().catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).message).toContain('Is it running on port 8000?')
  })
})
