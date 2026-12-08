import Reveal from '../components/ui/Reveal.jsx'
import SectionHeader from '../components/ui/SectionHeader.jsx'
import usePageTitle from '../hooks/usePageTitle.js'
import './landing.css'

// Placeholder contact details — replace before launch.
const CHANNELS = [
  { icon: 'envelope', title: 'Email', value: 'support@safedeal.example', note: 'We reply within one business day.' },
  { icon: 'telephone', title: 'Phone', value: '+254 700 000 000', note: 'Mon–Fri, 8:00am – 6:00pm EAT' },
  { icon: 'geo-alt', title: 'Office', value: 'Nairobi, Kenya', note: 'Visits by appointment only.' },
]

const FAQ = [
  {
    q: 'I have a problem with a specific transaction.',
    a: 'Open the transaction in your dashboard and raise a dispute there. That keeps the evidence attached to the deal and pauses the payment.',
  },
  {
    q: 'Is SafeDeal a marketplace?',
    a: 'No. You find the buyer or seller anywhere you like; SafeDeal protects the payment and delivery.',
  },
  {
    q: 'Is my money really being held right now?',
    a: 'Not yet. SafeDeal is in development and payments are simulated. No real funds are collected.',
  },
]

export default function ContactPage() {
  usePageTitle('Contact')

  return (
    <>
      <section className="sd-page-hero">
        <div className="container">
          <span className="sd-eyebrow">Contact</span>
          <h1>We&apos;re here to help</h1>
          <p className="sd-lead">Questions about SafeDeal or a transaction? Get in touch.</p>
        </div>
      </section>

      <section className="sd-section">
        <div className="container">
          <div className="row g-4 mb-5">
            {CHANNELS.map((c, i) => (
              <Reveal key={c.title} className="col-md-4" delay={i}>
                <article className="sd-card sd-feature h-100">
                  <span className="sd-icon-tile"><i className={`bi bi-${c.icon}`} aria-hidden="true" /></span>
                  <h3>{c.title}</h3>
                  <p className="fw-semibold text-body mb-1">{c.value}</p>
                  <p>{c.note}</p>
                </article>
              </Reveal>
            ))}
          </div>

          <SectionHeader eyebrow="Before you write" title="Quick answers" />
          <div className="mx-auto" style={{ maxWidth: 760 }}>
            {FAQ.map((item) => (
              <details key={item.q} className="sd-card sd-faq">
                <summary>{item.q}</summary>
                <p>{item.a}</p>
              </details>
            ))}
          </div>
        </div>
      </section>
    </>
  )
}
