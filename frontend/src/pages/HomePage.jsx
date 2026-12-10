import { Link } from 'react-router-dom'

import { LogoMark } from '../components/brand/Logo.jsx'
import FinalCta from '../components/landing/FinalCta.jsx'
import HeroVisual from '../components/landing/HeroVisual.jsx'
import ProcessSteps from '../components/landing/ProcessSteps.jsx'
import Reveal from '../components/ui/Reveal.jsx'
import SectionHeader from '../components/ui/SectionHeader.jsx'
import usePageTitle from '../hooks/usePageTitle.js'
import './landing.css'

// "Safe" in espresso, "Deal" in orange, like the logo.
const BRAND_LETTERS = 'SafeDeal'.split('')

const TRUST_HIGHLIGHTS = [
  {
    icon: 'shield-check',
    title: 'Secure transaction workflow',
    text: 'Every deal follows the same fixed steps. Money only moves when the step before it is complete.',
  },
  {
    icon: 'activity',
    title: 'Transparent tracking',
    text: 'Buyer and seller see the same status, timeline and delivery details — no guessing, no "I already sent it".',
  },
  {
    icon: 'people',
    title: 'Buyer and seller protection',
    text: 'Buyers do not pay for goods that never arrive. Sellers do not ship to buyers who never pay.',
  },
  {
    icon: 'bank',
    title: 'Structured dispute resolution',
    text: 'If something goes wrong, either party can open a dispute and explain what happened. Funds stay put until it is reviewed.',
  },
]

const PROBLEMS = [
  {
    icon: 'exclamation-triangle',
    problem: 'Payment fraud',
    answer: 'Sellers are paid only after the buyer confirms receipt or the inspection time ends, so a fake seller who never delivers gets nothing.',
  },
  {
    icon: 'box2',
    problem: 'Non-delivery',
    answer: 'If goods never arrive, the buyer raises a dispute and the payment is not released.',
  },
  {
    icon: 'eye-slash',
    problem: 'No transaction transparency',
    answer: 'One shared timeline shows exactly where the money and the goods are at every stage.',
  },
  {
    icon: 'chat-left-dots',
    problem: 'Unclear agreements',
    answer: 'Item, price, delivery date and terms are written down and accepted by both sides before anyone pays.',
  },
  {
    icon: 'question-octagon',
    problem: 'Difficult dispute resolution',
    answer: 'A defined dispute process with categories, a message thread and review by SafeDeal staff replaces arguing in DMs.',
  },
]

const BENEFITS = {
  buyers: [
    'Pay without fear of disappearing sellers',
    'Inspect goods before the seller is paid',
    'Raise a dispute if the item is wrong or damaged',
    'Keep M-Pesa receipt numbers and the full history of every deal',
  ],
  sellers: [
    'Know the payment is real before you ship',
    'Build trust with first-time buyers',
    'Record the courier and tracking number on the deal',
    'Get paid automatically if the buyer never responds',
  ],
}

// Plain text only — no third-party logos.
const PLATFORMS = ['WhatsApp', 'Instagram', 'Facebook Marketplace', 'Jiji']

