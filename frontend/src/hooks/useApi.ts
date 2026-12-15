import { useEffect, useRef, useState } from 'react'

export type ApiState<T> =
  | { status: 'loading'; retrying: boolean }
  | { status: 'success'; data: T }
  | { status: 'error'; message: string }

// Runs an API call once when the component mounts and tracks loading, success, and error.
// The request gets an onRetry callback so it can report that it's trying again.
export function useApi<T>(request: (onRetry: () => void) => Promise<T>): ApiState<T> {
  const [state, setState] = useState<ApiState<T>>({ status: 'loading', retrying: false })
  // Keep the first request function so the effect below only runs once
  const requestRef = useRef(request)

  useEffect(() => {
    let cancelled = false
    const onRetry = () => {
      if (!cancelled) setState({ status: 'loading', retrying: true })
    }
    requestRef
      .current(onRetry)
      .then((data) => {
        if (!cancelled) setState({ status: 'success', data })
      })
      .catch((error: unknown) => {
        if (!cancelled) {
          const message = error instanceof Error ? error.message : 'Something went wrong.'
          setState({ status: 'error', message })
        }
      })
    // Ignore a response that arrives after the component is gone
    return () => {
      cancelled = true
    }
  }, [])

  return state
}
