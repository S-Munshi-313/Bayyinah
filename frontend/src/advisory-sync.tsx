import { useEffect, useState } from 'react'
import { advisorySyncUrl } from './api'

type Feed = {
  enabled: boolean
  window_start: string | null
  window_end: string | null
  completed_through: string | null
  last_success_at: string | null
  retry_at: string | null
  next_offset: number
  expected_total: number | null
  error: string | null
  revisions: number
  recent: { cve_id: string; status: string; sha256: string; modified_at: string;
    retrieved_at: string; page_id: number; entry_index: number }[]
}

async function requestFeed(method: 'GET' | 'POST', signal?: AbortSignal): Promise<Feed> {
  const response = await fetch(advisorySyncUrl, {
    method, signal, mode: 'same-origin',
    headers: { Accept: 'application/json', ...(method === 'POST' && { 'Content-Type': 'application/json' }) },
    body: method === 'POST' ? '{}' : undefined,
  })
  const body = await response.json().catch(() => null)
  if (!response.ok || !body) {
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'Could not load advisory sync status.')
  }
  return body
}

const date = (value: string) => new Date(value).toLocaleString()

export function AdvisorySync() {
  const [feed, setFeed] = useState<Feed>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  useEffect(() => {
    const controller = new AbortController()
    requestFeed('GET', controller.signal).then(setFeed).catch(reason => {
      if (!controller.signal.aborted) setError(reason.message)
    })
    return () => controller.abort()
  }, [])

  async function refresh(method: 'GET' | 'POST') {
    setBusy(true)
    setError('')
    try {
      setFeed(await requestFeed(method))
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The request failed.')
      if (method === 'POST') {
        const current = await requestFeed('GET').catch(() => null)
        if (current) setFeed(current)
      }
    } finally {
      setBusy(false)
    }
  }

  return <main className="investigation-list" id="workspace-main">
    <div className="list-heading"><h1>Advisory intelligence</h1></div>
    <section className="panel state" aria-labelledby="advisory-sync-heading">
      <h2 id="advisory-sync-heading">NVD synchronization</h2>
      <p>Each sync sends one date-window request to NIST’s National Vulnerability Database.</p>
      <div className="setup-actions">
        <button className="button setup-action" disabled={busy || !feed?.enabled}
          onClick={() => void refresh('POST')}>{feed?.window_end ? 'Sync next page' : 'Sync recent updates'}</button>
        <button className="button" disabled={busy} onClick={() => void refresh('GET')}>Refresh status</button>
      </div>
      <div aria-live="polite">
        {busy && <p>Request in progress…</p>}
        {!feed && !error && <p>Loading status…</p>}
        {feed && <>
          {!feed.enabled && <p>Enable NVD advisory collection and an active NVD source on the local server.</p>}
          <p>{feed.revisions} saved advisory revisions.</p>
          {feed.window_start && feed.window_end && <p>Window {date(feed.window_start)} to {date(feed.window_end)}.
            {' '}{feed.next_offset} of {feed.expected_total ?? 'an unknown number of'} records processed.</p>}
          {feed.completed_through && <p>Latest completed window ends {date(feed.completed_through)}.</p>}
          {feed.last_success_at && <p>Last successful page at {date(feed.last_success_at)}.</p>}
          {feed.retry_at && <p>Request cooldown through {date(feed.retry_at)}.</p>}
          {feed.error && feed.error !== error && <p>{feed.error}</p>}
        </>}
      </div>
      {error && <p role="alert">{error}</p>}
    </section>
    {feed && feed.recent.length > 0 && <section className="panel state" aria-labelledby="recent-advisories">
      <h2 id="recent-advisories">Recent revisions</h2>
      <ul className="record-list">{feed.recent.map(item => <li key={item.cve_id + item.sha256}>
        <strong>{item.cve_id}</strong> · {item.status}
        <p className="metadata">Modified {date(item.modified_at)} · Retrieved {date(item.retrieved_at)}</p>
        <a className="text-button" href={advisorySyncUrl + '/pages/' + item.page_id}>Download NVD response</a>
        <p className="metadata">JSON entry /vulnerabilities/{item.entry_index}/cve</p>
      </li>)}</ul>
    </section>}
  </main>
}