export default function HomePage() {
  usePageTitle()

  return (
    <>
      {/* ---------------------------------------------------------- Hero */}
      <section className="sd-hero" aria-labelledby="hero-title">
        <div className="container">
          <div className="row align-items-center g-5">
            <div className="col-lg-6">
              {/* The brand moment: the logo rings draw themselves, then the
                  name appears letter by letter. Screen readers get the plain
                  word once (visually-hidden) instead of eight separate letters. */}
              <div className="sd-hero-brand sd-enter" style={{ '--sd-delay': 0 }}>
                <LogoMark size={52} />
                <span className="sd-hero-brand-word" aria-hidden="true">
                  {BRAND_LETTERS.map((letter, i) => (
                    <span key={i} className={i >= 4 ? 'is-accent' : ''} style={{ '--sd-i': i }}>{letter}</span>
                  ))}
                </span>
                <span className="visually-hidden">SafeDeal</span>
              </div>

              <span className="sd-eyebrow sd-enter" style={{ '--sd-delay': 1 }}>
                <i className="bi bi-shield-check" aria-hidden="true" /> Transaction protection for online deals
              </span>
              <h1 id="hero-title" className="sd-hero-title sd-enter" style={{ '--sd-delay': 2 }}>
                Buy and Sell Online With Confidence.
              </h1>
              <p className="sd-hero-text sd-enter" style={{ '--sd-delay': 3 }}>
                Your money stays protected until your deal is done. SafeDeal helps buyers and sellers
                transact with confidence, transparency and accountability.
              </p>
              <div className="sd-hero-actions sd-enter" style={{ '--sd-delay': 4 }}>
                <Link to="/register" className="btn btn-primary btn-lg sd-btn-animated">
                  Start a Safe Transaction <i className="bi bi-arrow-right ms-1 sd-btn-arrow" aria-hidden="true" />
                </Link>
                <a href="#how-it-works" className="btn btn-outline-primary btn-lg sd-btn-animated">How It Works</a>
              </div>
              <ul className="sd-hero-points sd-enter" style={{ '--sd-delay': 5 }}>
                <li><i className="bi bi-check-circle-fill" aria-hidden="true" /> Paid only on confirmation</li>
                <li><i className="bi bi-check-circle-fill" aria-hidden="true" /> Every step recorded</li>
                <li><i className="bi bi-check-circle-fill" aria-hidden="true" /> Fair dispute process</li>
              </ul>
            </div>
            <div className="col-lg-6 sd-enter" style={{ '--sd-delay': 3 }}>
              <HeroVisual />
            </div>
          </div>
        </div>
      </section>

      {/* ---------------------------------------------- Trust highlights */}
      <section className="sd-section sd-section-white" aria-labelledby="trust-title">
        <div className="container">
          <SectionHeader id="trust-title" eyebrow="Why it works" title="Trust built into every step">
            SafeDeal is not a marketplace. It is a protection layer for deals you have already agreed
            somewhere else.
          </SectionHeader>
          <div className="row g-4">
            {TRUST_HIGHLIGHTS.map((item, i) => (
              <Reveal key={item.title} className="col-sm-6 col-lg-3" delay={i}>
                <article className="sd-card sd-feature h-100">
                  <span className="sd-icon-tile"><i className={`bi bi-${item.icon}`} aria-hidden="true" /></span>
                  <h3>{item.title}</h3>
                  <p>{item.text}</p>
                </article>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* -------------------------------------------------- How it works */}
      <section id="how-it-works" className="sd-section" aria-labelledby="how-title">
        <div className="container">
          <SectionHeader id="how-title" eyebrow="How it works" title="Four steps from agreement to payment">
            The same simple process for every deal, whatever you are buying.
          </SectionHeader>
          <ProcessSteps />
          <div className="text-center mt-5">
            <Link to="/how-it-works" className="sd-link-arrow">
              See the full process <i className="bi bi-arrow-right" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </section>

      {/* ---------------------------------------------- Buyers & sellers */}
      <section className="sd-section sd-section-white" aria-labelledby="benefits-title">
        <div className="container">
          <SectionHeader id="benefits-title" eyebrow="For both sides" title="Fair to buyers. Fair to sellers.">
            Protection only works if both parties trust the process. SafeDeal does not take sides.
          </SectionHeader>
          <div className="row g-4">
            {[
              { key: 'buyers', title: 'For buyers', icon: 'bag-check', tone: '' },
              { key: 'sellers', title: 'For sellers', icon: 'shop', tone: 'is-green' },
            ].map((side, i) => (
              <Reveal key={side.key} className="col-md-6" delay={i}>
                <article className="sd-card sd-benefit h-100">
                  <div className="sd-benefit-head">
                    <span className={`sd-icon-tile ${side.tone}`}><i className={`bi bi-${side.icon}`} aria-hidden="true" /></span>
                    <h3>{side.title}</h3>
                  </div>
                  <ul className="sd-checklist">
                    {BENEFITS[side.key].map((b) => (
                      <li key={b}><i className="bi bi-check2-circle" aria-hidden="true" />{b}</li>
                    ))}
                  </ul>
                </article>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* -------------------------------------------------- Why SafeDeal */}
      <section className="sd-section sd-section-beige" aria-labelledby="why-title">
        <div className="container">
          <div className="row g-4 g-lg-5">
            <div className="col-lg-5">
              <SectionHeader id="why-title" align="start" eyebrow="Why SafeDeal" title="Online deals run on trust. Too often, it isn't there.">
                Buying from someone you met on social media or a classifieds site usually means one side
                has to take a risk first. SafeDeal removes that risk.
              </SectionHeader>
              <Reveal delay={1}>
              <p className="sd-platforms-label">Arranged your deal on</p>
              <ul className="sd-platforms">
                {PLATFORMS.map((p) => <li key={p}>{p}</li>)}
              </ul>
              <p className="sd-platforms-note">…or anywhere else? Close it safely on SafeDeal.</p>
              </Reveal>
            </div>
            <div className="col-lg-7">
              <ul className="sd-problems">
                {PROBLEMS.map((item, i) => (
                  <Reveal as="li" key={item.problem} className="sd-card sd-problem" delay={i}>
                    <span className="sd-icon-tile is-amber"><i className={`bi bi-${item.icon}`} aria-hidden="true" /></span>
                    <div>
                      <h3>{item.problem}</h3>
                      <p>{item.answer}</p>
                    </div>
                  </Reveal>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </section>

      <FinalCta />
    </>
  )
}
