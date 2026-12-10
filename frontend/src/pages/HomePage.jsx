import { Link } from 'react-router-dom'

import { LogoMark } from '../components/brand/Logo.jsx'
import HeroChat from '../components/landing/HeroChat.jsx'
import Reveal from '../components/ui/Reveal.jsx'
import usePageTitle from '../hooks/usePageTitle.js'
import './landing.css'
import './home.css'

/*
 * The public home page. Written to feel like a person explaining SafeDeal
 * to a friend: a real chat in the hero, everyday situations people
 * recognise, then how it works. Everything stated here is what the app
 * actually does (see apps/transactions and apps/wallet).
 */

// Everyday situations (not quotes from real people) and what SafeDeal changes.
const STORIES = [
  {
    tone: 'yellow',
    situation: '“I sent the M-Pesa… and then they blocked me.”',
    answer: 'The seller is only paid after you confirm the item arrived.',
  },
  {
    tone: 'pink',
    situation: '“The ‘brand new’ phone turned out to be refurbished.”',
    answer: 'You get 48 hours to check the item. Something wrong? Open a dispute and the money stays put.',
  },
  {
    tone: 'green',
    situation: '“The buyer showed me an M-Pesa message that was fake.”',
    answer: 'Sellers see the payment secured by SafeDeal before sending anything.',
  },
]

const STEPS = [
  { tone: 'terracotta', title: 'Agree the deal', text: 'The buyer, seller or an agent writes down the item, the price and the delivery, and sends the other side a link.' },
  { tone: 'mustard', title: 'Pay into SafeDeal', text: 'The buyer pays by M-Pesa. The money is held by SafeDeal, not the seller.' },
  { tone: 'sage', title: 'Send and check', text: 'The seller sends the item and adds the courier details. The buyer has 48 hours to check it.' },
  { tone: 'espresso', title: 'Seller gets paid', text: "The buyer confirms (or the 48 hours pass) and the money goes to the seller's SafeDeal wallet." },
]

const BUYERS = [
  'Pay without worrying the seller will disappear',
  'Check the item before any money moves to the seller',
  'Open a dispute if it is wrong, damaged or never arrives',
  'Full refund if the seller doesn’t send it in time',
]
const SELLERS = [
  'See that the money is really there before you ship',
  'No more fake M-Pesa screenshots',
  'Share one link on your status, bio or listings',
  'Get paid even if the buyer goes quiet after delivery',
]

const PLACES = ['WhatsApp', 'Instagram', 'Facebook Marketplace', 'Jiji', 'TikTok', 'X (Twitter)']

// "Safe" in deep brown, "Deal" in burnt orange, like the logo.
const BRAND_LETTERS = 'SafeDeal'.split('')

/** A hand-drawn underline. */
function Scribble() {
  return (
    <svg className="sd-scribble" viewBox="0 0 300 20" preserveAspectRatio="none" aria-hidden="true">
      <path d="M3 14 C 60 4, 120 4, 170 10 S 260 16, 297 6" />
    </svg>
  )
}

