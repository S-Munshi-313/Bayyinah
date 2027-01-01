import { HeaderDetails, EvidenceCollection, headerLimit } from './http-headers'
import { InvestigationCoverage } from './investigation-coverage'

import { NetworkDetails, networkLimit, passiveNetworkUnavailable } from './network-evidence'
import { RegistrationHistory } from './registration-history'
import { RegistrationSummary } from './registration'
import { SavedAssessment, SoftwareApplicability } from './applicability'

import { DomainCollection } from './domain-collection'
import { DnsRecords } from './dns-records'
import { CertificateDetails, PublicCertificates, PublicSubdomains, certificateLimit } from './certificates'
import { InvestigationReport, NameserverHistory } from './report'
import { ArchiveAction, DeleteDraft, NewInvestigation, PermanentDelete, ScopeConfirmation } from './setup'
import { useCallback, useEffect, useState, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowDownToLine, Boxes, ClipboardList, FileText, FolderOpen, Globe2,
  House, Layers3, ListChecks, ShieldCheck, X, type LucideIcon,
} from 'lucide-react'
import { date, evidenceText, get, investigationsUrl, localPath, registrationLabel, value, type Entry, type Investigation, type Page, type Report } from './api'
import logo from './bayyinah-mark.png'
import './style.css'
import { DeskApp } from './desk/App'
import './domain.css'

type View = 'overview' | keyof Report['sections']
type Result<T> = { state: 'loading' } | { state: 'ready'; data: T } | { state: 'error'; message: string }
type EvidenceSelection = { href: string; label: string }

const views: { id: View; label: string; icon: LucideIcon }[] = [
  { id: 'overview', label: 'Overview', icon: House },
  { id: 'evidence', label: 'Evidence', icon: Layers3 },
  { id: 'observations', label: 'Observations', icon: ListChecks },
  { id: 'registrations', label: 'Registration', icon: FileText },
  { id: 'certificates', label: 'Certificates', icon: ShieldCheck },
  { id: 'http_headers', label: 'HTTP security headers', icon: ShieldCheck },
  { id: 'findings', label: 'Findings', icon: ShieldCheck },
]
const pageSize = 20

function useResource<T>(path?: string) {
  const [current, setCurrent] = useState<{ path: string; result: Result<T> }>()
  const [revision, setRevision] = useState(0)
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    get<T>(path, controller.signal)
      .then(data => setCurrent({ path, result: { state: 'ready', data } }))
      .catch(error => {
        if (!controller.signal.aborted) setCurrent({ path, result: { state: 'error', message: error.message } })
      })
    return () => controller.abort()
  }, [path, revision])
  const result: Result<T> = path && current?.path === path ? current.result : { state: 'loading' }
  const retry = useCallback(() => {
    setCurrent(undefined)
    setRevision(count => count + 1)
  }, [])
  return { result, retry }
}

function Load<T>({ resource, children }: {
  resource: ReturnType<typeof useResource<T>>
  children: (data: T) => ReactNode
}) {
  const { result, retry } = resource
  if (result.state === 'loading') return <p className="state" role="status">Loading records…</p>
  if (result.state === 'error') {
    return <div className="state" role="alert"><p>{result.message}</p><button className="button" onClick={retry}>Retry</button></div>
  }
  return children(result.data)
}

function Pager({ page, onChange }: { page: Page<unknown>; onChange: (skip: number) => void }) {
  if (page.total <= page.limit && page.skip === 0) return null
  return <div className="pager">
    <span>{page.total ? page.skip + 1 : 0}–{Math.min(page.skip + page.items.length, page.total)} of {page.total}</span>
    <div>
      <button className="button" disabled={page.skip === 0} onClick={() => onChange(Math.max(0, page.skip - page.limit))}>Previous</button>
      <button className="button" disabled={page.skip + page.limit >= page.total} onClick={() => onChange(page.skip + page.limit)}>Next</button>
    </div>
  </div>
}

function Tag({ text, tone = 'neutral' }: { text: string; tone?: 'neutral' | 'success' | 'warning' }) {
  return <span className={'tag ' + tone}>{text}</span>
}

