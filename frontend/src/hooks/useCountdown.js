import { useEffect, useState } from 'react'

/**
 * Seconds left until a deadline, updated every second.
 *
 *   const left = useCountdown(pending.expires_in, pending)
 *
 * `seconds` is "how long from now", as the server reported it. `resetKey`
 * restarts the countdown when it changes (e.g. a new code was sent), even if
 * the number of seconds happens to be the same as before.
 */
export default function useCountdown(seconds, resetKey) {
  const [deadline, setDeadline] = useState(() => Date.now() + (seconds ?? 0) * 1000)
  const [left, setLeft] = useState(seconds ?? 0)

  useEffect(() => {
    const end = Date.now() + (seconds ?? 0) * 1000
    setDeadline(end)
    setLeft(Math.max(0, Math.ceil((end - Date.now()) / 1000)))
  }, [seconds, resetKey])

  useEffect(() => {
    if (left <= 0) return undefined
    const timer = setInterval(() => {
      setLeft(Math.max(0, Math.ceil((deadline - Date.now()) / 1000)))
    }, 1000)
    return () => clearInterval(timer)
  }, [deadline, left > 0]) // eslint-disable-line react-hooks/exhaustive-deps

  return left
}

/** 125 -> "2:05" */
export const formatSeconds = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
