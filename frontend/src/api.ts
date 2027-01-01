export type Investigation = {
  id: number
  root_domain: string
  status: string
  created_at: string
  archived_at: string | null
  is_synthetic_demo: boolean
}

export type Scope = {
  authorized_domain: string
  authorization_status: string
  include_subdomains: boolean
}

export type Entry = Record<string, unknown>
export type Page<T> = { items: T[]; total: number; skip: number; limit: number }
export type Section = Page<Entry> & { href: string; truncated: boolean }
type NameserverSnapshot = { evidence_id: number; retrieved_at: string }

export type NameserverComparison = {
  source_label: string
  previous: NameserverSnapshot
  current: NameserverSnapshot
  added: string[]
  removed: string[]
}

type RegistrationComparisonStatus = 'changed' | 'unchanged' | 'insufficient_evidence' | 'no_previous_snapshot'
export type RegistrationComparison = {
  status: RegistrationComparisonStatus
  source_label: string | null
  previous: (NameserverSnapshot & { evidence_href: string }) | null
  current: (NameserverSnapshot & { evidence_href: string }) | null
  fields: { field: string; status: RegistrationComparisonStatus; previous: string | string[] | null;
    current: string | string[] | null }[]
}

export type Report = {
  http_headers_unavailable_reason?: string | null
  public_subdomains?: { status: 'observed' | 'no_records' | 'unavailable'; source?: string;
    retrieved_at?: string; evidence_id?: number; names?: { name: string; locators: string[] }[] } | null
  public_certificates?: { status: 'observed' | 'no_records' | 'unavailable'; evidence_id?: number; items?: Entry[] } | null
  dns_records?: DnsRecordResult[]
  registration_summary?: RegistrationSummaryData
  nameserver_comparison?: NameserverComparison | null
  registration_comparison?: RegistrationComparison
  generated_at: string
  latest_domain_run?: { source_label: string; status: string; operation: string } | null
  investigation: Investigation & { scope: Scope | null; display_number?: number }
  coverage: {
    scope_confirmed: boolean
    has_evidence: boolean
    sections_truncated: boolean
    unsupported_findings_included: number
  }
  sections: Record<'findings' | 'evidence' | 'observations' | 'registrations' | 'software_inventory' | 'advisories', Section>
    & { software_assessments?: Section; certificates?: Section; http_headers?: Section; network_evidence?: Section }
}

export type DnsRecordResult = {
  record_type: string
  status: 'name_not_found' | 'observed' | 'no_records' | 'no_saved_result'
  answers: { value: string; ttl: number; locator: string }[]
  evidence_id?: number
  source?: string
  retrieved_at?: string
}

const apiRoot = document.querySelector<HTMLMetaElement>('meta[name="bayyinah-api-root"]')?.content
const apiBase = apiRoot?.startsWith('/') && !apiRoot.startsWith('//') ? apiRoot : '/api/v1'
export const investigationsUrl = apiBase + '/investigations'
export const advisorySyncUrl = apiBase + '/advisory-sync'

export function localPath(path: unknown): string | undefined {
  if (typeof path !== 'string' || !path.startsWith(investigationsUrl + '/') || path.includes('\\')) return
  const url = new URL(path, location.origin)
  if (url.origin === location.origin && url.pathname.startsWith(investigationsUrl + '/')) {
    return url.pathname + url.search
  }
}

export async function get<T>(path: string, signal: AbortSignal): Promise<T> {
  if (!localPath(path)) throw new Error('Invalid investigation link.')
  const response = await fetch(path, { signal, headers: { Accept: 'application/json' } })
  if (response.status === 503) {
    const body = await response.json().catch(() => null)
    if (body?.detail?.code === 'database_upgrade_required') {
      throw new Error('The local database schema is out of date. Run python -m alembic upgrade head from the repository root, then retry.')
    }
  }
  if (!response.ok) throw new Error(response.status === 404 ? 'This investigation record was not found.' : 'Could not load the records.')
  return response.json() as Promise<T>
}

