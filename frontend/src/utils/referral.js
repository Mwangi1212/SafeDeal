/**
 * Remembers which invite or deal link someone arrived through (for this
 * browser tab), so if they sign up a few pages later the person who shared
 * the link is credited. Stored in sessionStorage: gone when the tab closes.
 */
const KEY = 'sd-referral'

export function rememberReferral(code) {
  try { sessionStorage.setItem(KEY, code) } catch { /* storage blocked: not important */ }
}

export function rememberedReferral() {
  try { return sessionStorage.getItem(KEY) || '' } catch { return '' }
}
