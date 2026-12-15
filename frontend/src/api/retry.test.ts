import { describe, expect, it, vi } from 'vitest'
import { ApiError } from './client'
import { isWakingUp, withRetry } from './retry'

const noWait = () => Promise.resolve()

describe('isWakingUp', () => {
  it('treats gateway errors and connection failures as the server waking up', () => {
    for (const status of [0, 502, 503, 504]) {
      expect(isWakingUp(new ApiError(status, 'x'))).toBe(true)
    }
  })

  it('does not retry real errors', () => {
    for (const status of [400, 404, 413, 422, 500]) {
      expect(isWakingUp(new ApiError(status, 'x'))).toBe(false)
    }
    expect(isWakingUp(new Error('x'))).toBe(false)
  })
})

describe('withRetry', () => {
  it('keeps trying until the backend answers', async () => {
    const request = vi
      .fn()
      .mockRejectedValueOnce(new ApiError(502, 'Bad Gateway'))
      .mockRejectedValueOnce(new ApiError(0, 'unreachable'))
      .mockResolvedValue('data')
    const onRetry = vi.fn()

    await expect(withRetry(request, { onRetry, sleep: noWait })).resolves.toBe('data')
    expect(request).toHaveBeenCalledTimes(3)
    expect(onRetry.mock.calls).toEqual([[1], [2]])
  })

  it('waits longer between later attempts', async () => {
    const request = vi.fn().mockRejectedValueOnce(new ApiError(503, 'x')).mockRejectedValueOnce(new ApiError(503, 'x')).mockResolvedValue('ok')
    const sleep = vi.fn(noWait)

    await withRetry(request, { delaysMs: [100, 200, 300], sleep })
    expect(sleep.mock.calls).toEqual([[100], [200]])
  })

  it('throws other errors right away', async () => {
    const request = vi.fn().mockRejectedValue(new ApiError(422, 'Bad file'))
    await expect(withRetry(request, { sleep: noWait })).rejects.toThrow('Bad file')
    expect(request).toHaveBeenCalledTimes(1)
  })

  it('gives up with the last error once the waits run out', async () => {
    const request = vi.fn().mockRejectedValue(new ApiError(502, 'Bad Gateway'))
    await expect(withRetry(request, { delaysMs: [1, 1], sleep: noWait })).rejects.toThrow('Bad Gateway')
    expect(request).toHaveBeenCalledTimes(3)
  })
})
