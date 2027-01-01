import { useState, type ReactNode } from 'react'
import { date, localPath, value, type Entry } from './api'

export const headerLimit = 'Bayyinah checks the homepage response. The coverage grade counts how many of the six checked headers are present.'

export function HeaderDetails({ item, children }: { item: Entry; children: ReactNode }) {
  const checks = Array.isArray(item.checks) ? item.checks as Entry[] : []
  const count = (state: string) => checks.filter(check => check.state === state).length
  return <div className="min-w-0 break-words">
    <h3>{item.unavailable ? 'Saved response unavailable' : value(item.host) + ' · HTTP ' + value(item.status)}</h3>
    <p>{value(item.source_label)} · Observed {date(item.source_event_at)}</p>
    {checks.length > 0 && <p><strong>{count('observed')} of {checks.length} headers present</strong> · {count('absent')} missing · {count('unavailable')} unavailable</p>}
    {item.scheme === 'http' && <p>This response used HTTP. Browsers ignore HSTS received over HTTP.</p>}
    {typeof item.redirect_host === 'string' && <p>Reported redirect to {item.redirect_host}</p>}
    {checks.map(check => <div key={value(check.name)}>
      <h4>{value(check.name)} · {check.state === 'observed' ? 'Present' : check.state === 'absent' ? 'Missing from this response' : 'Unavailable'}</h4>
      <p>{value(check.purpose)}</p>
      {typeof check.recommendation === 'string' && <p>{check.recommendation}</p>}
      {check.state === 'observed' && <details><summary>Recorded value</summary><p>{value(check.value)}</p></details>}
    </div>)}
    {typeof item.coverage_grade === 'string' && <details><summary>Coverage grade methodology</summary>
      <p>Bayyinah grade {item.coverage_grade}. Six present earns A, five B, four C, three D, two E, and zero or one F. Each header counts equally.</p>
    </details>}
    <details><summary>Supporting evidence</summary>{children}</details>
  </div>
}

export function EvidenceCollection({ path, onSaved, resource, label }: {
  path: string; onSaved: () => void; resource: 'http-headers'; label: string
}) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function collect() {
    const endpoint = localPath(path + '/' + resource + '/collect')
    if (busy || !endpoint) return
    setBusy(true)
    setError('')
    try {
      const response = await fetch(endpoint, { method: 'POST', mode: 'same-origin',
        headers: { 'Content-Type': 'application/json' }, body: '{}' })
      const body = await response.json()
      if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Evidence collection failed.')
      onSaved()
    } catch (issue) {
      setError(issue instanceof Error ? issue.message : 'Evidence collection failed.')
    } finally {
      setBusy(false)
    }
  }
  return <div className="setup-form" aria-busy={busy}>
    <div><button className="button setup-action" onClick={collect} disabled={busy}>{busy ? 'Processing…' : label}</button></div>
    {error && <p role="alert">Failed · {error}</p>}
  </div>
}