function Finding({ item, onEvidence }: { item: Entry; onEvidence: (choice: EvidenceSelection) => void }) {
  const support = Array.isArray(item.support) ? item.support as Entry[] : []
  const verified = item.verification_status === 'rule_verified' && support.length > 0
  return <article className="finding">
    <div className="finding-title">
      <h3>{value(item.title)}</h3>
      <Tag text={verified ? 'Rule verified' : support.length === 0 ? 'Support missing' : 'Unverified'} tone={verified ? 'success' : 'warning'} />
    </div>
    {support.length > 0 && <p>{value(item.verification_reason)}</p>}
    <ul className="assertions">{support.map(entry => {
      const href = localPath(entry.evidence_href)
      const label = 'Evidence #' + value(entry.evidence_id)
      return <li key={value(entry.relationship_id)}>
        <span><code>{value(entry.subject)}</code> · <code>{value(entry.object)}</code></span>
        {href && <button className="text-button" onClick={() => onEvidence({ href, label })}>{label}</button>}
      </li>
    })}</ul>
  </article>
}

function EvidencePreview({ selection, onClose }: { selection?: EvidenceSelection; onClose: () => void }) {
  const detail = useResource<Entry>(selection?.href)
  return <section className="panel evidence-preview" aria-labelledby="evidence-heading">
    <div className="panel-head"><h2 id="evidence-heading" tabIndex={-1}>Evidence preview</h2>
      {selection && <button className="icon-button" onClick={onClose} aria-label="Close evidence preview"><X size={18} /></button>}
    </div>
    {!selection ? <p className="state">Select an evidence record to see its source and original payload.</p> :
      <Load resource={detail}>{item => {
        const payload = evidenceText(item)
        return <div className="evidence-content">
          <h3>{selection.label}</h3>
          <dl>
            <dt>Source</dt><dd>{value(item.source_label)}</dd>
            <dt>Recorded</dt><dd>{date(item.source_event_at)}</dd>
            <dt>Ingested</dt><dd>{date(item.ingested_at)}</dd>
            <dt>SHA-256</dt><dd><code>{value(item.payload_sha256)}</code></dd>
          </dl>
          <p className="metadata">Reliability: Not assessed</p>
          <div className="payload"><span>{item.collection && typeof item.collection === 'object' &&
            'payload_is_extract' in item.collection && item.collection.payload_is_extract ? 'Privacy-filtered extract' : 'Original payload'}</span>
            {payload !== undefined ? <pre tabIndex={0}><code>{payload}</code></pre> :
              <p>Payload cannot be displayed as UTF-8 text.</p>}
          </div>
        </div>
      }}</Load>}
  </section>
}

function investigationId() {
  const raw = new URLSearchParams(location.search).get('investigation')
  const id = Number(raw)
  return raw && /^[1-9][0-9]*$/.test(raw) && Number.isSafeInteger(id) ? id : undefined
}

