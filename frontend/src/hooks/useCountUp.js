import { useEffect, useRef, useState } from 'react'

/**
 * Animates a number from its previous value to `target` (for balances).
 * Shows the final value at once for people who prefer reduced motion.
 */
export default function useCountUp(target, duration = 900) {
  const end = Number(target) || 0
  const [value, setValue] = useState(0)
  const from = useRef(0)

  useEffect(() => {
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    if (reduced) { setValue(end); from.current = end; return undefined }
    const start = from.current
    const began = performance.now()
    let frame
    const tick = (now) => {
      const t = Math.min(1, (now - began) / duration)
      const eased = 1 - (1 - t) ** 3
      setValue(start + (end - start) * eased)
      if (t < 1) frame = requestAnimationFrame(tick)
      else from.current = end
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [end, duration])

  return Math.round(value)
}
