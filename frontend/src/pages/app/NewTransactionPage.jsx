import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { parseApiError } from '../../api/errors.js'
import { createDeal, fetchRules } from '../../api/transactions.js'
import FormAlert from '../../components/forms/FormAlert.jsx'
import DealTermsForm from '../../components/transactions/DealTermsForm.jsx'
import EmptyState from '../../components/ui/EmptyState.jsx'
import { LoadingRegion, SkeletonText } from '../../components/ui/Skeleton.jsx'
import { useAuth } from '../../context/AuthContext.jsx'
import usePageTitle from '../../hooks/usePageTitle.js'
import '../../components/transactions/transactions.css'

/** Why this user can't create a deal yet (as a message block), or null. */
function gateFor(user) {
  if (!user?.role) {
    return (
      <EmptyState icon="person-gear" title="Choose your role first" className="sd-card"
        action={<Link to="/profile" className="btn btn-primary">Go to your profile</Link>}>
        Tell us whether you buy, sell or arrange deals as an agent before creating a deal.
      </EmptyState>
    )
  }
  return null
}

export default function NewTransactionPage() {
  usePageTitle('New transaction')
  const { user } = useAuth()
  const navigate = useNavigate()
  const [rules, setRules] = useState(null)
  const [loadError, setLoadError] = useState('')

  const isAgent = user?.role === 'agent'
  const mySide = user?.role === 'buyer' ? 'buyer' : user?.role === 'seller' ? 'seller' : null
  const otherSide = mySide === 'seller' ? 'buyer' : 'seller'
  useEffect(() => {
    fetchRules().then(setRules).catch((err) => setLoadError(parseApiError(err).formError))
  }, [])

  const gate = gateFor(user)
  if (gate) {
    return (
      <>
        <div className="sd-page-header"><div><h1>New transaction</h1></div></div>
        {gate}
      </>
    )
  }

  const create = async (values) => {
    const deal = await createDeal(values)
    navigate(`/transactions/${deal.reference}`, { state: { created: true } })
  }

  return (
    <>
      <div className="sd-page-header">
        <div>
          <h1>New transaction</h1>
          <p>
            {isAgent
              ? 'Describe the deal you are arranging. You get one link for the buyer and one for the seller; nothing is binding until both accept.'
              : `Describe the deal and send the link to the ${otherSide}. Nothing is binding until they accept.`}
          </p>
        </div>
      </div>

      <FormAlert>{loadError}</FormAlert>
      {!rules && !loadError && <LoadingRegion label="Loading…"><div className="sd-card p-4"><SkeletonText lines={6} /></div></LoadingRegion>}

      {rules && (
        <DealTermsForm rules={rules} onCreate={create} highlight={mySide}
          acceptNote={`${isAgent ? 'The buyer and the seller have' : `The ${otherSide} has`} ${rules.accept_hours} hours to accept.`}
          submitLabel={isAgent ? 'Create deal and get the two links' : 'Create deal and get the link'} />
      )}
    </>
  )
}