function Workspace({ report, path, onSaved }: { report: Report; path: string; onSaved: () => void }) {
  const [view, setView] = useState<View>(() => {
    const section = new URLSearchParams(location.search).get('section')
    if (section === 'evidence') return 'evidence'
    if (section === 'http-headers') return 'http_headers'
    if (section === 'network-evidence') return 'network_evidence'
    return section === 'registration' ? 'registrations' : section === 'certificates' ? 'certificates' : 'overview'
  })
  const [offset, setOffset] = useState(0)
  const [createdAssessments, setCreatedAssessments] = useState(0)
  const [selection, setSelection] = useState<EvidenceSelection | undefined>(() => {
    const id = new URLSearchParams(location.search).get('evidence')
    if (id && /^[1-9][0-9]*$/.test(id) && Number.isSafeInteger(Number(id))) {
      return { href: path + '/evidence/' + id, label: 'Evidence #' + id }
    }
  })
  const section = view === 'overview' ? undefined : report.sections[view]
  const availableViews = views.filter(entry => entry.id === 'overview' || report.sections[entry.id])
  const pagePath = section && localPath(section.href)
  const records = useResource<Page<Entry>>(pagePath ? pagePath + '?skip=' + offset + '&limit=' + pageSize : undefined)

  function chooseView(next: View) {
    setView(next)
    setOffset(0)
  }

  function inspect(choice: EvidenceSelection) {
    setSelection(choice)
    requestAnimationFrame(() => document.getElementById('evidence-heading')?.focus())
  }

  function withEvidence(item: Entry, id: unknown) {
    const href = localPath(item.evidence_href ?? item.href) ?? path + '/evidence/' + value(id)
    return <><button className="text-button" onClick={() => inspect({ href, label: 'Evidence #' + value(id) })}>
      Evidence #{value(id)}
    </button>{Number.isSafeInteger(Number(id))&&Number(id)>0&&<a className="text-button" href={'?case=domain-'+path.split('/').pop()+'&source='+Number(id)}>Add to investigation</a>}</>
  }

  function rows(items: Entry[]) {
    if (items.length === 0) return <p className="state">No records in this section yet.</p>
    return <ul className="record-list">{items.map(item => {
      const key = value(item.id ?? item.evidence_id)
      if (view === 'network_evidence') return <li key={key}><NetworkDetails item={item}>
        {withEvidence(item, item.evidence_id)}
      </NetworkDetails></li>
      if (view === 'http_headers') return <li key={key}><HeaderDetails item={item}>
        {withEvidence(item, item.evidence_id)}
      </HeaderDetails></li>
      if (view === 'certificates') return <li key={key}>
        <CertificateDetails item={item}>{withEvidence(item, item.evidence_id)}</CertificateDetails>
      </li>
      if (view === 'software_assessments') return <li key={key}><SavedAssessment item={item}
        openEvidence={id => inspect({ href: path + '/evidence/' + id, label: 'Evidence #' + id })} /></li>
      const evidenceId = view === 'evidence' ? item.id : item.evidence_id
      let title = value(item.source_label)
      let metadata = date(item.source_event_at)
      if (view === 'registrations') {
        title = registrationLabel(item.field) + ' ? ' + value(item.value)
        metadata = date(item.observed_at) + ' ? ' + value(item.evidence_locator)
      }
      if (view === 'software_inventory') {
        title = value(item.product) + ' · ' + value(item.version, 'Version unknown')
        metadata = value(item.asset) + ' · ' + date(item.observed_at)
      }
      if (view === 'advisories') {
        title = value(item.cve_id)
        metadata = value(item.publication_status) + ' · Modified ' + date(item.modified_at)
      }
      if (view === 'observations') {
        title = item.predicate === 'has_nameserver' ? value(item.object, 'Nameserver unavailable') : value(item.predicate).replaceAll('_', ' ')
        if (['has_ipv4_address', 'has_ipv6_address', 'has_mail_exchanger', 'has_dns_alias'].includes(value(item.predicate))) {
          title += ' · ' + value(item.object)
        }
        metadata = date(item.observed_at) + ' · ' + value(item.evidence_locator)
      }
      return <li key={key}><div><h3>{title}</h3><p>{metadata}</p></div>{withEvidence(item, evidenceId)}</li>
    })}</ul>
  }

  const findingItems = report.sections.findings.items
  return <>
    <div className="workspace">
      <nav className="side-nav" aria-label="Investigation sections">
        {availableViews.map(({ id, label, icon: Icon }) =>
          <button key={id} aria-current={view === id ? 'page' : undefined} onClick={() => chooseView(id)}>
            <Icon size={18} aria-hidden="true" />{label}
          </button>)}
      </nav>
      <main id="workspace-main">
        <div className="case-header">
          <div>
            <p className="breadcrumbs">Investigations{report.investigation.display_number !== undefined && <> <span>/</span> {String(report.investigation.display_number).padStart(3, '0')}</>}</p>
            <h1>{report.investigation.root_domain}</h1>
            <div className="metadata">
              <Tag text={report.coverage.scope_confirmed ? 'Scope self-attested' : 'Scope unconfirmed'}
                tone={report.coverage.scope_confirmed ? 'success' : 'warning'} />
              {report.investigation.archived_at && <Tag text="Archived" />}
              {report.investigation.is_synthetic_demo && <Tag text="Synthetic demo" />}
              <span>{date(report.investigation.created_at)}</span>
            </div>
          </div>
          <div className="report-actions">
            <a className="button" href={'?investigation=' + report.investigation.id + '&view=report'}>
              <FileText size={17} aria-hidden="true" /> View report
            </a>
            <a className="button download" href={path + '/report?download=true'}>
              <ArrowDownToLine size={17} aria-hidden="true" /> Download report
            </a>
          </div>
        </div>

        {!report.coverage.scope_confirmed && (
          <ScopeConfirmation path={path} domain={report.investigation.root_domain} />
        )}

        {view === 'overview' && <>
          <section className="panel scope-setup">
            <div className="panel-head"><h2>Investigation coverage</h2></div>
            <InvestigationCoverage report={report} />
          </section>
          {report.coverage.scope_confirmed && !report.investigation.archived_at &&
            <DomainCollection path={path} id={report.investigation.id} onSaved={onSaved} />}
          {(report.public_subdomains || new URLSearchParams(location.search).get('source') === 'subdomains') &&
            <section className="panel" aria-label="Subdomain intelligence">
              <div className="panel-head"><h2>Subdomain intelligence</h2></div>
              <PublicSubdomains result={report.public_subdomains} evidence={id => withEvidence({}, id)} />
            </section>}
          {report.dns_records && <section className="panel scope-setup" aria-label="DNS intelligence">
            <div className="panel-head"><h2>DNS intelligence</h2></div>
            <DnsRecords rows={report.dns_records} id={report.investigation.id}
              onEvidence={id => inspect({ href: path + '/evidence/' + id, label: 'Evidence #' + id })} />
          </section>}
          {report.nameserver_comparison && <section className="panel scope-setup">
            <div className="panel-head"><h2>Nameserver history</h2></div>
            <NameserverHistory comparison={report.nameserver_comparison} id={report.investigation.id} />
          </section>}
          <div className="summary">
            {availableViews.filter(entry => entry.id !== 'overview').map(({ id, label, icon: Icon }) => {
              if (id === 'overview') return null
              return <button key={id} onClick={() => chooseView(id)}>
                <Icon size={21} aria-hidden="true" />
                <span>{label}<strong>{id === 'software_assessments'
                  ? (report.sections[id]?.total ?? 0) + createdAssessments : report.sections[id]?.total}</strong></span>
              </button>
            })}
          </div>
          {!report.coverage.has_evidence && <p className="notice">This investigation has no saved evidence yet.</p>}
          {report.coverage.unsupported_findings_included > 0 &&
            <p className="notice warning">Some findings are missing supporting records.</p>}
        </>}

        <div className="detail-grid">
          <section className="panel">
            <div className="panel-head">
              <h2>{view === 'overview' ? 'Findings' : views.find(entry => entry.id === view)?.label}</h2>
              {view === 'overview' && report.sections.findings.truncated &&
                <button className="text-button" onClick={() => chooseView('findings')}>Browse all</button>}
            </div>
            {view === 'overview' && (findingItems.length
              ? findingItems.map(item => <Finding key={value(item.id)} item={item} onEvidence={inspect} />)
              : <p className="state">No findings recorded.</p>)}

            {view === 'software_inventory' && report.sections.software_inventory.total === 0 &&
              <p className="state">Software inventory is unavailable for this investigation. No authorized inventory source has supplied records.</p>}
            {view === 'network_evidence' && <>
              <p className="state">{networkLimit}</p>
              <p className="state">{passiveNetworkUnavailable}</p>
              {!!section?.total && <h3 className="state">Previously saved assessment records</h3>}
            </>}
            {view === 'http_headers' && <>
              <p className="state">{headerLimit}</p>
              {!!section?.items.length && <><h3 className="state">Latest assessment</h3>{rows(section.items.slice(0, 1))}</>}
              {report.http_headers_unavailable_reason ? <p className="state">{report.http_headers_unavailable_reason}</p> : <EvidenceCollection path={path} resource="http-headers" label="Assess HTTP headers" onSaved={() => {
                const url = new URL(location.href)
                url.searchParams.set('section', 'http-headers')
                history.replaceState(null, '', url)
                onSaved()
              }} />}
            </>}
            {view === 'certificates' && <>
              {report.coverage.scope_confirmed && !report.investigation.archived_at && <DomainCollection
                path={path} id={report.investigation.id} certificates onSaved={() => {
                  const url = new URL(location.href)
                  url.searchParams.set('section', 'certificates')
                  history.replaceState(null, '', url)
                  onSaved()
                }} />}
              <PublicCertificates result={report.public_certificates} evidence={id => withEvidence({}, id)} />
              <p className="state">{certificateLimit}</p>

            </>}
            {view === 'registrations' && report.registration_summary && <>
              <RegistrationSummary data={report.registration_summary} id={report.investigation.id}
                onEvidence={id => inspect({ href: path + '/evidence/' + id, label: 'Evidence #' + id })} />
              {report.coverage.scope_confirmed && !report.investigation.archived_at && <>
                <p className="state"><a className="text-button" href={'?investigation=' + report.investigation.id + '&source=rdap'}>Open live RDAP lookup</a> · Exact .com and .net domains when enabled.</p>

              </>}
            </>}
            {view === 'registrations' && report.registration_comparison && <section aria-label="Registration history">
              <div className="panel-head"><h3>Registration history</h3></div>
              <RegistrationHistory comparison={report.registration_comparison} id={report.investigation.id}
                onEvidence={(id, href) => inspect({ href: localPath(href) ?? path + '/evidence/' + id, label: 'Evidence #' + id })} />
            </section>}
            {view !== 'overview' && <Load resource={records}>{page => <>
              {view === 'findings' ? <FindingPage page={page} path={path} onEvidence={inspect} />
                : view === 'http_headers' && page.total > 1 ? <details className="setup-form" open={page.skip > 0 || undefined}>
                  <summary>Previous assessments ({page.total - 1})</summary>
                  {rows(page.skip === 0 ? page.items.slice(1) : page.items)}
                  <Pager page={page} onChange={setOffset} />
                </details>
                : view === 'http_headers' && page.total === 1 ? null
                : view === 'registrations' ? <details className="setup-form"><summary>Saved registration observations</summary>{rows(page.items)}
                  <Pager page={page} onChange={setOffset} /></details> : rows(page.items)}
              {view === 'software_inventory' && report.coverage.scope_confirmed && !report.investigation.archived_at &&
                page.items.length > 0 && <SoftwareApplicability key={page.skip} items={page.items} path={path}
                  onCreated={() => setCreatedAssessments(count => count + 1)}
                  openEvidence={id => inspect({ href: path + '/evidence/' + id, label: 'Evidence #' + id })} />}
              {view !== 'registrations' && view !== 'http_headers' && <Pager page={page} onChange={setOffset} />}
            </>}</Load>}
          </section>
          <EvidencePreview selection={selection} onClose={() => setSelection(undefined)} />
        </div>
      </main>
    </div>
  </>
}

