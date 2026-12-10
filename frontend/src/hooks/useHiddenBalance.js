import { useCallback, useEffect, useState } from 'react'

/**
 * Show or hide money amounts (wallet page and dashboard), like a banking
 * app's eye button. The choice is remembered in this browser and shared by
 * every component that uses the hook, so hiding it in one place hides it
 * everywhere. Hidden amounts show as "KES ••••••".
 */
const KEY = 'sd-hide-balance'
const EVENT = 'sd-balance-visibility'
export const HIDDEN_AMOUNT = 'KES ••••••'

function read() {
  try { return localStorage.getItem(KEY) === '1' } catch { return false }
}

export default function useHiddenBalance() {
  const [hidden, setHidden] = useState(read)

  useEffect(() => {
    const sync = () => setHidden(read())
    window.addEventListener(EVENT, sync)
    window.addEventListener('storage', sync) // other tabs
    return () => { window.removeEventListener(EVENT, sync); window.removeEventListener('storage', sync) }
  }, [])

  const toggle = useCallback(() => {
    try { localStorage.setItem(KEY, read() ? '0' : '1') } catch { /* storage blocked: still toggle below */ }
    setHidden((h) => !h)
    window.dispatchEvent(new Event(EVENT))
  }, [])

  return [hidden, toggle]
}
