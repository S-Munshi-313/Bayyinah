import { useEffect, useState } from 'react'
import { get, localPath } from './api'
import { dnsLabels } from './dns-records'

type Run = {
  status: 'running' | 'completed' | 'no_records' | 'failed'
  records_collected: number
  evidence_id: number | null
  error_message: string | null
  payload_is_extract: boolean
  source_label: string
}
type Collection = {
  available: boolean
  unavailable_reason: string | null
  source_label: string
  privacy_url: string
  operation: string
  policy_label: string
  root_domain: string
  latest_run: Run | null
}

const labels = {
  running: 'Running',
  completed: 'Completed',
  no_records: 'No records returned',
  failed: 'Failed',
}

export function DomainCollection({ path, id, onSaved, certificates = false }: {
  path: string; id: number; onSaved: () => void; certificates?: boolean
}) {
  const [collection, setCollection] = useState<Collection>()
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [refresh, setRefresh] = useState(0)
  const [recordType, setRecordType] = useState('NS')
  const selected = new URLSearchParams(location.search).get('source')
  const provider = certificates ? 'certificates' : selected === 'rdap' || selected === 'subdomains' ? selected : 'dns'
  const endpoint = path + '/domain-collection?source=' + provider
  const workspace = '?investigation=' + id + (certificates ? '&section=certificates' : '')
  const running = collection?.latest_run?.status === 'running'

  useEffect(() => {
    const controller = new AbortController()
    const timer = window.setTimeout(async () => {
      try {
        const next = await get<Collection>(endpoint, controller.signal)
        if (controller.signal.aborted) return
        if (running && !pending && (next.latest_run?.status === 'completed' || next.latest_run?.status === 'no_records')) {
          onSaved()
          return
        }
        setCollection(next)
        if (next.latest_run?.status === 'running') setRefresh(value => value + 1)
      } catch {
        if (!controller.signal.aborted) setError('Could not load domain collection status.')
      }
    }, running ? 1500 : 0)
    return () => {
      window.clearTimeout(timer)
      controller.abort()
    }
  }, [endpoint, onSaved, pending, refresh, running])

  async function start() {
    if (!collection?.available || pending || running || !localPath(endpoint)) return
    setPending(true)
    setError('')
    try {
      const response = await fetch(endpoint + (provider === 'dns' ? '&record_type=' + recordType : ''), {
        method: 'POST', mode: 'same-origin', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ request_id: crypto.randomUUID() }),
      })
      if (!response.ok) {
        const body = await response.json().catch(() => null)
        throw new Error(typeof body?.detail === 'string' ? body.detail : 'Collection could not start. Refresh the page and check the source status.')
      }
      const run: Run = await response.json()
      setCollection({ ...collection, latest_run: run })
      if (run.status === 'completed' || run.status === 'no_records') onSaved()
    } catch (problem) {
      setError(problem instanceof TypeError
        ? 'Connection interrupted. Check the latest run before starting again.'
        : problem instanceof Error ? problem.message : 'Collection could not start.')
    } finally {
      setPending(false)
      setRefresh(value => value + 1)
    }
  }

  const run = collection?.latest_run
  return <section className="panel scope-setup" aria-labelledby="domain-collection-heading">
    <div className="panel-head"><h2 id="domain-collection-heading">{certificates ? 'Public certificate lookup' : 'Domain collection'}</h2></div>
    <div className="setup-form">
      {!certificates && <nav className="report-actions" aria-label="Domain collection sources">
        <a className="button" aria-current={provider === 'dns' ? 'page' : undefined} href={workspace}>DNS records</a>
        <a className="button" aria-current={provider === 'rdap' ? 'page' : undefined} href={workspace + '&source=rdap'}>Registration (RDAP)</a>
        <a className="button" aria-current={provider === 'subdomains' ? 'page' : undefined} href={workspace + '&source=subdomains'}>Public subdomain records</a>
      </nav>}
      {collection && <>
        <p>Source: {collection.source_label}. {collection.privacy_url
          ? <>Sends the confirmed domain <strong>{collection.root_domain}</strong> to the provider for one {provider === 'dns' ? 'DNS lookup' : collection.operation}.</>
          : <>Uses offline responses for <strong>{collection.root_domain}</strong>.</>}</p>
        {collection.privacy_url.startsWith('https://') &&
          <a className="text-button" href={collection.privacy_url} target="_blank" rel="noreferrer">{collection.policy_label}</a>}
        {collection.unavailable_reason && <p>{collection.unavailable_reason}</p>}
        {provider === 'dns' && collection.available && <>
          <label htmlFor="dns-record-type">DNS record type</label>
          <select id="dns-record-type" value={recordType} disabled={pending || running} onChange={event => setRecordType(event.target.value)}>
            {Object.entries(dnsLabels).map(([type, label]) => <option key={type} value={type}>{label} ({type})</option>)}
          </select>
        </>}
        {collection.available && <div className="setup-actions">
          <button className="button setup-action" onClick={start} disabled={pending || running}>
            {certificates ? 'Look up public certificates' : provider === 'subdomains' ? 'Look up public subdomain records'
              : provider === 'dns' ? 'Look up DNS record' : 'Start Investigation'}
          </button>
        </div>}
      </>}
      <div role="status">
        {!collection && !error && <p>Loading collection status…</p>}
        {pending && <p>Running</p>}
        {!pending && run && <>
          <p>{labels[run.status]} · {run.source_label}{run.status === 'completed' && ' · ' + run.records_collected + ' observations'}</p>
          {run.error_message && <p>{run.error_message}</p>}
          {run.payload_is_extract && <p>The saved response is a privacy-filtered extract.</p>}
          {run.evidence_id !== null &&
            <a className="text-button" href={workspace + '&source=' + provider + '&evidence=' + run.evidence_id}>
              Open evidence #{run.evidence_id}
            </a>}
        </>}
      </div>
      {error && <p className="setup-error" role="alert">{error}</p>}
    </div>
  </section>
}
