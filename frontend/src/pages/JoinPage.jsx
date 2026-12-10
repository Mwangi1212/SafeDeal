import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'

import { fetchShareLink } from '../api/sharing.js'
import EmptyState from '../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../components/ui/Skeleton.jsx'
import { useAuth } from '../context/AuthContext.jsx'
import usePageTitle from '../hooks/usePageTitle.js'
import { rememberReferral } from '../utils/referral.js'
import './join.css'

/**
 * /join/:code — a member's invite link, shared with friends. Explains
 * SafeDeal and leads to a free sign-up. The person who shared it is credited
 * when the friend signs up (RegisterPage sends the code).
 */

const PERKS = [
  { icon: 'shield-lock', tone: 'sage', title: 'Your money stays protected', text: 'Pay by M-Pesa. SafeDeal holds it until you confirm the item arrived as agreed.' },
  { icon: 'truck', tone: 'gold', title: 'Track every step', text: 'Payment, dispatch and delivery on one timeline that both sides see.' },
  { icon: 'arrow-counterclockwise', tone: 'orange', title: 'Refund if it never comes', text: "If the seller doesn't send the item in time, you get everything back." },
]

export default function JoinPage() {
  const { code } = useParams()
  const { status } = useAuth()
  const [link, setLink] = useState(null)
  const [notFound, setNotFound] = useState(false)
  usePageTitle(link ? `${link.profile.name} invited you to SafeDeal` : 'Join SafeDeal')

  useEffect(() => {
    rememberReferral(code)
    fetchShareLink(code).then(setLink).catch(() => setNotFound(true))
  }, [code])

  if (notFound) {
    return (
      <section className="sd-section"><div className="container" style={{ maxWidth: 640 }}>
        <EmptyState icon="link-45deg" title="This invite link doesn't work" className="sd-card"
          action={<Link to="/register" className="btn btn-primary">Join SafeDeal free</Link>}>
          It may have been copied incompletely. You can still create a free account.
        </EmptyState>
      </div></section>
    )
  }
  if (!link) {
    return <section className="sd-section"><div className="container" style={{ maxWidth: 640 }}>
      <LoadingRegion label="Loading…"><div className="sd-card p-4"><SkeletonText lines={4} /></div></LoadingRegion>
    </div></section>
  }

  const { profile } = link
  const first = profile.name.split(' ')[0]
  const initials = profile.name.split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase()

  return (
    <>
      <section className="sd-join-hero">
        <span className="sd-join-hero__orb sd-join-hero__orb--1" aria-hidden="true" />
        <span className="sd-join-hero__orb sd-join-hero__orb--2" aria-hidden="true" />
        <div className="container sd-join-hero__inner">
          <span className="sd-join-avatar" aria-hidden="true">{initials}</span>
          <p className="sd-join-eyebrow"><i className="bi bi-gift" aria-hidden="true" /> You&apos;re invited</p>
          <h1>{first} uses SafeDeal to buy and sell online safely, and thinks you should too.</h1>
          <p className="sd-join-lead">
            No more paying strangers and hoping. With SafeDeal, your M-Pesa payment is held until the item is
            delivered, so neither side can be scammed.
          </p>
          {status === 'authenticated' ? (
            <div className="sd-join-actions">
              <Link to="/dashboard" className="btn btn-primary btn-lg">You&apos;re already on SafeDeal: go to your dashboard</Link>
            </div>
          ) : (
            <div className="sd-join-actions">
              <Link to={`/register?ref=${code}`} className="btn btn-primary btn-lg">
                Join SafeDeal free <i className="bi bi-arrow-right ms-1" aria-hidden="true" />
              </Link>
              <Link to="/how-it-works" className="btn btn-outline-primary btn-lg">How it works</Link>
            </div>
          )}
          <p className="sd-join-note">Free to join · Pay by M-Pesa · For buyers, sellers and agents</p>
        </div>
      </section>

      <section className="sd-section">
        <div className="container">
          <div className="row g-4">
            {PERKS.map((p) => (
              <div key={p.title} className="col-md-4">
                <article className={`sd-join-perk is-${p.tone}`}>
                  <span className="sd-join-perk__icon"><i className={`bi bi-${p.icon}`} aria-hidden="true" /></span>
                  <h2 className="h5">{p.title}</h2>
                  <p className="mb-0">{p.text}</p>
                </article>
              </div>
            ))}
          </div>
        </div>
      </section>
    </>
  )
}