function FindingPage({ page, path, onEvidence }: {
  page: Page<Entry>; path: string; onEvidence: (selection: EvidenceSelection) => void
}) {
  if (page.items.length === 0) return <p className="state">No findings recorded.</p>
  return page.items.map(item => <FindingDetail key={value(item.id)}
    path={path} id={value(item.id)} onEvidence={onEvidence} />)
}

function FindingDetail({ path, id, onEvidence }: {
  path: string; id: string; onEvidence: (selection: EvidenceSelection) => void
}) {
  const detail = useResource<Entry>(path + '/findings/' + id)
  return <Load resource={detail}>{item => {
    const support = Array.isArray(item.support) ? (item.support as Entry[]).map(entry => ({
      ...entry, evidence_href: path + '/evidence/' + value(entry.evidence_id),
    })) : []
    return <Finding item={{ ...item, support }} onEvidence={onEvidence} />
  }}</Load>
}

function Investigation({ id }: { id: number }) {
  const path = investigationsUrl + '/' + id
  const report = useResource<Report>(path + '/report')
  const showReport = new URLSearchParams(location.search).get('view') === 'report'
  return <Load resource={report}>{data => showReport
    ? <InvestigationReport report={data} path={path} />
    : <Workspace key={id} report={data} path={path} onSaved={report.retry} />}</Load>
}

