import { useToast } from '../../context/ToastContext.jsx'
import { formatKES } from '../../utils/format.js'
import ShareButtons from '../share/ShareButtons.jsx'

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

function OneLink({ deal, side, url, labelled }) {
  const toast = useToast()
  const text = shareMessage(deal, side, url)
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url)
      toast.success('Link copied. Paste it into any chat, post or email.')
    } catch {
      toast.error('Could not copy. Select the link and copy it by hand.')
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
        <button type="button" className="btn btn-primary" onClick={copy}>
          <i className="bi bi-clipboard me-1" aria-hidden="true" /> Copy link
        </button>
      </div>
      <ShareButtons text={text} url={url} title={`SafeDeal: ${deal.title}`} label={`Send the ${side}'s link`} />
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
