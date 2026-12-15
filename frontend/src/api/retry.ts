import { ApiError } from './client'

// The free backend on Render sleeps after about 15 minutes without traffic.
// While it starts up again, requests fail with 502/503/504 or don't connect at all.
const WAKING_UP_STATUSES = new Set([0, 502, 503, 504])

// Waits between attempts, about 75 seconds in total
export const RETRY_DELAYS_MS = [2000, 3000, 5000, 5000, 10000, 10000, 10000, 15000, 15000]

export function isWakingUp(error: unknown): boolean {
  return error instanceof ApiError && WAKING_UP_STATUSES.has(error.status)
}

interface RetryOptions {
  /** Milliseconds to wait before each retry. Runs out → the last error is thrown. */
  delaysMs?: number[]
  /** Called before each retry with the attempt number (1 = first retry). */
  onRetry?: (attempt: number) => void
  /** Swappable so tests don't have to wait for real. */
  sleep?: (ms: number) => Promise<void>
}

const realSleep = (ms: number) => new Promise<void>((resolve) => setTimeout(resolve, ms))

// Calls request() and, if the backend looks like it's still waking up, tries again.
// Any other error (a bad file, a 404) is thrown right away.
export async function withRetry<T>(
  request: () => Promise<T>,
  { delaysMs = RETRY_DELAYS_MS, onRetry, sleep = realSleep }: RetryOptions = {},
): Promise<T> {
  for (let attempt = 0; ; attempt++) {
    try {
      return await request()
    } catch (error) {
      if (!isWakingUp(error) || attempt >= delaysMs.length) throw error
      onRetry?.(attempt + 1)
      await sleep(delaysMs[attempt])
    }
  }
}
