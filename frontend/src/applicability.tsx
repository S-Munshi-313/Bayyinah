import { useEffect, useState, type FormEvent } from 'react'
import { advisorySyncUrl, date, localPath, value, type Entry } from './api'

type Revision = { id: number; cve_id: string; modified_at: string; status: string; page_id: number; entry_index: number }
type Assessment = {
  status: 'applicable' | 'potentially_applicable' | 'not_applicable' | 'insufficient_evidence'
  reason: string; rule: string; confidence: string; identity: string
  software: { asset: string; product: string; version: string | null }
  inventory: { evidence_id: number; pointer: string }
  advisory: { cve_id: string; page_id: number; pointer: string }
}
const labels = {
  applicable: 'Applicable', potentially_applicable: 'Potentially applicable',
  not_applicable: 'Not applicable', insufficient_evidence: 'Insufficient evidence',
}

export function SavedAssessment({ item, openEvidence }: { item: Entry; openEvidence?: (id: number) => void }) {
  const result = item.result as Assessment
  if (!result) return null
  const evidenceId = result.inventory.evidence_id
  const inventoryHref = '?investigation=' + value(item.investigation_id) + '&evidence=' + evidenceId
  return <div>
    {openEvidence&&<a className="text-button" href={'?case=domain-'+value(item.investigation_id)+'&source='+evidenceId+'&assessment='+value(item.id)}>Add to investigation</a>}
    <h3>{result.advisory.cve_id} · {labels[result.status]}</h3>
    <p>{result.software.product} · {result.software.version ?? 'Version unknown'} · {result.software.asset}</p>
    <p>{result.reason}</p>
    <p>Applicability does not establish exploitability.</p>
    <p>{result.identity} · {result.rule} · {date(item.saved_at)} · Confidence {result.confidence}</p>
    <p>{openEvidence
      ? <button className="text-button" onClick={() => openEvidence(evidenceId)}>Inventory evidence</button>
      : <a href={inventoryHref}>Inventory evidence</a>} · {result.inventory.pointer}</p>
    <p><a href={advisorySyncUrl + '/pages/' + result.advisory.page_id}>Download advisory evidence</a> · {result.advisory.pointer}</p>
  </div>
}

