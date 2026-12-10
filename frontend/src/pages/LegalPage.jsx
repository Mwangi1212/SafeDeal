import { Link } from 'react-router-dom'

import { LEGAL_DOCS, LEGAL_UPDATED } from '../constants/legal.js'
import usePageTitle from '../hooks/usePageTitle.js'
import './landing.css'

/** /terms, /privacy and /dispute-policy. Content lives in constants/legal.js. */
export default function LegalPage({ docKey }) {
  const doc = LEGAL_DOCS[docKey]
  usePageTitle(doc.title)
  const others = Object.entries(LEGAL_DOCS).filter(([key]) => key !== docKey)

  return (
    <>
      <section className="sd-page-hero">
        <div className="container">
          <span className="sd-eyebrow">Legal</span>
          <h1>{doc.title}</h1>
          <p className="sd-lead">{doc.intro}</p>
          <p className="small mb-0 sd-legal-updated">Last updated {LEGAL_UPDATED}</p>
        </div>
      </section>

      <section className="sd-section">
        <div className="container sd-legal">
          <nav className="sd-legal__toc" aria-label="On this page">
            <p className="sd-legal__toc-title">On this page</p>
            <ol>
              {doc.sections.map((s, i) => (
                <li key={s.heading}><a href={`#section-${i + 1}`}>{s.heading}</a></li>
              ))}
            </ol>
          </nav>

          <article className="sd-legal__body">
            {doc.sections.map((s, i) => (
              <section key={s.heading} id={`section-${i + 1}`} aria-labelledby={`section-${i + 1}-title`}>
                <h2 id={`section-${i + 1}-title`}>{i + 1}. {s.heading}</h2>
                {s.list && (
                  <ul>
                    {s.list.map((item) => <li key={item}>{item}</li>)}
                  </ul>
                )}
                {s.body?.map((p) => <p key={p}>{p}</p>)}
              </section>
            ))}

            <div className="sd-legal__others">
              {others.map(([key, other]) => (
                <Link key={key} to={`/${key}`} className="btn btn-outline-primary btn-sm">{other.title}</Link>
              ))}
              <Link to="/contact" className="btn btn-link btn-sm">Questions? Contact us</Link>
            </div>
          </article>
        </div>
      </section>
    </>
  )
}
