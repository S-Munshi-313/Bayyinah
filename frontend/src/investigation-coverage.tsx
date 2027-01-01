import type { Report } from './api'

export function InvestigationCoverage({ report }: { report: Report }) {
  const { sections, dns_records, public_certificates, public_subdomains } = report
  const dnsSaved = dns_records?.filter(record => record.status !== 'no_saved_result') ?? []
  const dnsAnswers = dnsSaved.reduce((count, record) => count + record.answers.length, 0)
  const rows = [
    ['Registration', sections.registrations.total ? 'Registration observations saved' : 'No saved registration observations'],
    ['DNS', dnsSaved.length ? `${dnsSaved.length} record types with saved responses · ${dnsAnswers} answers` : 'No saved resolver responses'],
    ['Certificates', public_certificates?.status === 'observed' ? 'Public certificate records saved' :
      public_certificates?.status === 'no_records' ? 'Public source returned no matching records' :
      public_certificates?.status === 'unavailable' ? 'Saved public certificate result unavailable' :
      sections.certificates?.total ? 'Supplied certificate evidence saved' : 'No saved certificate results'],
    ['Subdomains', !report.investigation.scope?.include_subdomains ? 'Subdomains excluded from confirmed scope' :
      public_subdomains?.status === 'observed' ? 'Publicly reported names saved' :
      public_subdomains?.status === 'no_records' ? 'Public source returned no matching names' :
      public_subdomains?.status === 'unavailable' ? 'Saved subdomain result unavailable' : 'No saved subdomain result'],
    ['HTTP headers', sections.http_headers?.total ? 'Response assessments saved' :
      report.http_headers_unavailable_reason || 'No saved response assessment'],
    ['Passive network', sections.network_evidence?.total ? 'Historical assessment evidence saved' : 'Passive provider deferred'],
    ['Software inventory', sections.software_inventory.total ? 'Reported software records saved' : 'No authorized inventory evidence saved'],
    ['Advisory applicability', sections.software_assessments?.total ? 'Software assessments saved' : 'No saved software assessments'],
  ]
  return <table className="coverage-table">
    <thead><tr><th scope="col">Section</th><th scope="col">Evidence coverage</th></tr></thead>
    <tbody>{rows.map(([label, state]) => <tr key={label}><th scope="row">{label}</th><td>{state}</td></tr>)}</tbody>
  </table>
}
