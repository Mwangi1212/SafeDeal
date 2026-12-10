import { useCallback, useEffect, useState } from 'react'

import { parseApiError } from '../api/errors.js'

/**
 * Loads a paginated DRF list ({ results, next }) with "Show more".
 *
 *   const list = usePagedList((page) => fetchDisputes(tab, page), [tab])
 *   list.items      null while the first page loads, then an array
 *   list.hasMore    true when another page exists
 *   list.loadMore() appends the next page
 *   list.reload()   starts again from page 1
 *   list.setItems   update items locally (e.g. mark one as read)
 */
export default function usePagedList(fetchPage, deps) {
  const [items, setItems] = useState(null)
  const [page, setPage] = useState(1)
  const [hasMore, setHasMore] = useState(false)
  const [error, setError] = useState('')
  const [loadingMore, setLoadingMore] = useState(false)
  const [version, setVersion] = useState(0)

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const fetcher = useCallback(fetchPage, deps)

  useEffect(() => {
    let alive = true
    setItems(null)
    setError('')
    fetcher(1)
      .then((data) => { if (alive) { setItems(data.results); setHasMore(Boolean(data.next)); setPage(1) } })
      .catch((err) => { if (alive) setError(parseApiError(err).formError) })
    return () => { alive = false }
  }, [fetcher, version])

  const loadMore = async () => {
    setLoadingMore(true)
    try {
      const data = await fetcher(page + 1)
      setItems((current) => [...(current ?? []), ...data.results])
      setHasMore(Boolean(data.next))
      setPage(page + 1)
    } catch (err) {
      setError(parseApiError(err).formError)
    } finally {
      setLoadingMore(false)
    }
  }

  return { items, setItems, hasMore, error, loadingMore, loadMore, reload: () => setVersion((v) => v + 1) }
}
