import type { ReactNode } from 'react'
import { date, value, type Entry } from './api'

export const networkLimit = 'Port states are reported by the assessment source. Bayyinah has not independently checked current reachability.'
export const passiveNetworkUnavailable = 'Live passive network lookups are deferred for v1.0. Saved assessment evidence is available below when present.'

export function NetworkDetails({ item, children }: { item: Entry; children: ReactNode }) {
  const ports = Array.isArray(item.ports) ? item.ports as Entry[] : []
  return <div className="min-w-0 break-words">
    <h3>{item.unavailable ? 'Saved assessment unavailable' : 'Reported port observations'}</h3>
    <p>{value(item.source_label)} · Observed {date(item.source_event_at)}</p>
    <ul>{ports.map(port => <li key={value(port.locator)}>
      {value(port.host)} · {value(port.port)}/{value(port.protocol)} · Reported {value(port.state)}
      {typeof port.service === 'string' && ' · ' + port.service}
      {typeof port.product === 'string' && ' · ' + port.product}
      {typeof port.version === 'string' && ' · version ' + port.version}
    </li>)}</ul>
    <details><summary>Supporting evidence</summary>{children}</details>
  </div>
}