export async function postSetup<T>(path: string, body: unknown): Promise<T> {
  if (!localPath(path)) throw new Error('Invalid investigation link.')
  const response = await fetch(path, {
    method: 'POST',
    mode: 'same-origin',
    headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (response.status === 422) {
    const detail = (await response.json().catch(() => null))?.detail
    if (Array.isArray(detail) && detail.some(issue => issue.loc?.includes('domain'))) {
      throw new Error('Enter a valid domain name without a URL scheme or path.')
    }
    throw new Error('Check the required fields and try again.')
  }
  if (response.status === 403) throw new Error('Open the workspace directly on its local address and retry.')
  if (response.status === 409) throw new Error('Scope may already be confirmed. Reload the investigation to check.')
  if (!response.ok) throw new Error('The setup request failed. Check the saved investigation before retrying.')
  return response.json() as Promise<T>
}

export async function setInvestigationArchive(id: number, archived: boolean): Promise<void> {
  const path = investigationsUrl + '/' + id + '/archive'
  if (!localPath(path)) throw new Error('Invalid investigation link.')
  const response = await fetch(path, {
    method: 'PATCH', mode: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ archived }),
  })
  if (!response.ok) throw new Error(archived ? 'Could not archive the investigation.' : 'Could not restore the investigation.')
}

export async function permanentlyDeleteInvestigation(id: number, domain: string): Promise<void> {
  const path = investigationsUrl + '/' + id + '/permanent-deletion'
  if (!localPath(path)) throw new Error('Invalid investigation link.')
  const response = await fetch(path, {
    method: 'POST', mode: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ domain }),
  })
  if (!response.ok) {
    const error = await response.json().catch(() => null)
    throw new Error(typeof error?.detail === 'string' ? error.detail : 'Could not delete the investigation.')
  }
}

export async function deleteDraft({ id, created_at }: Investigation): Promise<void> {
  const path = investigationsUrl + '/' + id
  if (!localPath(path)) throw new Error('Invalid investigation link.')
  const response = await fetch(path, {
    method: 'DELETE', mode: 'same-origin', headers: { 'If-Match': '"' + created_at + '"' },
  })
  if (response.status === 412) throw new Error('The draft changed. Refresh the investigation list.')
  if (response.status === 404) throw new Error('This draft is no longer available. Refresh the investigation list.')
  if (response.status === 409) throw new Error('Only unconfirmed drafts without evidence can be deleted. Refresh the list.')
  if (!response.ok) throw new Error('Could not delete the draft. Check the saved investigation before retrying.')
}

export function value(input: unknown, unknown = '—'): string {
  return typeof input === 'string' || typeof input === 'number' ? String(input) : unknown
}

export function date(input: unknown): string {
  if (typeof input !== 'string') return '—'
  const timestamp = new Date(input)
  if (Number.isNaN(timestamp.getTime())) return '—'
  return Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }).format(timestamp) + ' UTC'
}

const registrationFields: Record<string, string> = {
  registrar_name: 'Registrar',
  reported_expires_at: 'Reported expiry (type unspecified)',
  nameservers: 'Registered nameservers',
  dnssec_delegation_signed: 'DNSSEC delegation',
  registrar_iana_id: 'Registrar IANA ID',
  status: 'Registration status',
  registered_at: 'Registered',
  registry_expires_at: 'Registry expiry',
  registrar_expires_at: 'Registrar expiry',
  last_changed_at: 'Last changed',
}

export type RegistrationSummaryData = {
  domain: string
  as_of: string
  fields: { field: string; state: 'observed' | 'conflicting' | 'unavailable'; derived_days: number | null;
    claims: { source: string; source_kind: string; evidence_id: number; observed_at: string; values: string[]; locators: string[] }[] }[]
}

export function registrationLabel(field: unknown): string {
  return registrationFields[value(field)] ?? 'Registration observation'
}

export function evidenceText(item: Entry): string | undefined {
  if (typeof item.payload_base64 !== 'string') return
  try {
    const bytes = Uint8Array.from(atob(item.payload_base64), char => char.charCodeAt(0))
    return new TextDecoder('utf-8', { fatal: true }).decode(bytes)
  } catch {
    return undefined
  }
}