export function SoftwareApplicability({ items, path, openEvidence, onCreated }: {
  items: Entry[]; path: string; openEvidence: (id: number) => void; onCreated: () => void
}) {
  const [search, setSearch] = useState({ cve: '' })
  const [revisions, setRevisions] = useState<Revision[]>()
  const [revisionId, setRevisionId] = useState('')
  const [loadError, setLoadError] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<Assessment>()
  const [saved, setSaved] = useState(false)
  const revision = revisions?.find(item => String(item.id) === revisionId)

  useEffect(() => {
    const controller = new AbortController()
    const suffix = search.cve ? '?cve_id=' + encodeURIComponent(search.cve) : ''
    void fetch(advisorySyncUrl + '/revisions' + suffix, { signal: controller.signal, mode: 'same-origin' })
      .then(response => {
        if (!response.ok) throw new Error('Could not load saved revisions. Check the local advisory catalog.')
        return response.json() as Promise<Revision[]>
      })
      .then(setRevisions)
      .catch(issue => { if (!controller.signal.aborted) setLoadError(issue.message) })
    return () => controller.abort()
  }, [search])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const saving = (event.nativeEvent as SubmitEvent).submitter?.getAttribute('value') === 'save'
    const endpoint = localPath(path + (saving ? '/software-assessments' : '/software-applicability'))
    if (!endpoint || busy || !revision) return
    const data = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    if (!saving) {
      setResult(undefined)
      setSaved(false)
    }
    try {
      const response = await fetch(endpoint, {
        method: 'POST', mode: 'same-origin', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          inventory_id: Number(data.get('inventory')), revision_id: revision.id,
          part: data.get('part'), vendor: data.get('vendor'), product: data.get('product'),
          identity_confirmed: data.has('confirmed'),
        }),
      })
      const body = await response.json()
      if (!response.ok) throw new Error(typeof body.detail === 'string' ? body.detail : 'Check the selected records and CPE fields.')
      setResult(saving ? body.result : body)
      setSaved(saving)
      if (saving && response.status === 201) onCreated()
    } catch (issue) {
      setError(issue instanceof Error ? issue.message : 'The assessment could not be completed.')
    } finally {
      setBusy(false)
    }
  }

  return <section className="setup-form" aria-labelledby="applicability-heading">
    <h3 id="applicability-heading">Assess advisory applicability</h3>
    <p>Compare one inventory entry with one saved NVD revision. Applicability does not establish exploitability.</p>
    <form className="setup-form" onSubmit={event => {
      event.preventDefault()
      const next = String(new FormData(event.currentTarget).get('cve') ?? '').trim().toUpperCase()
      setRevisions(undefined)
      setRevisionId('')
      setLoadError('')
      setResult(undefined)
      setError('')
      setSearch({ cve: next })
    }}>
      <label htmlFor="assessment-cve">Find a saved CVE</label>
      <input id="assessment-cve" name="cve" pattern="[Cc][Vv][Ee]-[0-9]{4}-[0-9]{4,23}" placeholder="Leave blank for recent revisions" />
      <div className="setup-actions"><button className="button" disabled={busy}>Find revisions</button></div>
    </form>
    {loadError && <p role="alert">{loadError}</p>}
    {!revisions && !loadError && <p role="status">Loading saved revisions…</p>}
    {revisions?.length === 0 && <p role="status">No matching revisions. Browse or sync the <a className="text-button" href="?view=advisory-sync">advisory catalog</a>.</p>}
    {!!revisions?.length && <form className="setup-form" onSubmit={submit} onChange={() => setResult(undefined)} aria-busy={busy}>
      <fieldset className="setup-form" disabled={busy}>
        <label htmlFor="assessment-inventory">Inventory entry on this page</label>
        <select id="assessment-inventory" name="inventory" required defaultValue="">
          <option value="" disabled>Select inventory entry</option>
          {items.map(item => <option key={value(item.id)} value={value(item.id)}>
            {value(item.product)} · {value(item.version, 'Version unknown')} · {value(item.asset)}
          </option>)}
        </select>
        <label htmlFor="assessment-revision">Advisory revision</label>
        <select id="assessment-revision" required value={revisionId} onChange={event => setRevisionId(event.target.value)}>
          <option value="" disabled>Select advisory revision</option>
          {revisions.map(item => <option key={item.id} value={item.id}>
            {item.cve_id} · {date(item.modified_at)} · {item.status} · Revision {item.id}
          </option>)}
        </select>
        {revision && <p><a className="text-button" href={advisorySyncUrl + '/pages/' + revision.page_id}>Download selected revision evidence</a>
          {' · '} /vulnerabilities/{revision.entry_index}/cve</p>}
        <label htmlFor="assessment-part">CPE product type</label>
        <select id="assessment-part" name="part">
          <option value="a">Application</option><option value="o">Operating system</option><option value="h">Hardware</option>
        </select>
        <label htmlFor="assessment-vendor">CPE vendor</label>
        <input id="assessment-vendor" name="vendor" required maxLength={100} autoComplete="off" />
        <label htmlFor="assessment-product">CPE product</label>
        <input id="assessment-product" name="product" required maxLength={100} autoComplete="off" />
        <label className="setup-check"><input type="checkbox" name="confirmed" required /> I confirm this CPE identity corresponds to the selected inventory entry.</label>
        <div className="setup-actions">
          <button className="button setup-action">{busy ? 'Working…' : 'Assess applicability'}</button>
          {result && !saved && <button className="button" value="save">Save assessment</button>}
        </div>
      </fieldset>
    </form>}
    {error && <p role="alert">{error}</p>}
    {result && <div role="status">
      {saved && <p>Assessment saved to the investigation report.</p>}
      <h4>{labels[result.status]}</h4>
      <p>{result.reason}</p>
      <p>Confirmed identity {result.identity} · Confidence {result.confidence} · Rule {result.rule}</p>
      <p><button className="text-button" onClick={() => openEvidence(result.inventory.evidence_id)}>View inventory evidence</button> · {result.inventory.pointer}</p>
      <p><a className="text-button" href={advisorySyncUrl + '/pages/' + result.advisory.page_id}>
        Download {result.advisory.cve_id} evidence</a> · {result.advisory.pointer}</p>
    </div>}
  </section>
}
