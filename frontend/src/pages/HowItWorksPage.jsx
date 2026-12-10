import FinalCta from '../components/landing/FinalCta.jsx'
import ProcessSteps from '../components/landing/ProcessSteps.jsx'
import Reveal from '../components/ui/Reveal.jsx'
import SectionHeader from '../components/ui/SectionHeader.jsx'
import StatusBadge from '../components/ui/StatusBadge.jsx'
import usePageTitle from '../hooks/usePageTitle.js'
import './landing.css'

// The happy path through the transaction state machine, as users see it.
const LIFECYCLE = [
  'pending_acceptance',
  'awaiting_payment',
  'payment_secured',
  'shipped',
  'awaiting_confirmation',
  'completed',
]

const SAFEGUARDS = [
  {
    icon: 'hourglass-split',
    title: 'Fair deadlines',
    text: 'Each stage has a time limit. A seller who never ships, or a buyer who never confirms, cannot hold the deal hostage.',
  },
  {
    icon: 'pause-circle',
    title: 'Disputes pause the deal',
    text: 'Opening a dispute freezes the payment. It is never released automatically while a dispute is open.',
  },
  {
    icon: 'journal-text',
    title: 'Full audit trail',
    text: 'Every action — who did it and when — is recorded, so reviews are based on facts rather than memory.',
  },
]

export default function HowItWorksPage() {
  usePageTitle('How It Works')

  return (
    <>
      <section className="sd-page-hero">
        <div className="container">
          <span className="sd-eyebrow">How it works</span>
          <h1>One clear process, from agreement to payment</h1>
          <p className="sd-lead">
            SafeDeal sits between buyer and seller. The buyer&apos;s payment is held until the agreed
            conditions are met, and both sides can see exactly where things stand.
          </p>
        </div>
      </section>

      <section className="sd-section">
        <div className="container">
          <ProcessSteps detailed />
        </div>
      </section>

      <section className="sd-section sd-section-white" aria-labelledby="lifecycle-title">
        <div className="container">
          <SectionHeader id="lifecycle-title" eyebrow="Status tracking" title="Always know where your deal stands">
            Every transaction moves through the same statuses. Only SafeDeal&apos;s servers can move a deal
            forward, and only when the right person has done the right thing.
          </SectionHeader>
          <ol className="sd-lifecycle">
            {LIFECYCLE.map((status) => (
              <li key={status}><StatusBadge status={status} /></li>
            ))}
          </ol>
          <p className="text-center text-secondary mt-4 mb-0 small">
            Deals can also be <StatusBadge status="disputed" />, <StatusBadge status="cancelled" /> or{' '}
            <StatusBadge status="refunded" /> when something goes wrong.
          </p>
        </div>
      </section>

      <section className="sd-section" aria-labelledby="safeguards-title">
        <div className="container">
          <SectionHeader id="safeguards-title" eyebrow="Safeguards" title="When things don't go to plan" />
          <div className="row g-4">
            {SAFEGUARDS.map((s, i) => (
              <Reveal key={s.title} className="col-md-4" delay={i}>
                <article className="sd-card sd-feature h-100">
                  <span className="sd-icon-tile is-espresso"><i className={`bi bi-${s.icon}`} aria-hidden="true" /></span>
                  <h3>{s.title}</h3>
                  <p>{s.text}</p>
                </article>
              </Reveal>
            ))}
          </div>
          <div className="sd-callout mt-5">
            <i className="bi bi-info-circle" aria-hidden="true" />
            <p>
              <strong>About payments:</strong> buyers pay with M-Pesa through Safaricom&apos;s Daraja API, and
              sellers are paid into their SafeDeal wallet when a deal completes, then withdraw to M-Pesa. While SafeDeal runs on Safaricom&apos;s test
              system, no real money moves.
            </p>
          </div>
        </div>
      </section>

      <FinalCta />
    </>
  )
}
