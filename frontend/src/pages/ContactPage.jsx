import Reveal from '../components/ui/Reveal.jsx'
import SectionHeader from '../components/ui/SectionHeader.jsx'
import usePageTitle from '../hooks/usePageTitle.js'
import './landing.css'

const CHANNELS = [
  { icon: 'telephone', title: 'Phone', value: '0724 868 520', href: 'tel:+254724868520', note: 'Call us about SafeDeal or a transaction.' },
  { icon: 'geo-alt', title: 'Location', value: 'Nairobi, Kenya', note: 'SafeDeal serves buyers and sellers across Kenya.' },
]

const FAQ = [
  {
    q: 'I have a problem with a specific transaction.',
    a: 'Open the transaction in your dashboard and raise a dispute there. That keeps everything attached to the deal and freezes the payment.',
  },
  {
    q: 'Is SafeDeal a marketplace?',
    a: 'No. You find the buyer or seller anywhere you like; SafeDeal protects the payment and delivery.',
  },
  {
    q: 'How do I pay?',
    a: 'With M-Pesa. On the deal page, enter your M-Pesa number and you get a PIN prompt on your phone. The money goes to SafeDeal, not to the seller.',
  },
  {
    q: 'When is the seller paid?',
    a: 'When you confirm the item is as agreed, or when your inspection time ends without a dispute. The money goes into the seller\'s SafeDeal wallet, and they can withdraw it to their M-Pesa number.',
  },
  {
    q: 'Is my money really being held right now?',
    a: "Not yet. SafeDeal is in development and runs on M-Pesa's test system, so no real money is collected.",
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
              <Reveal key={c.title} className="col-md-6" delay={i}>
                <article className="sd-card sd-feature h-100">
                  <span className="sd-icon-tile"><i className={`bi bi-${c.icon}`} aria-hidden="true" /></span>
                  <h3>{c.title}</h3>
                  <p className="fw-semibold text-body mb-1">
                    {c.href ? <a href={c.href}>{c.value}</a> : c.value}
                  </p>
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
