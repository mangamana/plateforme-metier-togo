import { useCallback, useEffect, useState } from 'react'

/** Compte à rebours en secondes (renvoi de code, expiration). */
export function useCountdown(initialSeconds = 0) {
  const [seconds, setSeconds] = useState(initialSeconds)

  useEffect(() => {
    if (seconds <= 0) return
    const timer = window.setTimeout(() => setSeconds((value) => Math.max(0, value - 1)), 1000)
    return () => window.clearTimeout(timer)
  }, [seconds])

  const restart = useCallback((value: number) => setSeconds(Math.max(0, Math.round(value))), [])
  return { seconds, restart }
}

export function formatDuration(totalSeconds: number): string {
  const minutes = Math.floor(totalSeconds / 60)
  const seconds = totalSeconds % 60
  return minutes ? `${minutes} min ${String(seconds).padStart(2, '0')} s` : `${seconds} s`
}
