import { Link, useLocation } from 'react-router-dom'

import SummaryCard from '../../components/dashboard/SummaryCard.jsx'
import FormAlert from '../../components/forms/FormAlert.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import usePageTitle from '../../hooks/usePageTitle.js'

function greeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}

/**
 * Dashboard shell. Figures are placeholders until transactions exist
 * (Phase 4); the buyer/seller split arrives with them.
 */
export default function DashboardPage() {
  usePageTitle('Dashboard')
  const { user } = useAuth()
  const location = useLocation()

  const steps = [
    { done: true, title: 'Create your account', text: 'You are signed in and ready to go.' },
    {
      done: Boolean(user?.phone_number),
      title: 'Add your phone number',
      text: user?.phone_number ? 'We can reach you about your deals.' : <>So we can reach you about deals. <Link to="/profile">Add it in your profile</Link>.</>,
    },
    { done: false, title: 'Start your first protected transaction', text: 'Transaction creation is coming soon.' },
  ]

  return (
    <>
      {location.state?.welcome && (
        <FormAlert type="success">Welcome to SafeDeal, {user?.first_name}! Your account is ready.</FormAlert>
      )}

      <div className="sd-page-header">
        <div>
          <h1>{greeting()}, {user?.first_name}</h1>
          <p>Here is an overview of your transactions.</p>
        </div>
        <button type="button" className="btn btn-primary" disabled title="Coming soon">
          <i className="bi bi-plus-lg me-1" aria-hidden="true" /> New transaction
        </button>
      </div>

      <div className="row g-3 mb-4">
        <div className="col-sm-6 col-xl-3"><SummaryCard icon="arrow-left-right" label="Active transactions" value="0" /></div>
        <div className="col-sm-6 col-xl-3"><SummaryCard icon="hourglass-split" tone="amber" label="Awaiting your action" value="0" /></div>
        <div className="col-sm-6 col-xl-3"><SummaryCard icon="check-circle" tone="green" label="Completed" value="0" /></div>
        <div className="col-sm-6 col-xl-3"><SummaryCard icon="exclamation-octagon" tone="red" label="Open disputes" value="0" /></div>
      </div>

      <div className="row g-3">
        <div className="col-lg-8">
          <section className="sd-card sd-empty h-100" aria-labelledby="empty-title">
            <span className="sd-icon-tile"><i className="bi bi-shield-check" aria-hidden="true" /></span>
            <h2 id="empty-title">No transactions yet</h2>
            <p>
              When you buy or sell through SafeDeal, your deals will appear here with their status and the
              next step for you to take.
            </p>
            <Link to="/how-it-works" className="btn btn-outline-primary">See how it works</Link>
          </section>
        </div>
        <div className="col-lg-4">
          <section className="sd-card sd-panel h-100" aria-labelledby="getting-started-title">
            <h2 id="getting-started-title" className="sd-panel-title">Getting started</h2>
            <ol className="sd-checklist-steps">
              {steps.map((step) => (
                <li key={step.title} className={step.done ? 'is-done' : ''}>
                  <span className="sd-check">{step.done && <i className="bi bi-check-lg" aria-hidden="true" />}</span>
                  <div>
                    <strong>{step.title}<span className="visually-hidden">{step.done ? ' (done)' : ' (to do)'}</span></strong>
                    <span className="sd-check-text">{step.text}</span>
                  </div>
                </li>
              ))}
            </ol>
          </section>
        </div>
      </div>
    </>
  )
}
