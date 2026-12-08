import { useEffect } from 'react'
import { Link, useLocation } from 'react-router-dom'

import FinalCta from '../components/landing/FinalCta.jsx'
import Reveal from '../components/ui/Reveal.jsx'
import SectionHeader from '../components/ui/SectionHeader.jsx'
import { ROLE_NAV, roleNavByKey } from '../constants/roleNav.js'
import usePageTitle from '../hooks/usePageTitle.js'
import './landing.css'

/**
 * /buyers, /sellers and /agents: one template, content from
 * constants/roleNav.js (the same source as the navbar dropdowns).
 * Dropdown items link to /<role>#<service-id>; this page scrolls there.
 */
export default function RoleServicesPage({ roleKey }) {
  const section = roleNavByKey(roleKey)
  const { hash } = useLocation()
  usePageTitle(section.label)

  // React Router changes the URL without the browser's own jump to #anchor,
  // so scroll to the requested service once the page has rendered.
  useEffect(() => {
    if (!hash) return undefined
    const frame = requestAnimationFrame(() => {
      document.getElementById(hash.slice(1))?.scrollIntoView({ block: 'start' })
    })
    return () => cancelAnimationFrame(frame)
  }, [hash, roleKey])

  const signUp = `/register?role=${section.role}`
  const others = ROLE_NAV.filter((r) => r.key !== roleKey)

  return (
    <>
      <section className="sd-page-hero">
        <div className="container">
          <span className="sd-eyebrow">{section.eyebrow}</span>
          <h1>{section.title}</h1>
          <p className="sd-lead">{section.intro}</p>
          <div className="sd-role-hero-actions">
            <Link to={signUp} className="btn btn-primary btn-lg">{section.cta}</Link>
            <Link to="/how-it-works" className="btn btn-on-dark btn-lg">How it works</Link>
          </div>
        </div>
      </section>

      <section className="sd-section" aria-labelledby="role-services-title">
        <div className="container">
          <SectionHeader id="role-services-title" eyebrow="What you get" title={`How SafeDeal protects ${section.label.toLowerCase()}`}>
            {section.trust}.
          </SectionHeader>
          <div className="row g-4">
            {section.services.map((service, i) => (
              <Reveal key={service.id} id={service.id} className="col-md-6 sd-role-service" delay={i}>
                <article className="sd-card sd-feature h-100">
                  <span className="sd-icon-tile"><i className={`bi bi-${service.icon}`} aria-hidden="true" /></span>
                  <h3>{service.title}</h3>
                  <p>{service.body}</p>
                </article>
              </Reveal>
            ))}
          </div>
          <nav className="sd-role-others" aria-label="Other roles">
            {others.map((r) => (
              <Link key={r.key} to={r.path} className="btn btn-outline-primary">
                <i className={`bi bi-${r.icon} me-2`} aria-hidden="true" />SafeDeal for {r.label.toLowerCase()}
              </Link>
            ))}
          </nav>
        </div>
      </section>

      <FinalCta
        title={`Ready to deal safely as ${section.role === 'agent' ? 'an agent' : `a ${section.role}`}?`}
        text="Create a free account and you're ready for your first protected deal."
        to={signUp}
        cta={section.cta}
      />
    </>
  )
}
