import { useEffect, useRef, useState } from 'react'

/**
 * Tells a component when its element has scrolled into view.
 *
 * Uses the browser's IntersectionObserver: instead of checking the scroll
 * position on every scroll event (slow), we ask the browser to call us once
 * the element crosses into the viewport.
 *
 *   const [ref, inView] = useInView()
 *   return <div ref={ref} className={inView ? 'is-visible' : ''}>…</div>
 *
 * `once` (default true): stop watching after the first time, so content
 * does not disappear again when you scroll back up.
 */
export default function useInView({ once = true, threshold = 0.15, rootMargin = '0px 0px -40px 0px' } = {}) {
  const ref = useRef(null)
  const [inView, setInView] = useState(false)

  useEffect(() => {
    const element = ref.current
    if (!element) return undefined
    // Very old browsers: just show everything.
    if (typeof IntersectionObserver === 'undefined') {
      setInView(true)
      return undefined
    }

    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setInView(true)
          if (once) observer.disconnect()
        } else if (!once) {
          setInView(false)
        }
      },
      // rootMargin -40px: wait until the element is a little way onto the
      // screen, so the animation is actually seen.
      { threshold, rootMargin },
    )
    observer.observe(element)
    return () => observer.disconnect()
  }, [once, threshold, rootMargin])

  return [ref, inView]
}
