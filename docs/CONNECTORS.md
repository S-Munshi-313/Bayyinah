# Bayyinah connectors

The existing connector layer normalizes public vulnerability intelligence through `BaseConnector.execute()`. It validates connector-specific configuration, calls asynchronous collection, and checks the returned `IntelligenceRecord` values. The collection service resolves implementation classes by the database connector name.

| Built-in | Supported input |
|---|---|
| NVD | CVE ID or keyword |
| CISA KEV | Public catalog |
| EPSS | CVE IDs |
| OSV | Advisory IDs |
| GitHub Public Security Advisories | GHSA IDs |

Normalized records include an external ID, title, source URL, content, publication and collection timestamps, content type, verification status, and tags. Persisted records get their source identity from `Source`.

## Investigation integration

Milestone 1.1 uses packaged synthetic snapshots and performs no provider requests. It preserves those snapshots and the derived observations independently of the normalized intelligence collection flow. Milestone 1.2 adds an NVD advisory lookup to the investigation API. It uses the current `cveIds` query parameter and preserves the response before recording typed advisory details. Its collection run provides source attribution. See the [architecture](ARCHITECTURE.md#existing-intelligence-and-future-provenance) for the integration contract.

Validate untrusted input and respect provider terms and rate limits. Discuss new external integrations and any proposed active checks before implementation.

## Public domain records

`DomainRecordsConnector` extends the existing registry contract with a scoped collection method. It returns preserved evidence bytes, typed observations, and an extract marker. The investigation service handles runs and persistence. Legacy advisory connectors keep their existing return type and collection entry point.

Google Public DNS is the registered nameserver provider. It uses the public JSON-over-HTTPS resolver, with a fixed endpoint, an eight-second deadline, bounded response size, and no HTTP redirects. The adapter requests no client subnet and sends only the saved scope domain and fixed query parameters. It never sends the operator or authorization fields. Review the [Google Public DNS terms](https://developers.google.com/speed/public-dns/terms), [JSON protocol](https://developers.google.com/speed/public-dns/docs/doh/json), and [privacy policy](https://developers.google.com/speed/public-dns/privacy) before enabling the source. The provider may log the query and client IP.

Personal and private contact data are outside automatic collection. The adapter accepts only known fields and matching NS observations. Unrequested authority or diagnostic data are removed and the saved response is labelled as an extract.

### DNS Intelligence v1.0

Google Public DNS supports one operator-selected A, AAAA, NS, MX, or CNAME lookup for the exact confirmed domain. The existing opt-in, request deadlines, source cooldown, and byte limits apply. The API defaults to NS for existing callers. The workspace and reports show the newest saved successful resolver response per type, including empty answers and NXDOMAIN. The collection panel separately displays latest-run errors.

Only records of the requested type at the queried owner are retained. Alias-chain answers and diagnostic or authority fields are excluded, with filtered responses labelled as extracts. Results report the resolver's observation. The workflow keeps related hostnames and addresses as evidence without querying them.

### Verisign RDAP

`verisign_rdap` performs one exact registered-domain lookup for confirmed `.com` or `.net` investigations. It reuses the bounded HTTPS transport, run history, and retry controls. It is disabled by default and opt-in independently of DNS. The adapter follows no redirects or referral links and preserves only a labelled public-data extract. Use the [Verisign RDAP help](https://www.verisign.com/news-insights/registration-data-access-protocol/help/) and [terms](https://www.verisign.com/legal-center/rdap-terms/) before enabling it. Bulk and scheduled use are outside this workflow.

### Registration extract intake and coverage

The local WHOIS import accepts an operator-supplied public JSON extract for any exact confirmed investigation domain. Required fields are `domain`, `source`, and `observed_at` (ISO timestamp with an offset). Supply at least one of `registrar_name`, `registrar_iana_id` (decimal string), `registered_at`, `last_changed_at`, `registry_expires_at`, `registrar_expires_at`, `reported_expires_at`, `status` (known status strings), `nameservers` (hostnames up to 100 characters), or `dnssec_delegation_signed` (JSON boolean). Omit unknown values. Lists accept up to 32 distinct entries. Uploads are capped at 16 KiB or the configured evidence limit, whichever is smaller. Only upload records you may use. Review the approved fields for private data before uploading. See the [offline fixtures](REGISTRATION_TESTING.md).

Live RDAP remains Verisign-only. New accepted responses can retain nameserver hostnames and the reported DNSSEC delegation flag. Registrar names are supported in supplied extracts. The connector continues to exclude vCards, nameserver IP addresses, DNSSEC key material, and contact data. Broader live coverage is feasible through the [IANA RDAP bootstrap registry](https://www.iana.org/assignments/rdap-dns), but requires approval of registry routing, endpoint and response validation, provider terms and limits, and per-registry coverage.

## Cert Spotter certificate records

`CERT_SPOTTER_COLLECTION_ENABLED=true` opts a local server into one exact-name issuance page per action. Unauthenticated queries are limited to personal or evaluation use under the provider's published guidance. Hosted production use requires separate authenticated configuration and review. The connector uses the existing bounded HTTPS transport, cooldown and rate-limit handling. It sends the confirmed domain to Cert Spotter and filters unrelated names before preserving the labelled extract. The first page covers public issuances reported as unexpired by the provider. See the [provider documentation](https://sslmate.com/help/reference/ct_search_api_v1) and [offline browser guide](TLS_TESTING.md).

The separate subdomain action shares the Cert Spotter opt-in and cooldown. It requires scope that explicitly includes subdomains, retains only concrete names below the confirmed domain, and displays deduplicated names with all applicable evidence pointers. Coverage is limited to one issuance page. No related host receives a request.

## NVD advisory synchronization

The workspace Advisories page uses the existing NVD connector and an active NVD source when `NVD_ADVISORY_COLLECTION_ENABLED=true`. Each operator action requests up to 50 public advisories from the fixed NVD CVE API using a last-modified time window and page offset. No API key is required for this bounded mode. It sends only the date window and pagination parameters. Each request has a 20-second deadline and a 4 MiB response limit, with a 30-second local cooldown and a longer cooldown after an NVD 429. NVD response links are retained as evidence. The connector does not follow them.

The initial window covers the preceding day with a five-minute delay. Later windows overlap the previous end by ten minutes. The provider supplies offset-based pagination on mutable results. Changes in the reported total cause a restart, and overlap helps recover recent edits. Equal-count changes during a window may still affect coverage. The workspace shows the ten most recently modified saved revisions.
## Candidate sources for Person and Organization research

[OpenAlex](https://help.openalex.org/api/) documents author and publication records. [Authentication](https://help.openalex.org/api/authentication/) and [pricing](https://help.openalex.org/access/pricing/) describe bounded anonymous access and a free account key with a daily budget. Data is CC0. Coverage is scholarly. [ORCID public API terms](https://info.orcid.org/public-client-terms-of-service/) restrict that interface to noncommercial usage, so it is outside the proposed launch integration.

The [Research Organization Registry](https://ror.org/about) covers research-related organizations, with CC0 data and a [free API](https://ror.readme.io/docs/rest-api). Its [client ID guidance](https://ror.readme.io/docs/client-id) explains anonymous versus identified request allowances. It is a registry of research affiliations and has limited applicability to ordinary companies.

Both connections require provider approval before implementation. Scope person queries to consenting adults or public figures and to professional publication metadata. Treat an exact public identifier as strong identity support, corroborating affiliation or organization domain as supporting evidence, and name-only matches as unresolved candidates. Retain source links and retrieval times, and use qualitative confidence with a stated reason.
