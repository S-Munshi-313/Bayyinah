import { date, type DnsRecordResult } from './api'

export const dnsLabels: Record<string, string> = {
  A: 'IPv4 addresses', AAAA: 'IPv6 addresses', NS: 'Nameservers',
  MX: 'Mail exchangers', CNAME: 'Alias target',
}

const outcome = {
  name_not_found: 'Resolver reported that the name did not exist',
  no_records: 'No matching records returned for this name',
  no_saved_result: 'No saved lookup result',
  observed: 'Observed',
}

export function DnsRecords({ rows, id, onEvidence }: {
  rows: DnsRecordResult[]; id: number; onEvidence?: (id: number) => void
}) {
  return <div className="setup-form min-w-0 break-words">
    <p>Latest saved answers for the confirmed domain. Results describe what the resolver returned at lookup time.</p>
    <ul className="record-list">{rows.map(row => {
      const evidence = row.evidence_id
      return <li key={row.record_type}><div>
        <h3>{dnsLabels[row.record_type]} ({row.record_type})</h3>
        <p>{outcome[row.status]}</p>
        {row.answers.map(answer => <p key={answer.locator}>
          {row.record_type === 'MX' && /^0\s+\.$/.test(answer.value) ? 'No mail service advertised' : answer.value}
        </p>)}
        {evidence !== undefined && <details><summary>Evidence details</summary>
          <p>{row.source} · {date(row.retrieved_at)}</p>
          {row.answers.map(answer => <p key={answer.locator}>{answer.locator} · TTL {answer.ttl} seconds</p>)}
          {onEvidence ? <button className="text-button" onClick={() => onEvidence(evidence)}>Evidence #{evidence}</button>
            : <a className="text-button" href={'?investigation=' + id + '&evidence=' + evidence}>Evidence #{evidence}</a>}
        </details>}
      </div></li>
    })}</ul>
  </div>
}
