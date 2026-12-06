import { useEffect } from 'react'

/** Sets the browser tab title, e.g. "How It Works · SafeDeal". */
export default function usePageTitle(title) {
  useEffect(() => {
    document.title = title ? `${title} · SafeDeal` : 'SafeDeal — Buy and Sell Online With Confidence'
  }, [title])
}
