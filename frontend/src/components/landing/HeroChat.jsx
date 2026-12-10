import { useEffect, useState } from 'react'

import { formatKES } from '../../utils/format.js'

/**
 * The home page's opening scene: a buyer and a seller agreeing a deal in a
 * chat, the moment where one of them usually has to "send money first", and
 * how SafeDeal changes it. Messages appear one by one, like a real chat,
 * then the conversation starts again after a pause.
 *
 * Decorative (the hero text says the same thing), so it's hidden from
 * screen readers. People who prefer reduced motion see the whole chat at once.
 */

const MESSAGES = [
  { from: 'seller', text: 'Hi! The Galaxy S24 is KES 84,500. Send M-Pesa first and I ship tomorrow 🙂' },
  { from: 'buyer', text: "Let's do it through SafeDeal. The money waits there until I get the phone." },
  { from: 'seller', text: 'Sawa, that works for me too. Send the link 👍' },
  { from: 'deal' },
  { from: 'buyer', text: 'Paid. See you tomorrow!' },
]

const STEP_MS = 1500
const PAUSE_MS = 5000

function prefersReducedMotion() {
  return typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
}

function DealBubble() {
  return (
    <div className="sd-chat__deal">
      <div className="sd-chat__deal-head">
        <span className="sd-chat__deal-logo"><i className="bi bi-shield-check" /></span>
        <span>SafeDeal · SD-7Q4K29</span>
      </div>
      <p className="sd-chat__deal-item">Samsung Galaxy S24, 256 GB</p>
      <p className="sd-chat__deal-amount">{formatKES(84500)}</p>
      <p className="sd-chat__deal-status"><i className="bi bi-lock-fill" /> Payment held safely until delivery</p>
    </div>
  )
}

export default function HeroChat() {
  const [reduced] = useState(prefersReducedMotion)
  const [shown, setShown] = useState(reduced ? MESSAGES.length : 1)

  useEffect(() => {
    if (reduced) return undefined
    const delay = shown >= MESSAGES.length ? PAUSE_MS : STEP_MS
    const timer = setTimeout(() => setShown((n) => (n >= MESSAGES.length ? 1 : n + 1)), delay)
    return () => clearTimeout(timer)
  }, [shown, reduced])

  const typing = !reduced && shown < MESSAGES.length

  return (
    <div className="sd-chat" aria-hidden="true">
      <div className="sd-chat__phone">
        <div className="sd-chat__bar">
          <span className="sd-chat__avatar">AK</span>
          <span>
            <strong>Akinyi (seller)</strong>
            <small>{typing ? 'typing…' : 'online'}</small>
          </span>
        </div>
        <div className="sd-chat__body">
          {MESSAGES.slice(0, shown).map((m, i) => (
            <div key={`${i}-${shown > i}`} className={`sd-chat__row is-${m.from === 'deal' ? 'buyer' : m.from}`}>
              {m.from === 'deal' ? <DealBubble /> : <p className="sd-chat__bubble">{m.text}</p>}
            </div>
          ))}
          {typing && (
            <div className={`sd-chat__row is-${MESSAGES[shown].from === 'seller' ? 'seller' : 'buyer'}`}>
              <p className="sd-chat__bubble sd-chat__dots"><span /><span /><span /></p>
            </div>
          )}
        </div>
      </div>

      <span className="sd-chat__sticker">Pay with<br /><strong>M-Pesa</strong></span>
      <p className="sd-chat__note">
        the money waits here,<br />not with a stranger
        <svg viewBox="0 0 90 70" className="sd-chat__arrow">
          <path d="M6 64 C 20 40, 50 22, 82 10" />
          <path d="M68 6 L 83 9 L 75 22" />
        </svg>
      </p>
    </div>
  )
}
