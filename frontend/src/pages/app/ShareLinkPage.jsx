import { useEffect, useState } from 'react'
import { Navigate } from 'react-router-dom'

import { parseApiError } from '../../api/errors.js'
import { fetchMyShareLink } from '../../api/sharing.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import ShareButtons from '../../components/share/ShareButtons.jsx'
import { LoadingRegion, SkeletonText } from '../../components/ui/Skeleton.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import { useToast } from '../../context/ToastContext.jsx'
import usePageTitle from '../../hooks/usePageTitle.js'
import '../../components/transactions/transactions.css'

/**
 * "Share my link" (sidebar, sellers and agents). One personal link that
 * works for every buyer: post it once on a WhatsApp status, an Instagram
 * bio or a listing, and buyers start protected deals with you from it.
 */
export default function ShareLinkPage() {
  usePageTitle('Share my link')
  const { user } = useAuth()
  const toast = useToast()
  const [link, setLink] = useState(null)
  const [error, setError] = useState('')
  const canShare = user?.role === 'seller' || user?.role === 'agent'

  useEffect(() => {
    if (canShare) fetchMyShareLink().then(setLink).catch((err) => setError(parseApiError(err).formError))
  }, [canShare])

  if (!canShare) return <Navigate to="/dashboard" replace />

  const isAgent = user.role === 'agent'
  const message = link && (isAgent
    ? `Buying through me? Let's do it safely on SafeDeal: you pay by M-Pesa and SafeDeal holds the money until you confirm you received the item. Start here: ${link.url}`
    : `Buy from me safely with SafeDeal: you pay by M-Pesa and SafeDeal holds the money until you confirm you received the item. Start your order here: ${link.url}`)

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(link.url)
      toast.success('Link copied. Paste it into your status, bio or listing.')
    } catch {
      toast.error('Could not copy. Select the link and copy it by hand.')
    }
  }

  return (
    <>
      <div className="sd-page-header">
        <div>
          <h1>Share my link</h1>
          <p>One link for all your buyers. Post it wherever you sell and buyers can start a protected deal with you.</p>
        </div>
      </div>

      <FormAlert>{error}</FormAlert>
      {!link && !error && <LoadingRegion label="Loading your link…"><div className="sd-card p-4"><SkeletonText lines={4} /></div></LoadingRegion>}

      {link && (
        <div className="row g-3">
          <div className="col-lg-7">
            <section className="sd-card sd-panel sd-next-step" aria-labelledby="my-link-title">
              <h2 id="my-link-title">Your SafeDeal link</h2>
              <p>Put it on your WhatsApp status, Instagram or TikTok bio, Facebook page, or Jiji and Marketplace listings.</p>
              <div className="sd-invite-link">
                <input aria-label="Your SafeDeal link" className="form-control" value={link.url} readOnly
                  onFocus={(e) => e.target.select()} />
                <button type="button" className="btn btn-primary" onClick={copy}>
                  <i className="bi bi-clipboard me-1" aria-hidden="true" /> Copy link
                </button>
                <a className="btn btn-outline-primary" href={link.url} target="_blank" rel="noopener noreferrer">
                  <i className="bi bi-eye me-1" aria-hidden="true" /> See what buyers see
                </a>
              </div>
              <ShareButtons text={message} url={link.url} title={`Deal safely with ${link.profile.name}`}
                label="Share your link" />
              <label htmlFor="share-message" className="form-label small fw-semibold mt-3">Message that goes with it</label>
              <textarea id="share-message" className="form-control" rows={3} value={message} readOnly />
            </section>
          </div>

          <div className="col-lg-5">
            <section className="sd-card sd-panel" aria-labelledby="how-link-title">
              <h2 id="how-link-title" className="sd-panel-title">What happens when a buyer opens it</h2>
              <ol className="sd-link-steps">
                <li>They see your name and sign in, or create a free buyer account.</li>
                <li>They enter what they are buying, the price and the delivery details.</li>
                {isAgent ? (
                  <li>The deal appears in your transactions with the buyer already on it. Send the seller their link from the deal page.</li>
                ) : (
                  <li>The deal appears in your transactions and you get a notification. Check the terms, then accept or decline.</li>
                )}
                <li>Once accepted, the buyer pays by M-Pesa and SafeDeal holds the money until delivery is confirmed.</li>
              </ol>
              <p className="sd-field-help mb-0">
                Buyers don&apos;t need your link to use SafeDeal; it just saves them from typing your details. To set
                the terms yourself for one buyer, use <strong>New transaction</strong> instead.
              </p>
            </section>
          </div>
        </div>
      )}
    </>
  )
}
