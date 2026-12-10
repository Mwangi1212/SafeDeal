import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'

import { parseApiError } from '../api/errors.js'
import { fetchShareLink, startDealFromLink } from '../api/sharing.js'
import { fetchRules } from '../api/transactions.js'
import FormAlert from '../components/forms/FormAlert.jsx'
import DealTermsForm from '../components/transactions/DealTermsForm.jsx'
import EmptyState from '../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../components/ui/Skeleton.jsx'
import { useAuth } from '../context/AuthContext.jsx'
import usePageTitle from '../hooks/usePageTitle.js'
import { formatDate } from '../utils/format.js'
import { rememberReferral } from '../utils/referral.js'
import '../components/transactions/transactions.css'

/**
 * /pay/:code — a seller's or agent's personal link, opened by a buyer.
 *
 * Anyone sees whose link it is. Signed out: log in or sign up as a buyer,
 * then come straight back. Signed in as a buyer: fill in the deal and
 * start it. The server decides who may start a deal (sharing.py).
 */
export default function PayLinkPage() {
  const { code } = useParams()
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { status } = useAuth()
  const [link, setLink] = useState(null)
  const [rules, setRules] = useState(null)
  const [notFound, setNotFound] = useState(false)
  const [error, setError] = useState('')
  usePageTitle(link ? `Deal safely with ${link.profile.name}` : 'SafeDeal link')

  useEffect(() => { rememberReferral(code) }, [code])

  useEffect(() => {
    if (status === 'loading') return
    fetchShareLink(code)
      .then(setLink)
      .catch((err) => {
        if (err?.response?.status === 404) setNotFound(true)
        else setError(parseApiError(err).formError)
      })
    if (status === 'authenticated') fetchRules().then(setRules).catch(() => {})
  }, [code, status])

  const shell = (children) => (
    <section className="sd-section">
      <div className="container sd-invite sd-pay-link">{children}</div>
    </section>
  )

  if (notFound) {
    return shell(
      <EmptyState icon="link-45deg" title="This link doesn't work" className="sd-card"
        action={<Link to="/" className="btn btn-outline-primary">Go to SafeDeal</Link>}>
        Check that you copied the whole link, or ask the seller to send it again.
      </EmptyState>,
    )
  }
  if (error) return shell(<FormAlert>{error}</FormAlert>)
  if (!link || status === 'loading') {
    return shell(<LoadingRegion label="Loading…"><div className="sd-card p-4"><SkeletonText lines={4} /></div></LoadingRegion>)
  }

  const { profile } = link
  const isAgent = profile.role === 'agent'
  const start = async (values) => {
    const deal = await startDealFromLink(code, values)
    navigate(`/transactions/${deal.reference}`, { state: { fromLink: true } })
  }

  const card = (
    <section className="sd-card sd-panel sd-pay-link__card" aria-labelledby="owner-name">
      <span className="sd-avatar sd-avatar--lg" aria-hidden="true">
        {profile.name.split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase()}
      </span>
      <div>
        <p className="sd-eyebrow mb-1">{profile.role_label} on SafeDeal</p>
        <h1 id="owner-name" className="h3 mb-1">Deal safely with {profile.name}</h1>
        <p className="text-secondary mb-0 small">
          Member since {formatDate(profile.member_since)}
          {' · '}{profile.completed_deals} completed {profile.completed_deals === 1 ? 'deal' : 'deals'} on SafeDeal
        </p>
      </div>
    </section>
  )

  const how = (
    <ul className="sd-checklist sd-pay-link__how">
      <li><i className="bi bi-phone" aria-hidden="true" />You pay by M-Pesa. The money goes to SafeDeal, not straight to the seller.</li>
      <li><i className="bi bi-shield-lock" aria-hidden="true" />SafeDeal holds it until you confirm you received the item as agreed.</li>
      <li><i className="bi bi-arrow-counterclockwise" aria-hidden="true" />If the item is never sent, you are refunded in full.</li>
    </ul>
  )

  if (status !== 'authenticated') {
    return shell(
      <>
        {card}
        <section className="sd-card sd-panel mt-3">
          <h2 className="sd-panel-title">How buying through SafeDeal works</h2>
          {how}
          <div className="sd-invite__actions">
            <Link to={`/register?role=buyer&ref=${code}`} state={{ from: pathname }} className="btn btn-primary">Create a free buyer account</Link>
            <Link to="/login" state={{ from: pathname }} className="btn btn-outline-primary">Log in</Link>
          </div>
          <p className="small text-secondary mt-2 mb-0">You&apos;ll come straight back here to start the deal.</p>
        </section>
      </>,
    )
  }

  return shell(
    <>
      {card}
      {link.blocked_reason ? (
        <FormAlert type="warning">{link.blocked_reason}</FormAlert>
      ) : (
        <>
          <section className="sd-card sd-panel my-3">{how}</section>
          {!rules && <LoadingRegion label="Loading…"><div className="sd-card p-4"><SkeletonText lines={6} /></div></LoadingRegion>}
          {rules && (
            <DealTermsForm rules={rules} onCreate={start} highlight="buyer" heading="What are you buying?"
              acceptNote={isAgent
                ? `${profile.name} will send the seller a link; the seller has ${rules.accept_hours} hours to accept.`
                : `${profile.name} has ${rules.accept_hours} hours to accept these terms.`}
              submitLabel={`Send to ${profile.name}`} />
          )}
        </>
      )}
    </>,
  )
}
