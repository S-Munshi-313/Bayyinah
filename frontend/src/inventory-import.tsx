import { useState, type FormEvent } from 'react'
import { localPath } from './api'

type ImportSummary = {
  evidence_id: number
  observation_count: number
  payload_sha256: string
  duplicate: boolean
  duplicate_entries: number
}

export function InventoryImport({ path, id, onImported }: { path: string; id: number; onImported: () => void }) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [summary, setSummary] = useState<ImportSummary>()

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const file = new FormData(form).get('inventory')
    const endpoint = localPath(path + '/software-inventory')
    if (pending || !endpoint || !(file instanceof File) || !file.size) return

    setPending(true)
    setError('')
    setSummary(undefined)
    try {
      const response = await fetch(endpoint, {
        method: 'POST', mode: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': crypto.randomUUID() },
        body: file,
      })
      if (!response.ok) {
        const body = await response.json().catch(() => null)
        throw new Error(typeof body?.detail === 'string' ? body.detail : 'The inventory could not be imported.')
      }
      setSummary(await response.json() as ImportSummary)
      form.reset()
      onImported()
    } catch (issue) {
      setError(issue instanceof TypeError
        ? 'Connection interrupted. You can retry the same file.'
        : issue instanceof Error ? issue.message : 'The inventory could not be imported.')
    } finally {
      setPending(false)
    }
  }

  return <form className="setup-form" onSubmit={submit} aria-busy={pending}>
    <h3>Import software inventory</h3>
    <label htmlFor="inventory-file">Inventory JSON file</label>
    <input id="inventory-file" name="inventory" type="file" accept=".json,application/json"
      aria-describedby="inventory-help" required disabled={pending} />
    <p id="inventory-help">Use assets in the confirmed domain scope. The file is retained as evidence, so omit private information and secrets.</p>
    <details>
      <summary>Example JSON format</summary>
      <pre className="scope-domain whitespace-pre-wrap">{JSON.stringify({
        observed_at: '2026-01-01T00:00:00Z',
        software: [{ asset: 'example.test', vendor: 'Example', product: 'Example App', version: '2.4.1' }],
      }, null, 2)}</pre>
    </details>
    <div className="setup-actions"><button className="button setup-action" disabled={pending}>{pending ? 'Importing…' : 'Import inventory'}</button></div>
    {error && <p className="setup-error" role="alert">{error}</p>}
    {summary && <div role="status">
      <p>{summary.duplicate ? 'Identical inventory already saved.' : 'Inventory saved.'} {summary.observation_count} software observations.</p>
      {summary.duplicate_entries > 0 && <p>Duplicate entries skipped: {summary.duplicate_entries}.</p>}
      <p className="scope-domain">SHA-256 <code>{summary.payload_sha256}</code></p>
      <a className="text-button" href={'?investigation=' + id + '&evidence=' + summary.evidence_id}>Open evidence #{summary.evidence_id}</a>
    </div>}
  </form>
}
