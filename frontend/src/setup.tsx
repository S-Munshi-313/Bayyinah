import { useId, useRef, useState, type FormEvent } from 'react'
import { deleteDraft, investigationsUrl, permanentlyDeleteInvestigation, postSetup, setInvestigationArchive, type Investigation } from './api'

function submitError(error: unknown): string {
  return error instanceof TypeError
    ? 'Connection interrupted. Check the saved investigations before submitting again.'
    : error instanceof Error ? error.message : 'The setup request failed.'
}

export function NewInvestigation() {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const data = new FormData(event.currentTarget)
    setError('')
    setPending(true)
    try {
      const draft = await postSetup<Investigation>(investigationsUrl + '/', {
        domain: String(data.get('domain') ?? '').trim(),
      })
      location.assign('?investigation=' + draft.id)
    } catch (problem) {
      setError(submitError(problem))
      setPending(false)
    }
  }

  return <main className="investigation-list" id="workspace-main">
    <h1>New investigation</h1>
    <section className="panel setup-panel">
      <form className="setup-form" onSubmit={submit} aria-busy={pending}>
        <label htmlFor="setup-domain">Domain name</label>
        <input id="setup-domain" name="domain" type="text" maxLength={254} required
          autoCapitalize="none" spellCheck={false} aria-describedby="domain-help" />
        <p id="domain-help">Enter the domain only, for example <code>example.test</code>. You’ll review its scope after saving the draft.</p>
        {error && <p className="setup-error" role="alert">{error}</p>}
        <div className="setup-actions">
          <button className="button setup-action" disabled={pending}>{pending ? 'Saving draft…' : 'Save draft'}</button>
          <a href="?domains=1" className="button">Cancel</a>
        </div>
      </form>
    </section>
  </main>
}

export function ScopeConfirmation({ path, domain }: { path: string; domain: string }) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending) return
    const data = new FormData(event.currentTarget)
    setError('')
    setPending(true)
    try {
      await postSetup(path + '/scope-confirmation', {
        include_subdomains: data.has('include_subdomains'),
        operator_label: String(data.get('operator_label') ?? '').trim(),
        authorization_reference: String(data.get('authorization_reference') ?? '').trim(),
      })
      location.reload()
    } catch (problem) {
      setError(submitError(problem))
      setPending(false)
    }
  }

  return <section className="panel setup-panel scope-setup" aria-labelledby="scope-setup-heading">
    <div className="panel-head"><h2 id="scope-setup-heading">Confirm investigation scope</h2></div>
    <form className="setup-form" onSubmit={submit} aria-busy={pending}>
      <p>Review the saved domain: <strong className="scope-domain">{domain}</strong>. Scope is recorded as self-attested and cannot be changed after confirmation.</p>
      <label className="setup-check"><input type="checkbox" name="include_subdomains" /> Include subdomains</label>
      <label htmlFor="setup-operator">Operator label</label>
      <input id="setup-operator" name="operator_label" maxLength={100} required />
      <label htmlFor="setup-reference">Authorization reference</label>
      <input id="setup-reference" name="authorization_reference" maxLength={500} required aria-describedby="reference-help" />
      <p id="reference-help">Enter a ticket number or other short reference. If you have no reference to cite, enter <code>N/A</code>.</p>
      <label className="setup-check"><input type="checkbox" name="authorized" required /> I confirm I’m authorized for this scope.</label>
      {error && <p className="setup-error" role="alert">{error}</p>}
      <div className="setup-actions">
        <button className="button setup-action" disabled={pending}>{pending ? 'Confirming…' : 'Confirm scope'}</button>
        <a className="button" href="?domains=1">Finish later</a>
      </div>
    </form>
  </section>
}


export function DeleteDraft({ investigation }: { investigation: Investigation }) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  async function remove() {
    if (pending || !window.confirm('Permanently delete the draft for ' + investigation.root_domain + '?')) return
    setError('')
    setPending(true)
    try {
      await deleteDraft(investigation)
      location.assign('/workspace/?domains=1')
    } catch (problem) {
      setError(submitError(problem))
      setPending(false)
    }
  }

  return <div className="draft-action">
    <button className="button delete-draft" type="button" disabled={pending} onClick={remove}
      aria-label={'Delete draft for ' + investigation.root_domain}>
      {pending ? 'Deleting?' : 'Delete draft'}
    </button>
    {error && <p className="setup-error" role="alert">{error}</p>}
  </div>
}


export function ArchiveAction({ investigation, archived }: { investigation: Investigation; archived: boolean }) {
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const action = archived ? 'Restore' : 'Archive'

  async function update() {
    if (pending) return
    setPending(true)
    setError('')
    try {
      await setInvestigationArchive(investigation.id, !archived)
      location.assign(archived ? '/workspace/?archived=1' : '/workspace/?domains=1')
    } catch (problem) {
      setError(submitError(problem))
      setPending(false)
    }
  }

  return <div className="draft-action">
    <button type="button" className="button" disabled={pending} onClick={update}
      aria-label={action + ' investigation for ' + investigation.root_domain}>
      {pending ? (archived ? 'Restoring?' : 'Archiving?') : action}
    </button>
    {error && <p role="alert">{error}</p>}
  </div>
}


export function PermanentDelete({ investigation }: { investigation: Investigation }) {
  const dialog = useRef<HTMLDialogElement>(null)
  const heading = useId()
  const input = useId()
  const [typed, setTyped] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (pending || typed !== investigation.root_domain) return
    setPending(true)
    setError('')
    try {
      await permanentlyDeleteInvestigation(investigation.id, typed)
      location.assign('/workspace/?archived=1')
    } catch (problem) {
      setError(submitError(problem))
      setPending(false)
    }
  }

  return <div className="draft-action">
    <button className="button delete-draft" type="button" onClick={() => dialog.current?.showModal()}
      aria-label={'Delete permanently: ' + investigation.root_domain}>Delete permanently</button>
    <dialog ref={dialog} className="panel deletion-dialog" aria-labelledby={heading}
      onCancel={event => { if (pending) event.preventDefault() }}
      onClose={() => { setTyped(''); setError('') }}>
      <div className="panel-head"><h2 id={heading}>Permanently delete investigation</h2></div>
      <form className="setup-form" onSubmit={submit} aria-busy={pending}>
        <p>This removes the investigation, saved evidence and findings. It cannot be restored from the archive.</p>
        <label htmlFor={input}>Type <strong className="scope-domain">{investigation.root_domain}</strong> to confirm</label>
        <input id={input} value={typed} onChange={event => setTyped(event.target.value)}
          autoCapitalize="none" spellCheck={false} maxLength={253} required disabled={pending} />
        {error && <p className="setup-error" role="alert">{error}</p>}
        <div className="setup-actions">
          <button className="button delete-draft" disabled={pending || typed !== investigation.root_domain}>
            {pending ? 'Deleting?' : 'Delete permanently'}
          </button>
          <button className="button" type="button" disabled={pending} onClick={() => dialog.current?.close()}>Cancel</button>
        </div>
      </form>
    </dialog>
  </div>
}
