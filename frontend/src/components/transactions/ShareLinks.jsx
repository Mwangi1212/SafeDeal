import { useToast } from '../../context/ToastContext.jsx'
import { formatKES } from '../../utils/format.js'

/**
 * Share a deal's invitation link(s) wherever the deal was agreed: WhatsApp,
 * Telegram, SMS, email, or (on phones) the system share sheet, which also
 * reaches Instagram, Facebook and other installed apps.
 *
 * The message is written for the person receiving it: what the deal is,
 * the price, and that the money is held until they confirm delivery. When
 * the link is pasted into WhatsApp or Facebook, they also show a preview
 * card with the item and price (added by the server: config/views.py).
 */

function shareMessage(deal, side, url) {
  return `Hi! I've set up a protected deal on SafeDeal for "${deal.title}" at ${formatKES(deal.amount)}. `
    + 'Payment is made by M-Pesa and SafeDeal holds the money until the buyer confirms delivery. '
    + `Open this link to see the terms and accept as the ${side}: ${url}`
}

function channels(text, url, title) {
  const t = encodeURIComponent(text)
  return [
    { key: 'whatsapp', label: 'WhatsApp', icon: 'whatsapp', href: `https://wa.me/?text=${t}`, className: 'is-whatsapp' },
    { key: 'telegram', label: 'Telegram', icon: 'telegram', href: `https://t.me/share/url?url=${encodeURIComponent(url)}&text=${encodeURIComponent(text.replace(url, '').trim())}` },
    { key: 'sms', label: 'SMS', icon: 'chat-dots', href: `sms:?&body=${t}` },
    { key: 'email', label: 'Email', icon: 'envelope', href: `mailto:?subject=${encodeURIComponent(`SafeDeal: ${title}`)}&body=${t}` },
  ]
}

function OneLink({ deal, side, url, labelled }) {
  const toast = useToast()
  const text = shareMessage(deal, side, url)
  const canNativeShare = typeof navigator !== 'undefined' && typeof navigator.share === 'function'

  const copy = async (value, what) => {
    try {
      await navigator.clipboard.writeText(value)
      toast.success(`${what} copied. Paste it into any chat, post or email.`)
    } catch {
      toast.error('Could not copy. Select the text and copy it by hand.')
    }
  }

  const nativeShare = async () => {
    try {
      await navigator.share({ title: `SafeDeal: ${deal.title}`, text, url })
    } catch {
      /* the person closed the share sheet */
    }
  }

  const id = `invite-url-${side}`
  return (
    <div className="sd-share">
      <label htmlFor={id} className="form-label small fw-semibold">
        {labelled ? `Link for the ${side}` : `Share this link with the ${side}`}
      </label>
      <div className="sd-invite-link">
        <input id={id} className="form-control" value={url} readOnly onFocus={(e) => e.target.select()} />
        <button type="button" className="btn btn-primary" onClick={() => copy(url, 'Link')}>
          <i className="bi bi-clipboard me-1" aria-hidden="true" /> Copy link
        </button>
      </div>
      <div className="sd-share__channels" role="group" aria-label={`Send the ${side}'s link`}>
        {canNativeShare && (
          <button type="button" className="sd-share__btn" onClick={nativeShare}>
            <i className="bi bi-share" aria-hidden="true" /> Share…
          </button>
        )}
        {channels(text, url, deal.title).map((c) => (
          <a key={c.key} className={`sd-share__btn ${c.className ?? ''}`} href={c.href} target="_blank" rel="noopener noreferrer">
            <i className={`bi bi-${c.icon}`} aria-hidden="true" /> {c.label}
          </a>
        ))}
        <button type="button" className="sd-share__btn" onClick={() => copy(text, 'Message')}>
          <i className="bi bi-chat-square-text" aria-hidden="true" /> Copy message
        </button>
      </div>
    </div>
  )
}

export default function ShareLinks({ deal }) {
  const links = deal.invite_links
  return (
    <>
      {links.map(({ side, url }) => (
        <OneLink key={side} deal={deal} side={side} url={url} labelled={links.length > 1} />
      ))}
      <p className="sd-field-help mb-0">
        Paste it in the chat where you agreed the deal (WhatsApp, Instagram, Facebook Marketplace, Jiji…).
        Anyone with a link can see the terms, so only send it to the person it is for.
      </p>
    </>
  )
}
