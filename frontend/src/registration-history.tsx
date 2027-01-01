import { date, registrationLabel, type RegistrationComparison } from './api'

const labels = {
  changed: 'Changed',
  unchanged: 'Unchanged',
  insufficient_evidence: 'Insufficient evidence',
  no_previous_snapshot: 'No previous snapshot',
}

function display(value: string | string[] | null) {
  return Array.isArray(value) ? value.join(', ') : value ?? 'Unavailable'
}

export function RegistrationHistory({ comparison, id, onEvidence }: {
  comparison: RegistrationComparison; id: number; onEvidence?: (id: number, href: string) => void
}) {
  return <div className="setup-form min-w-0 break-words">
    <p><strong>{labels[comparison.status]}</strong>{comparison.source_label && ' · ' + comparison.source_label}</p>
    {!comparison.current ? <p>No comparable registration snapshot is available.</p> : <>
      {(['previous', 'current'] as const).map(side => {
        const snapshot = comparison[side]
        if (!snapshot) return null
        const label = 'Evidence #' + snapshot.evidence_id
        return <p key={side}>{side === 'previous' ? 'Previous' : 'Current'} · {date(snapshot.retrieved_at)} · {onEvidence
          ? <button className="text-button" onClick={() => onEvidence(snapshot.evidence_id, snapshot.evidence_href)}>{label}</button>
          : <a className="text-button" href={'?investigation=' + id + '&evidence=' + snapshot.evidence_id}>{label}</a>}</p>
      })}
      <p>Unavailable values cannot establish a change. These comparisons describe public registration records.</p>
      <ul className="record-list">{comparison.fields.map(field => <li key={field.field}>
        <div>
          <h3>{registrationLabel(field.field)} · {labels[field.status]}</h3>
          <p>Previous · {display(field.previous)}</p>
          <p>Current · {display(field.current)}</p>
        </div>
      </li>)}</ul>
    </>}
  </div>
}
