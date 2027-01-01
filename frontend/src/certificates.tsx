import { useState, type FormEvent, type ReactNode } from 'react'
import { date, localPath, value, type Entry, type Report } from './api'

const validity: Record<string, string> = {
  not_yet_valid: 'Validity period has not started',
  within_dates: 'Within stated validity dates',
  expired: 'Expired',
  unavailable: 'Certificate details unavailable',
}

export function CertificateDetails({ item, children }: { item: Entry; children: ReactNode }) {
  const issuer = item.issuer as Record<string, string> | undefined
  const names = Array.isArray(item.names) ? item.names.join(', ') : 'Unavailable'
  return <div>
    <h3>{validity[value(item.validity)]}</h3>
    <p>Names in scope · {names}</p>
    <p>Issuer · {[issuer?.commonName, issuer?.organizationName].filter(Boolean).join(' · ') || 'Unavailable'}</p>
    <p>Stated validity · {date(item.valid_from)} to {date(item.valid_until)}</p>
    <p>{item.retrieved_at ? 'Public issuance · ' + value(item.source) + ' · Retrieved ' + date(item.retrieved_at)
      : 'Supplied by operator · ' + value(item.source) + ' · Imported ' + date(item.imported_at)}</p>
    <details><summary>Evidence details</summary>
      {item.certificate_sha256 !== undefined && <p className="scope-domain">Certificate fingerprint (SHA-256) · {value(item.certificate_sha256)}</p>}
      {children}
    </details>
  </div>
}

export function PublicCertificates({ result, evidence }: {
  result: Report['public_certificates']; evidence: (id: number) => ReactNode
}) {
  return <div className="setup-form min-w-0 break-words">
    <p>Public issuance records cover one response page of certificates reported as unexpired by the source. Deployment, trust, and revocation were not checked.</p>
    {!result ? <p>No saved public certificate lookup.</p> : result.status === 'unavailable'
      ? <p>Saved public certificate evidence is unavailable.</p> : result.status === 'no_records'
        ? <p>No matching public issuances were returned. {result.evidence_id !== undefined && evidence(result.evidence_id)}</p>
        : <ul className="record-list">{result.items?.map(item => <li key={value(item.id)}>
          <CertificateDetails item={item}>{evidence(Number(item.evidence_id))}</CertificateDetails>
        </li>)}</ul>}
  </div>
}

export function CertificateImport({ path, onSaved }: { path: string; onSaved: () => void }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const file = data.get('certificate')
    const source = String(data.get('source') ?? '').trim()
    const endpoint = localPath(path + '/certificates?source=' + encodeURIComponent(source))
    if (busy || !endpoint || !(file instanceof File)) return
    if (file.size > 32 * 1024) {
      setError('Choose a certificate no larger than 32 KiB.')
      return
    }
    setBusy(true)
    setError('')
    try {
      const response = await fetch(endpoint, { method: 'POST', mode: 'same-origin',
        headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ pem: await file.text() }) })
      const body = await response.json()
      if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Check the certificate and source label.')
      onSaved()
    } catch (issue) {
      setError(issue instanceof Error ? issue.message : 'Certificate import failed.')
    } finally {
      setBusy(false)
    }
  }
  return <form className="setup-form" onSubmit={submit}>
    <h3>Import a public certificate</h3>
    <p>Upload one PEM certificate with a DNS name in confirmed scope. Use a public certificate file.</p>
    <label htmlFor="certificate-source">Source label</label>
    <input id="certificate-source" name="source" maxLength={100} required disabled={busy} />
    <label htmlFor="certificate-file">Certificate file</label>
    <input id="certificate-file" name="certificate" type="file" accept=".pem,.crt,.cer" required disabled={busy} />
    <div><button className="button setup-action" disabled={busy}>{busy ? 'Importing…' : 'Import certificate'}</button></div>
    {error && <p role="alert">{error}</p>}
  </form>
}

export const certificateLimit = 'The dates describe the supplied certificate. Live deployment, trust, and revocation were not checked.'

export function PublicSubdomains({ result, evidence }: {
  result: Report['public_subdomains']; evidence: (id: number) => ReactNode
}) {
  return <div className="setup-form min-w-0 break-words">
    <p>Names observed in one page of public certificate records. Reachability and ownership are unverified.</p>
    {!result ? <p>No saved subdomain lookup.</p> : result.status === 'unavailable'
      ? <p>Saved subdomain evidence is unavailable.</p> : <>
        {result.status === 'no_records' ? <p>No matching subdomains were returned.</p>
          : <ul className="record-list">{result.names?.map(item => <li key={item.name}>{item.name}</li>)}</ul>}
        {result.evidence_id !== undefined && <details><summary>Evidence details</summary>
          <p>{result.source} · {date(result.retrieved_at)}</p>{evidence(result.evidence_id)}
        </details>}
      </>}
  </div>
}