function InvestigationList({ reports = false }: { reports?: boolean }) {
  const [skip, setSkip] = useState(0)
  const archived = new URLSearchParams(location.search).get('archived') === '1'
  const activeHref = reports ? '?view=reports' : '?domains=1'
  const archiveHref = reports ? '?view=reports&archived=1' : '?archived=1'
  const investigations = useResource<Page<Investigation>>(
    investigationsUrl + '/?skip=' + skip + '&limit=' + pageSize + '&archived=' + archived,
  )
  return <main className="investigation-list" id="workspace-main">
    <div className="domain-kicker">DOMAIN RESEARCH</div>
    <div className="list-heading">
      <h1>{reports ? (archived ? 'Archived reports' : 'Reports') :
        archived ? 'Archived investigations' : 'Domain investigations'}</h1>
      <div className="setup-actions">
        <a className="button" href={archived ? activeHref : archiveHref}>
          {archived ? (reports ? 'Active reports' : 'Active investigations') : 'View archive'}
        </a>
        {!reports && !archived && <a className="button setup-action" href="?new=1">New investigation</a>}
      </div>
    </div>
    {!reports && !archived && <p className="metadata mb-4">
      To permanently delete a scope-confirmed investigation, archive it first, then open View archive.
    </p>}
    <section className="panel"><Load resource={investigations}>{page => <>
      {page.items.length === 0 ? <div className="state empty">
        <FolderOpen aria-hidden="true" />
        <h2>{reports ? 'No reports in this list' : archived ? 'No archived investigations' : 'No saved investigations'}</h2>
        {!archived && (reports
          ? <p><a className="text-button" href="?domains=1">Open domain investigations</a> to create a draft.</p>
          : <p>Start a new investigation to record its domain and scope.</p>)}
      </div> : <ul className="record-list">
        {page.items.map(item => <li key={item.id}>
          <a className="investigation-link"
            href={'?investigation=' + item.id + (reports ? '&view=report' : '')}>{item.root_domain}</a>
          <div className="metadata">
            <Tag text={item.status === 'ready' ? 'Scope self-attested' : 'Draft'}
              tone={item.status === 'ready' ? 'success' : 'neutral'} />
            {item.is_synthetic_demo && <Tag text="Synthetic demo" />}
            <span>{date(item.created_at)}</span>
            {reports
              ? <a className="button" href={investigationsUrl + '/' + item.id + '/report?download=true'}
                  aria-label={'Download JSON report for ' + item.root_domain}>Download JSON</a>
              : item.status === 'draft'
                ? <DeleteDraft investigation={item} />
                : <>
                  <ArchiveAction investigation={item} archived={archived} />
                  {archived && <PermanentDelete investigation={item} />}
                </>}
          </div>
        </li>)}
      </ul>}
      <Pager page={page} onChange={setSkip} />
    </>}</Load></section>
  </main>
}

function App() {
  const id = investigationId()
  const query = new URLSearchParams(location.search)
  const reports = query.get('view') === (id ? 'report' : 'reports')
  if (!id && !reports && !query.has('domains') && !query.has('new') && !query.has('archived')) {
    return <DeskApp />
  }
  return <div className="app-shell">
    <header className="topbar">
      <a className="brand" href="/workspace/">
        <img src={logo} alt="" />
        <span><strong>Bayyinah</strong><small>Evidence. Clarity. Truth.</small></span>
      </a>
      <nav className="workspace-nav" aria-label="Workspace">
        <a href="/workspace/" className="top-link"><House size={17} /> Investigations</a>
        <a href="?domains=1" aria-current={!reports?"page":undefined} className="top-link"><Globe2 size={17} /> Domain research</a>
        <a href="?view=reports" aria-current={reports?"page":undefined} className="top-link"><FileText size={17} /> Domain reports</a>
      </nav>
    </header>
    <div className="girih-background" aria-hidden="true" />
    {id ? <Investigation id={id} /> :
      query.get('new') === '1' ? <NewInvestigation /> : <InvestigationList reports={reports} />}
  </div>
}

createRoot(document.getElementById('root')!).render(<App />)
