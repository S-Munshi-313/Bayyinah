import type { ReactNode } from 'react'
import logo from './bayyinah-mark.png'
import { InvestigationCoverage } from './investigation-coverage'
import { HeaderDetails, headerLimit } from './http-headers'
import { NetworkDetails, networkLimit, passiveNetworkUnavailable } from './network-evidence'
import { ArrowDownToLine, Printer } from 'lucide-react'
import { SavedAssessment } from './applicability'
import { RegistrationHistory } from './registration-history'
import { RegistrationSummary } from './registration'
import { DnsRecords } from './dns-records'
import { CertificateDetails, PublicCertificates, PublicSubdomains, certificateLimit } from './certificates'
import { date, registrationLabel, value, type Entry, type NameserverComparison, type Report, type Section } from './api'

function EvidenceReference({ id }: { id: unknown }) {
  const label = 'Evidence #' + value(id)
  const investigation = new URLSearchParams(location.search).get('investigation')
  return typeof id === 'number' && Number.isSafeInteger(id) && id > 0
    ? <a href={'?investigation=' + investigation + '&evidence=' + id}>{label}</a>
    : <span>Evidence reference unavailable</span>
}

function ReportSection({ title, section, children }: {
  title: string; section: Section; children: ReactNode
}) {
  return <section className={'report-section' + (section.items.length ? '' : ' report-empty-section')}>
    <h2>{title}</h2>
    {section.truncated && <p className="report-notice">Showing {section.items.length} of {section.total} records.</p>}
    {section.items.length ? <ul className="report-records">{children}</ul> : <p>No records in this section.</p>}
  </section>
}

function ReportFinding({ finding }: { finding: Entry }) {
  const support = Array.isArray(finding.support) ? finding.support as Entry[] : []
  return <li>
    <h3>{value(finding.title)}</h3>
    {support.length === 0
      ? <p>Supporting evidence unavailable.</p>
      : <>
        <p>{finding.verification_status === 'rule_verified' ? 'Rule verified' : 'Unverified'} · {value(finding.verification_reason)}</p>
        <ul className="report-references">{support.map((item, index) => <li key={index}>
          <EvidenceReference id={item.evidence_id} /> · {value(item.subject)} · {value(item.object)} · {date(item.observed_at)}
        </li>)}</ul>
      </>}
  </li>
}

export function NameserverHistory({ comparison, id }: { comparison: NameserverComparison; id: number }) {
  return <div className="setup-form">
    <p>Latest two successful nameserver answers from {comparison.source_label}.</p>
    <p>Previous ? {date(comparison.previous.retrieved_at)} ? <a className="text-button" href={'?investigation=' + id + '&evidence=' + comparison.previous.evidence_id}>Evidence #{comparison.previous.evidence_id}</a></p>
    <p>Latest ? {date(comparison.current.retrieved_at)} ? <a className="text-button" href={'?investigation=' + id + '&evidence=' + comparison.current.evidence_id}>Evidence #{comparison.current.evidence_id}</a></p>
    {!comparison.added.length && !comparison.removed.length && <p>No nameserver changes between these snapshots.</p>}
    {comparison.added.length > 0 && <p className="scope-domain">Added to the answer: <code>{comparison.added.join(', ')}</code></p>}
    {comparison.removed.length > 0 && <p className="scope-domain">No longer in the answer: <code>{comparison.removed.join(', ')}</code></p>}
  </div>
}

