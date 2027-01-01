import { useState, type FormEvent } from 'react'
import { date, localPath, registrationLabel, type RegistrationSummaryData } from './api'

const explanations: Record<string, string> = {
  active: 'Registry lists the domain as active',
  inactive: 'Registry lists the domain as inactive',
  ok: 'Registry lists no restrictions in this status',
  'client hold': 'Registrar has placed the domain on hold',
  'server hold': 'Registry has placed the domain on hold',
  'redemption period': 'Domain is in its restoration period',
  locked: 'Domain is locked against changes',
}

function describe(field: string, value: string) {
  if (field === 'dnssec_delegation_signed') return value === 'true' ? 'Reported signed' : 'Reported unsigned'
  if (field !== 'status') return field.endsWith('_at') ? date(value) : value
  if (explanations[value]) return explanations[value]
  const restriction = /^(client|server) (delete|renew|transfer|update) prohibited$/.exec(value)
  if (restriction) return (restriction[1] === 'client' ? 'Registrar' : 'Registry') + ' blocks ' + restriction[2]
  return value.charAt(0).toUpperCase() + value.slice(1)
}

export function RegistrationSummary({ data, id, onEvidence }: {
  data: RegistrationSummaryData; id: number; onEvidence?: (id: number) => void
}) {
  return <div className="setup-form min-w-0 break-words">
    <p><strong>{data.domain}</strong></p>
    <p>Latest observed value for each field. Claims from the same observation time are shown together. Older records remain in the evidence history.</p>
    <ul className="record-list">{data.fields.map(field => <li key={field.field}><div>
      <h3>{registrationLabel(field.field)}</h3>
      {field.state === 'unavailable' && <p>Unavailable</p>}
      {field.state === 'conflicting' && <p><strong>Conflicting evidence</strong></p>}
      {field.claims.map(claim => <div key={claim.evidence_id}>
        <p>{claim.values.map(value => describe(field.field, value)).join(', ')}</p>
        <p>Observed · {claim.source_kind === 'operator_registration' ? 'Operator-supplied · ' : ''}{claim.source} · {date(claim.observed_at)}</p>
        <details><summary>Evidence details</summary>
          <p>{claim.values.join(', ')} · {claim.locators.join(', ')}</p>
          {onEvidence
            ? <button className="text-button" onClick={() => onEvidence(claim.evidence_id)}>Evidence #{claim.evidence_id}</button>
            : <a href={'?investigation=' + id + '&evidence=' + claim.evidence_id}>Evidence #{claim.evidence_id}</a>}
        </details>
      </div>)}
      {field.derived_days !== null && <p>Derived as of {date(data.as_of)} · {field.field === 'registered_at'
        ? 'Domain age: ' + field.derived_days + ' days'
        : field.derived_days < 0 ? 'Reported expiry date has passed' : field.derived_days + ' days until reported expiry'}</p>}
    </div></li>)}</ul>
  </div>
}

export function RegistrationImport({ path, onSaved }: { path: string; onSaved: () => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const file = new FormData(event.currentTarget).get('extract')
    const endpoint = localPath(path + '/registrations/import')
    if (busy || !endpoint || !(file instanceof File)) return
    setBusy(true)
    setError('')
    try {
      const response = await fetch(endpoint, { method: 'POST', mode: 'same-origin',
        headers: { 'Content-Type': 'application/json' }, body: file })
      const body = await response.json()
      if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Import failed.')
      onSaved()
    } catch (issue) {
      setError(issue instanceof Error ? issue.message : 'Import failed.')
    } finally {
      setBusy(false)
    }
  }
  return <form className="setup-form" onSubmit={submit}>
    <h3>Import a WHOIS extract</h3>
    <p>Use structured public data for the exact confirmed domain, including domains outside .com and .net. Remove contact data and raw WHOIS text.</p>
    <details><summary>Example JSON</summary><pre className="whitespace-pre-wrap">{JSON.stringify({
      domain: 'example.test', source: 'Synthetic WHOIS', observed_at: '2026-12-08T09:00:00Z',
      registrar_name: 'Example Registrar', status: ['active'],
    }, null, 2)}</pre></details>
    <label htmlFor="registration-extract">Registration JSON file</label>
    <input id="registration-extract" name="extract" type="file" accept=".json,application/json" required disabled={busy} />
    <div><button className="button setup-action" disabled={busy}>{busy ? 'Importing…' : 'Import registration'}</button></div>
    {error && <p role="alert">{error}</p>}
  </form>
}