export default function HomePage() {
  usePageTitle()

  return (
    <div className="sd-home">
      {/* ------------------------------------------------------------ Hero */}
      <section className="sd-home-hero" aria-labelledby="hero-title">
        <div className="container">
          <div className="row align-items-center g-5">
            <div className="col-lg-6">
              {/* The brand moment: the rings draw themselves, "SafeDeal" rises letter
                  by letter, then the tagline. Screen readers hear the name once. */}
              <div className="sd-hero-brand sd-home-brand">
                <LogoMark size={64} />
                <span className="sd-hero-brand-word" aria-hidden="true">
                  {BRAND_LETTERS.map((letter, i) => (
                    <span key={i} className={i >= 4 ? 'is-accent' : ''} style={{ '--sd-i': i }}>{letter}</span>
                  ))}
                </span>
                <span className="visually-hidden">SafeDeal</span>
              </div>
              <p className="sd-home-tagline sd-enter" style={{ '--sd-delay': 9 }}>Your money is safe until your deal is done.</p>
              <h1 id="hero-title" className="sd-home-title sd-enter" style={{ '--sd-delay': 11 }}>
                Buy and sell online with <span className="sd-home-underline">confidence<Scribble /></span>.
              </h1>
              <p className="sd-home-lead sd-enter" style={{ '--sd-delay': 12 }}>
                Found a deal with someone you&apos;ve never met? Pay through SafeDeal. Your M-Pesa payment waits
                with us until the item reaches you, and only then is the seller paid. No more &ldquo;send money
                first&rdquo;.
              </p>
              <div className="sd-home-actions sd-enter" style={{ '--sd-delay': 13 }}>
                <Link to="/register" className="btn btn-primary btn-lg">Start a safe deal</Link>
                <a href="#how" className="sd-home-link">See how it works <i className="bi bi-arrow-down-short" aria-hidden="true" /></a>
              </div>
              <ul className="sd-home-promises sd-enter" style={{ '--sd-delay': 14 }}>
                <li><i className="bi bi-check2" aria-hidden="true" /> Free to sign up</li>
                <li><i className="bi bi-check2" aria-hidden="true" /> Small 0.5% fee, paid by the buyer</li>
                <li><i className="bi bi-check2" aria-hidden="true" /> Full refund if it&apos;s never sent</li>
              </ul>
            </div>
            <div className="col-lg-6">
              <HeroChat />
            </div>
          </div>
        </div>
      </section>

      {/* ------------------------------------------------- Sound familiar? */}
      <section className="sd-home-section sd-home-stories" aria-labelledby="stories-title">
        <div className="container">
          <h2 id="stories-title" className="sd-home-h2">Sound familiar?</h2>
          <p className="sd-home-sub">Buying from a stranger online usually means someone has to take a risk first. These are the stories we built SafeDeal to end.</p>
          <div className="row g-4 mt-2">
            {STORIES.map((s, i) => (
              <Reveal key={s.situation} className="col-md-4" delay={i}>
                <figure className={`sd-note is-${s.tone}`}>
                  <blockquote>{s.situation}</blockquote>
                  <figcaption><strong>With SafeDeal:</strong> {s.answer}</figcaption>
                </figure>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      {/* ---------------------------------------------------- How it works */}
      <section id="how" className="sd-home-section sd-home-how" aria-labelledby="how-title">
        <div className="container">
          <h2 id="how-title" className="sd-home-h2">How it works</h2>
          <p className="sd-home-sub">Four steps, the same for every deal, whether it&apos;s a phone, a sofa or a website.</p>
          <ol className="sd-home-steps">
            {STEPS.map((step, i) => (
              <Reveal as="li" key={step.title} className={`sd-home-step is-${step.tone}`} delay={i}>
                <span className="sd-home-step__num">{i + 1}</span>
                <h3>{step.title}</h3>
                <p>{step.text}</p>
              </Reveal>
            ))}
          </ol>
          <p className="text-center mt-4 mb-0">
            <Link to="/how-it-works" className="sd-home-link">The full process, deadlines and disputes <i className="bi bi-arrow-right-short" aria-hidden="true" /></Link>
          </p>
        </div>
      </section>

      {/* ------------------------------------------------- Both sides */}
      <section className="sd-home-section" aria-labelledby="sides-title">
        <div className="container">
          <h2 id="sides-title" className="sd-home-h2">Fair to both sides</h2>
          <p className="sd-home-sub">A deal only works if the buyer and the seller both feel safe. SafeDeal doesn&apos;t take sides.</p>
          <div className="row g-4 mt-2">
            <div className="col-md-6">
              <Reveal className="sd-side is-buyers">
                <span className="sd-side__icon"><i className="bi bi-bag-heart" aria-hidden="true" /></span>
                <h3>If you&apos;re buying</h3>
                <ul>{BUYERS.map((b) => <li key={b}>{b}</li>)}</ul>
                <Link to="/buyers" className="sd-side__link">More for buyers <i className="bi bi-arrow-right-short" aria-hidden="true" /></Link>
              </Reveal>
            </div>
            <div className="col-md-6">
              <Reveal className="sd-side is-sellers" delay={1}>
                <span className="sd-side__icon"><i className="bi bi-shop" aria-hidden="true" /></span>
                <h3>If you&apos;re selling</h3>
                <ul>{SELLERS.map((s) => <li key={s}>{s}</li>)}</ul>
                <Link to="/sellers" className="sd-side__link">More for sellers <i className="bi bi-arrow-right-short" aria-hidden="true" /></Link>
              </Reveal>
            </div>
          </div>
        </div>
      </section>

      {/* ------------------------------------------------- Where people deal */}
      <section className="sd-home-section sd-home-places" aria-labelledby="places-title">
        <div className="container text-center">
          <h2 id="places-title" className="sd-home-h2">Wherever you found the deal</h2>
          <p className="sd-home-sub">SafeDeal isn&apos;t a marketplace. Keep chatting where you already do, then close the deal safely here.</p>
          <ul className="sd-places">
            {PLACES.map((p, i) => <li key={p} style={{ '--tilt': `${(i % 2 ? 1 : -1) * (1 + (i % 3))}deg` }}>{p}</li>)}
          </ul>
          <p className="sd-home-made">Made for Kenya: prices in shillings, payments by M-Pesa, times in Nairobi time.</p>
        </div>
      </section>

      {/* ------------------------------------------------- Closing */}
      <section className="sd-home-cta" aria-labelledby="cta-title">
        <div className="container">
          <div className="sd-home-cta__card">
            <div>
              <h2 id="cta-title">Your next deal, without the worry.</h2>
              <p>Signing up is free. The buyer pays a small 0.5% fee on each deal, shown before anyone agrees.</p>
            </div>
            <div className="sd-home-cta__actions">
              <Link to="/register" className="btn btn-lg sd-home-cta__btn">Create my free account</Link>
              <Link to="/how-it-works" className="sd-home-cta__link">How it works</Link>
            </div>
          </div>
        </div>
      </section>
    </div>
  )
}
