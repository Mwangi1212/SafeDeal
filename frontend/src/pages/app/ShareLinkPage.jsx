import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import { parseApiError } from '../../api/errors.js'
import { fetchMyShareLink } from '../../api/sharing.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import ShareButtons from '../../components/share/ShareButtons.jsx'
import { LoadingRegion, SkeletonText } from '../../components/ui/Skeleton.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import { useToast } from '../../context/ToastContext.jsx'
import usePageTitle from '../../hooks/usePageTitle.js'
import '../../components/transactions/transactions.css'
import './share.css'

/**
 * "Share my link" (sidebar, everyone).
 *
 *   Sellers and agents: a deal link (/pay/<code>). Buyers who open it start a
 *   protected deal with them. Post it on a WhatsApp status, bio or listing.
 *   Buyers and new accounts: an invite link (/join/<code>) to share SafeDeal
 *   with friends and family.
 *
 */

const COPY = {
  deal: {
    eyebrow: 'Your deal link',
    title: 'One link for all your buyers',
    text: 'Post it on your WhatsApp status, Instagram or TikTok bio, Facebook page, or Jiji and Marketplace listings. Buyers start a protected deal with you from it.',
    message: (url, agent) => (agent
      ? `Buying through me? Let's do it safely on SafeDeal: you pay by M-Pesa and SafeDeal holds the money until you confirm you received the item. Start here: ${url}`
      : `Buy from me safely with SafeDeal: you pay by M-Pesa and SafeDeal holds the money until you confirm you received the item. Start your order here: ${url}`),
  },
  invite: {
    eyebrow: 'Invite friends',
    title: 'Share SafeDeal with friends and family',
    text: 'Know someone who buys or sells online? Send them your invite link so they never have to pay a stranger and hope again.',
    message: (url) => `I use SafeDeal to buy online without the fear of being scammed: you pay by M-Pesa and the money is held until the item is delivered. Join free here: ${url}`,
  },
}

export default function ShareLinkPage() {
  usePageTitle('Share my link')
  const { user } = useAuth()
  const toast = useToast()
  const [link, setLink] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    fetchMyShareLink().then(setLink).catch((err) => setError(parseApiError(err).formError))
  }, [])

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link.url)
      toast.success('Link copied. Paste it into any chat, status, bio or listing.')
    } catch {
      toast.error('Could not copy. Select the link and copy it by hand.')
    }
  }

  const isAgent = user?.role === 'agent'
  const words = link ? COPY[link.kind] : null
  const message = link ? words.message(link.url, isAgent) : ''

  return (
    <>
      <div className="sd-page-header">
        <div>
          <h1>Share my link</h1>
          <p>Your personal SafeDeal link, ready to share anywhere.</p>
        </div>
      </div>

      <FormAlert>{error}</FormAlert>
      {!link && !error && <LoadingRegion label="Loading your link…"><div className="sd-card p-4"><SkeletonText lines={4} /></div></LoadingRegion>}

      {link && (
        <>
          <section className="sd-share-hero" aria-labelledby="share-title">
            <span className="sd-share-hero__orb" aria-hidden="true" />
            <p className="sd-share-hero__eyebrow"><i className={`bi bi-${link.kind === 'deal' ? 'shop' : 'gift'}`} aria-hidden="true" /> {words.eyebrow}</p>
            <h2 id="share-title">{words.title}</h2>
            <p className="sd-share-hero__text">{words.text}</p>
            <div className="sd-share-hero__link">
              <i className="bi bi-link-45deg" aria-hidden="true" />
              <input aria-label="Your SafeDeal link" value={link.url} readOnly onFocus={(e) => e.target.select()} />
              <button type="button" onClick={copy}><i className="bi bi-clipboard me-1" aria-hidden="true" />Copy</button>
            </div>
            <a className="sd-share-hero__preview" href={link.url} target="_blank" rel="noopener noreferrer">
              <i className="bi bi-eye" aria-hidden="true" /> See what people see when they open it
            </a>
          </section>

          <section className="sd-card sd-panel mt-3" aria-labelledby="send-title">
            <h2 id="send-title" className="sd-panel-title">Send it</h2>
            <ShareButtons text={message} url={link.url} label="Share your link"
              title={link.kind === 'deal' ? `Deal safely with ${link.profile.name}` : `${link.profile.name} invited you to SafeDeal`} />
          </section>

          {!user?.role && (
            <p className="sd-share-tip mt-3">
              <i className="bi bi-lightbulb" aria-hidden="true" /> Selling, or arranging deals for others? Choose{' '}
              <strong>Seller</strong> or <strong>Agent</strong> on your <Link to="/profile">profile</Link> and this
              becomes a deal link that buyers can start protected deals from.
            </p>
          )}
        </>
      )}
    </>
  )
}
