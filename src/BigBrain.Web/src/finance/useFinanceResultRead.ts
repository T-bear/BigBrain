import { useEffect, useRef, useState } from 'react'

// Like observation refresh, keep a previously read value on failure, explicitly stale.
// Keys include the full selection identity. A value never crosses selection boundaries.
export function useFinanceResultRead<T>(key: string | null, load: (signal: AbortSignal) => Promise<T>) {
  const [attempt, setAttempt] = useState(0)
  const [read, setRead] = useState<{ key: string; value: T | null; loading: boolean; failed: boolean } | null>(null)
  const request = useRef<AbortController | null>(null)
  useEffect(() => {
    if (!key) return
    const controller = new AbortController()
    request.current = controller
    setRead(previous => ({ key, value: previous?.key === key ? previous.value : null, loading: true, failed: false }))
    load(controller.signal)
      .then(value => {
        if (!controller.signal.aborted) setRead({ key, value, loading: false, failed: false })
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setRead(previous => ({
            key,
            value: previous?.key === key ? previous.value : null,
            loading: false,
            failed: true,
          }))
      })
    return () => controller.abort()
  }, [key, attempt, load])
  const current = read?.key === key ? read : null
  const retry = () => {
    request.current?.abort()
    setRead(previous => (previous?.key === key ? { ...previous, loading: true } : null))
    setAttempt(value => value + 1)
  }
  return {
    value: current?.value ?? null,
    loading: key !== null && (!current || current.loading),
    failed: current?.failed ?? false,
    stale: Boolean(current?.value && (current.failed || current.loading)),
    retry,
  }
}