export function InvestigationReport({ report, path }: { report: Report; path: string }) {
  const { investigation, coverage, sections } = report
  const { scope } = investigation

  return <main className="investigation-list report-page" id="workspace-main">
    <div className="report-toolbar report-screen-only">
      <a className="button" href={'?investigation=' + investigation.id}>Back to investigation</a>
      <div className="report-actions">
        <a className="button" href={path + '/report?download=true'}><ArrowDownToLine size={17} aria-hidden="true" /> Download JSON</a>
        <button className="button setup-action" onClick={() => window.print()}><Printer size={17} aria-hidden="true" /> Print or save PDF</button>
      </div>
    </div>
    <article className="report-document">
      <header className="report-cover">
        <img className="report-brand" src={logo} alt="Bayyinah" />
        <p className="report-kicker">Bayyinah · Investigation report</p>
        <h1>{investigation.root_domain}</h1>
        <p>{investigation.display_number !== undefined ? 'Investigation ' + String(investigation.display_number).padStart(3, '0') : 'Investigation'} · Generated {date(report.generated_at)}</p>
        {investigation.is_synthetic_demo && <p className="report-notice">Synthetic demo data</p>}
      </header>

      <section className="report-section report-executive">
        <h2>Executive summary</h2>
        <p>{sections.evidence.total} evidence records · {sections.findings.total} findings · {sections.software_assessments?.total ?? 0} saved software assessments</p>
        {scope ? <p>Self-attested scope for <strong>{scope.authorized_domain}</strong>. Subdomains {scope.include_subdomains ? 'included' : 'excluded'}.</p> : <p>Scope unconfirmed. This investigation is a draft.</p>}
        {report.latest_domain_run && <p className="report-notice">
          Latest domain collection: one {report.latest_domain_run.operation} for {investigation.root_domain} through {report.latest_domain_run.source_label}.
          {' '}Recorded status: {report.latest_domain_run.status.replaceAll('_', ' ')}.
        </p>}
        {!coverage.has_evidence && <p className="report-notice">No evidence has been saved.</p>}
        {coverage.sections_truncated && <p className="report-notice">Some sections are partial. The counts below show how many records are included.</p>}
        {coverage.unsupported_findings_included > 0 && <p className="report-notice">Some findings have missing supporting records.</p>}
        <InvestigationCoverage report={report} />
      </section>
      <section className="report-section">
        <h2>Methodology and limitations</h2>
        <p>Bayyinah assembles this report from saved investigation evidence. Public records, supplied assessments, and software applicability results describe their recorded scope and time. Coverage varies by source and by what was collected.</p>
      </section>

      <ReportSection title="Findings" section={sections.findings}>
        {sections.findings.items.map(item => <ReportFinding key={value(item.id)} finding={item} />)}
      </ReportSection>

      {report.dns_records && <section className="report-section">
        <h2>DNS intelligence</h2>
        <DnsRecords rows={report.dns_records} id={investigation.id} />
      </section>}
      {report.nameserver_comparison && <section className="report-section">
        <h2>Nameserver history</h2>
        <NameserverHistory comparison={report.nameserver_comparison} id={investigation.id} />
      </section>}

      <ReportSection title="Observations" section={sections.observations}>
        {sections.observations.items.map(item => <li key={value(item.id)}>
          <h3>{item.predicate === 'has_nameserver' ? 'Nameserver' : value(item.predicate).replaceAll('_', ' ')}</h3>
          <p><code>{value(item.subject)}</code> ? <code>{value(item.object)}</code></p>
          <p>{date(item.observed_at)} · <EvidenceReference id={item.evidence_id} /> · {value(item.evidence_locator)}</p>
        </li>)}
      </ReportSection>

      {report.registration_summary && <section className="report-section">
        <h2>Registration intelligence</h2>
        <RegistrationSummary data={report.registration_summary} id={investigation.id} />
      </section>}
      {report.registration_comparison && <section className="report-section">
        <h2>Registration history</h2>
        <RegistrationHistory comparison={report.registration_comparison} id={investigation.id} />
      </section>}
      <details><summary>Saved registration observations</summary>
      <ReportSection title="Domain registration" section={sections.registrations}>
        {sections.registrations.items.map(item => <li key={value(item.id)}>
          <h3>{registrationLabel(item.field)}</h3>
          <p>{value(item.value)} ? <EvidenceReference id={item.evidence_id} /> ? {value(item.evidence_locator)}</p>
        </li>)}
      </ReportSection>

      </details>
      {report.public_subdomains && <section className="report-section">
        <h2>Subdomain intelligence</h2>
        <PublicSubdomains result={report.public_subdomains} evidence={id => <EvidenceReference id={id} />} />
      </section>}
      {report.public_certificates !== undefined && <section className="report-section">
        <h2>Public certificate intelligence</h2>
        <PublicCertificates result={report.public_certificates} evidence={id => <EvidenceReference id={id} />} />
      </section>}
      {sections.network_evidence && <section className="report-section">
        <p>{networkLimit}</p>
        <p>{passiveNetworkUnavailable}</p>
        <ReportSection title="Previously saved network assessments" section={sections.network_evidence}>
          {sections.network_evidence.items.map(item => <li key={value(item.id)}>
            <NetworkDetails item={item}><EvidenceReference id={item.evidence_id} /></NetworkDetails>
          </li>)}
        </ReportSection>
      </section>}
      {sections.http_headers && <section className="report-section">
        <p>{headerLimit}</p>
        <ReportSection title="HTTP security headers" section={sections.http_headers}>
          {sections.http_headers.items.slice(0, 1).map(item => <li key={value(item.id)}>
            <p>Latest assessment</p>
            <HeaderDetails item={item}><EvidenceReference id={item.evidence_id} /></HeaderDetails>
          </li>)}
          {sections.http_headers.items.length > 1 && <li><details><summary>Previous assessments</summary>
            <ul>{sections.http_headers.items.slice(1).map(item => <li key={value(item.id)}>
              <HeaderDetails item={item}><EvidenceReference id={item.evidence_id} /></HeaderDetails>
            </li>)}</ul>
          </details></li>}
        </ReportSection>
      </section>}
      {sections.certificates && <ReportSection title="Supplied certificates" section={sections.certificates}>
        <li>{certificateLimit}</li>
        {sections.certificates.items.map(item => <li key={value(item.id)}>
          <CertificateDetails item={item}><EvidenceReference id={item.evidence_id} /></CertificateDetails>
        </li>)}
      </ReportSection>}
      <ReportSection title="Software inventory" section={sections.software_inventory}>
        {sections.software_inventory.items.map(item => <li key={value(item.id)}>
          <h3>{value(item.product)}</h3>
          <p>{value(item.asset)} · {value(item.vendor, 'Vendor unknown')} · {value(item.version, 'Version unknown')} · <EvidenceReference id={item.evidence_id} /></p>
          <details><summary>Record details</summary><p>{date(item.observed_at)} · {value(item.evidence_locator)}</p></details>
        </li>)}
      </ReportSection>

      <ReportSection title="Advisories" section={sections.advisories}>
        {sections.advisories.items.map(item => <li key={value(item.evidence_id)}>
          <h3>{value(item.cve_id)}</h3>
          <p>{value(item.publication_status)} · Modified {date(item.modified_at)} · <EvidenceReference id={item.evidence_id} /></p>
        </li>)}
      </ReportSection>

      {sections.software_assessments && <ReportSection title="Software assessments" section={sections.software_assessments}>
        {sections.software_assessments.items.map(item => <li key={value(item.id)}><SavedAssessment item={item} /></li>)}
      </ReportSection>}
      <ReportSection title="Evidence appendix" section={sections.evidence}>
        {sections.evidence.items.map(item => <li key={value(item.id)}>
          <h3><EvidenceReference id={item.id} /> · {value(item.source_label)}</h3>
          <p>Source event {date(item.source_event_at)} · Saved {date(item.ingested_at)}</p>
          <p>SHA-256 <code>{value(item.payload_sha256)}</code></p>
        </li>)}
      </ReportSection>
    </article>
  </main>
}
