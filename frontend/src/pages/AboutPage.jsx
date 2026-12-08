import FinalCta from '../components/landing/FinalCta.jsx'
import Reveal from '../components/ui/Reveal.jsx'
import SectionHeader from '../components/ui/SectionHeader.jsx'
import usePageTitle from '../hooks/usePageTitle.js'
import './landing.css'

const VALUES = [
  { icon: 'shield-check', title: 'Trust', text: 'We exist so strangers can do business without having to trust each other blindly.' },
  { icon: 'eye', title: 'Transparency', text: 'Both parties see the same information, the same status and the same history.' },
  { icon: 'people', title: 'Fairness', text: 'Rules apply equally to buyers and sellers. Disputes are reviewed on evidence.' },
  { icon: 'lock', title: 'Security', text: 'Financial actions are checked on our servers, never left to the browser.' },
]

export default function AboutPage() {
  usePageTitle('About')

  return (
    <>
      <section className="sd-page-hero">
        <div className="container">
          <span className="sd-eyebrow">About SafeDeal</span>
          <h1>A trust layer for online buying and selling</h1>
          <p className="sd-lead">
            Millions of deals are agreed every day in chats, comments and classified ads. Most of them
            depend on one person paying, or shipping, first and hoping for the best. SafeDeal was built
            to change that.
          </p>
        </div>
      </section>

      <section className="sd-section">
        <div className="container">
          <div className="row g-4 g-lg-5 align-items-center">
            <div className="col-lg-6">
              <SectionHeader align="start" eyebrow="Our mission" title="Your money is safe until your deal is done">
                We hold the buyer&apos;s payment while the seller delivers, and release it once the agreed
                conditions are met. Simple for the buyer, reassuring for the seller.
              </SectionHeader>
            </div>
            <div className="col-lg-6">
              <div className="row g-3">
                <div className="col-sm-6">
                  <div className="sd-card p-4 h-100">
                    <h3 className="h5"><i className="bi bi-check2-circle text-success me-2" aria-hidden="true" />What we are</h3>
                    <p className="text-secondary mb-0">
                      A protected transaction workflow for deals you have already agreed on any platform.
                    </p>
                  </div>
                </div>
                <div className="col-sm-6">
                  <div className="sd-card p-4 h-100">
                    <h3 className="h5"><i className="bi bi-x-circle text-danger me-2" aria-hidden="true" />What we are not</h3>
                    <p className="text-secondary mb-0">
                      A marketplace. We don&apos;t list products, set prices or compete with sellers.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section className="sd-section sd-section-white" aria-labelledby="values-title">
        <div className="container">
          <SectionHeader id="values-title" eyebrow="What we stand for" title="Our principles" />
          <div className="row g-4">
            {VALUES.map((v, i) => (
              <Reveal key={v.title} className="col-sm-6 col-lg-3" delay={i}>
                <article className="sd-card sd-feature h-100">
                  <span className="sd-icon-tile"><i className={`bi bi-${v.icon}`} aria-hidden="true" /></span>
                  <h3>{v.title}</h3>
                  <p>{v.text}</p>
                </article>
              </Reveal>
            ))}
          </div>
        </div>
      </section>

      <FinalCta />
    </>
  )
}
