# Bayyinah architecture

## Local Investigation Desk v1.0

The Python launcher selects local SQLite storage, checks migrations and serves the packaged React application through FastAPI on loopback. The dashboard and React Flow editor use /api/v1/cases. A case can refer to an existing domain investigation. Case changes include the canvas layout and labelled links. Revision checks prevent overwriting concurrent edits. Original attachment bytes stay in SQLite with integrity digests. The graph, timeline and reports reuse the saved record. Session undo is separate from persistent revisions. Browser printing and structured exports run locally. See [installation and recovery](INSTALLATION.md). The older domain architecture follows.

FastAPI exposes versioned APIs under `/api/v1`. SQLAlchemy and SQLite store investigation and vulnerability intelligence data. Alembic manages the schema.

## Investigation foundation

An investigation starts in `draft` and moves to `ready` after one immutable scope confirmation. The root domain is stored once, on the investigation. A scope records descendant coverage, operator self-attestation and time. Each fixture ingestion completes in its own transaction. The investigation remains ready for later snapshots.

| Record | Responsibility |
|---|---|
| Investigation and scope | Bind every evidence event to one canonical domain and its confirmed scope. |
| Evidence | Retain exact JSON bytes, SHA-256 digest, fixture attribution, event key and UTC timestamps. |
| Entity | Give domains and IP addresses investigation-local identities. |
| Observation | Describe a domain/address fact with the evidence reference and JSON pointer. |
| Relationship | Represent one historical assertion supported by one observation. |
| Finding and support links | Record a deterministic interpretation with the relationship assertions that support it. |

The address difference rule compares distinct times for the same domain. It can identify two snapshots with differing addresses even when they arrive out of order. It describes the difference between those observations. It does not imply that either address is currently in use or that every address in a DNS answer was observed. The rule is versioned and uses two supporting assertions. Numeric confidence is deferred.

Composite foreign keys enforce investigation membership. SQLite foreign keys are enabled on application connections. Ingestion takes a write lock before inspecting current state, then builds the chain in one transaction. An identical replay returns the original evidence, observation, and relationship IDs. A replay with different bytes under the same source key returns a conflict.

The fixture route is off by default. The default evidence limit is 262,144 bytes (256 KiB), enough for the small initial JSON snapshots with room for larger test cases. Set `EVIDENCE_MAX_BYTES` to adjust it. The configurable range is 1 byte to 16 MiB. Responses expose bounded evidence as base64 data and separate metadata from payload in lists.

## Offline API walkthrough

After [installation](INSTALLATION.md), run a disposable local test instance with fixture ingestion enabled. With the server running, paste its printed base address at the PowerShell prompt below.

```powershell
$base = Read-Host "Local launcher address"
$api = $base.TrimEnd("/") + "/api/v1/investigations"
$investigation = Invoke-RestMethod "$api/" -Method Post -ContentType application/json -Body '{"domain":"example.test"}'
$case = "$api/$($investigation.id)"
Invoke-RestMethod "$case/scope-confirmation" -Method Post -ContentType application/json -Body '{"include_subdomains":true,"operator_label":"Local developer","authorization_reference":"Bundled synthetic fixtures"}'
Invoke-RestMethod "$case/fixture-ingestions" -Method Post -ContentType application/json -Body '{"fixture_key":"dns-first"}'
Invoke-RestMethod "$case/fixture-ingestions" -Method Post -ContentType application/json -Body '{"fixture_key":"dns-second"}'
$items = (Invoke-RestMethod "$case/findings/").items
Invoke-RestMethod "$case/findings/$($items[0].id)" | ConvertTo-Json -Depth 8
Invoke-RestMethod "$case/evidence/"
```

The investigation API accepts direct loopback requests in development and test environments. Request peer, Host, Origin and forwarding checks keep this route scoped to local CLI use. Keep the development server off public interfaces and out of proxies and tunnels. A shared deployment requires authentication and per-investigation authorization.

## Existing intelligence and future provenance

The existing collection service resolves an enabled connector for an active source, records a collection run, and updates normalized intelligence by source and external ID. Its API and tables remain available. The investigation migration is additive. A downgrade drops investigation history and leaves the original four tables.

Existing intelligence rows cannot establish historical raw evidence or an item-to-run relationship by themselves. Advisory evidence records provenance from the new retrieval. It leaves previous normalized records in place.

## NVD advisory evidence

Upgrade to revision `c7ea012c0012` and set `NVD_ADVISORY_COLLECTION_ENABLED=true` before starting the local server. Use the existing connector and source management APIs to configure an enabled `nvd` connector and an active source attached to it. Confirm the investigation scope first.

Send a JSON body with `source_id`, `cve_id`, and a client-generated UUID as `request_id` to `POST /api/v1/investigations/{id}/nvd-advisories`. The response includes the advisory status, publication and modification timestamps, and evidence, source, and run IDs. List observations through `GET /api/v1/investigations/{id}/nvd-advisories` and use the investigation evidence detail endpoint to retrieve the preserved response.

The lookup sends only the selected CVE ID to the fixed NVD endpoint. The adapter rejects unexpected IDs, media types and oversized bodies. It shares the evidence size setting and uses a 20-second request deadline. The investigation route spaces request starts by at least six seconds in the same database and surfaces provider rate limiting. The legacy connector API retains its existing behavior. See the [NVD API documentation](https://nvd.nist.gov/developers/vulnerabilities) and [developer guidance](https://nvd.nist.gov/developers/start-here) before enabling an integration.

A successful replay with the same UUID returns the original observation. A UUID reused with a different CVE or source returns a conflict. Use a new UUID for an intentional refresh, which preserves a distinct retrieval event. An in-flight retry may be throttled. The schema and persistence transaction prevent duplicate committed observations for the same request ID. Each successful observation has a direct evidence link and derives its source from its collection run. Transport failures produce a failed run without an observation.

An advisory observation records what NVD reported. Assessing whether a particular asset is affected requires independent inventory evidence. The workflow adds no asset finding automatically.

## Software inventory evidence

Revision `d2a10f130013` adds inventory observations to the investigation database without changing existing evidence. The import uses a small JSON format with one observation time and up to 1,000 software entries. Each observation stores its asset, product, optional vendor and version, and original array position. Versions remain reported strings, including prefixes and build metadata. A missing version stays unknown.

After confirming scope, send the original UTF-8 JSON file to `POST /api/v1/investigations/{id}/software-inventory` with `Content-Type: application/json` and a UUID in the `Idempotency-Key` header. For example:

```json
{
  "observed_at": "2026-02-01T06:00:00Z",
  "software": [
    {
      "asset": "app.example.test",
      "vendor": "Example",
      "product": "Example App",
      "version": "02.4+build-7"
    }
  ]
}
```

Use a confirmed scope covering the asset. The entire document is rejected if any asset is outside scope. The current import supports domain assets and one reported observation time per file. It shares the configurable evidence byte limit. An identical request replay returns the original evidence ID and count. Identical file bytes in the same investigation reuse the original evidence even with a new request key. Use a new key and update the file's observation timestamp for a new snapshot.

`GET /api/v1/investigations/{id}/software-inventory` lists observations with evidence IDs and JSON pointers like `/software/0`. Retrieve the original bytes through the evidence detail endpoint. The advisory list remains available separately for review. The inventory import reads the supplied file locally and makes no outbound requests. An inventory entry records what the operator's file reported.

## Investigation report

Use `GET /api/v1/investigations/{id}/report` for a versioned JSON overview of one investigation. Send `?download=true` to download it as `investigation-{id}.json`. The endpoint uses the existing local access rules and reads saved records in a consistent SQLite snapshot. It requires no database migration.

The report includes scope status and sections for evidence metadata, observations, software inventory, advisories, and findings. It reports whether evidence is present and how many included findings lack support. An included finding carries its stored verification status and the supporting assertions available at report time. Report generation does not create findings or verify asset applicability.

Each section includes a total, an indication of whether it was truncated, and a relative link to the paginated endpoint. Choose `section_limit` from 1 to 100. The default is 20 records per section. Finding support links still point to their evidence when the evidence metadata section has been truncated.

The download holds the included records and references. Resolving a reference requires access to the local API and the related investigation. Original payloads and operator authorization notes remain available through their existing endpoints. The report itself carries evidence metadata and scope status.

### Readable report and print export

**View report** presents the existing report payload as a document. It displays scope, collection coverage, findings, observations, inventory, advisories, and an evidence register. Observations carry their linked entity labels in addition to existing IDs. Evidence references open the corresponding workspace preview.

The print stylesheet produces a high-contrast document through the browser print dialog. It sets aside application navigation and decoration and retains section limits, empty states, source labels, timestamps, and digests. Printed references identify the evidence by ID. Opening links requires access to the original local workspace. Raw evidence payloads and operator authorization notes remain outside the report. This feature uses saved records and needs no migration or new dependency.

## Investigation workspace

Milestone 1.5 serves the React, TypeScript, Vite, and Tailwind workspace at `/workspace/` on the existing FastAPI server. Build it before starting FastAPI so the server can mount the generated assets. The workspace uses the configured API prefix on the same origin and retains the direct loopback access rules. It adds `GET /api/v1/investigations/` for the paginated saved-investigation list. No schema migration is required.

The header provides Domain and Reports entries. Both use the same paginated investigation endpoint, including its archive filter. The Reports list links to readable reports and JSON downloads. The workspace opens an investigation by ID, reads its report, and uses the existing paginated section endpoints for deeper browsing. Selecting a supporting assertion opens the evidence preview with source, timestamps, digest, and the original UTF-8 payload. Desktop keeps the finding and preview side by side. Narrow layouts stack them. The report download uses the existing JSON attachment endpoint.

The frontend browses saved investigations and supports draft creation and scope confirmation. Inventory imports are available in the workspace. The same API remains available to direct local CLI clients. Opening or setting up an investigation triggers no connector or intelligence collection.

### Workspace database and synthetic demo

The workspace list queries the `investigations` table. An installation still at the original revision `429668071534` lacks that table. The list returns a migration-specific 503 for missing SQLite tables and the UI tells the operator how to upgrade. Run Alembic from the same working directory and environment as the server so both use the same database. An upgraded database with no investigations returns a successful empty list.

After upgrading, `python backend/seed_demo.py` creates or reuses the labelled `bayyinah-demo.test` investigation in local development. It writes two fictional DNS snapshots and one synthetic software inventory through the existing investigation services. The finding links back to both snapshots. The advisory panel can remain empty because the demo performs no live advisory lookup.

### Obsidian ornament

The workspace uses an original eight-point star-and-cross SVG based on the approved interwoven reference. Paired outlines form each ribbon. Interrupted segments show where a ribbon passes behind its neighbor, and the tile repeats across both axes. The transparent SVG uses `#A8B9D4` alone. CSS sets the shell layer to a maximum opacity of 20% and intersects horizontal and vertical gradient masks so the ornament fades toward the content. The layer ignores pointer input, stays out of the accessibility tree, and uses the local asset without additional libraries or network requests.

The header's clipped shadow uses 75% black alpha and paints over the canvas portion of the weave. Workspaces and navigation controls paint above both. See the [approved workspace design and backlog](DESIGN.md).

Workspace access is local development only. FastAPI checks the request peer, host, forwarding headers, and browser origin. The draft and scope writes and draft deletion use the narrow same-origin policy below. Static build files contain branding and client code. Investigation data comes from the guarded API. The evidence preview renders decoded text as text. Shared deployment will require an authenticated access model.

The build carries the checked-in multi-resolution favicon from `frontend/public/favicon.ico`. FastAPI serves it from `/favicon.ico` and the Vite base-path alias `/workspace/favicon.ico`. The tab title is set in the frontend HTML.

### Local investigation setup

The workspace reuses `POST /api/v1/investigations/` to save a draft and `POST /api/v1/investigations/{id}/scope-confirmation` to record the operator's self-attestation. The saved draft shows the server-normalized domain before scope confirmation. The operator explicitly chooses whether subdomains are included. Confirmed scope is immutable. A draft can be reopened from the investigation list. The operator label and authorization reference are required plain-text audit fields. The server trims surrounding whitespace and enforces 1?100 and 1?500 characters respectively. The workspace also requires the operator to check the attestation box. Enter `N/A` when there is no reference to cite. Bayyinah does not authenticate the operator or verify the reference. Confirmation saves the scope and starts no collection.

The setup and draft deletion routes require direct loopback access with no forwarding headers. A browser write must provide the exact request origin. Setup POST requests also require an application/json media type. If Fetch Metadata reports the initiator's relationship, it must be same-origin. Existing direct CLI callers can omit those browser headers. Other investigation routes retain the existing guard. There is no schema migration. The form does not automatically retry writes after a connection loss.

### Draft investigation cleanup

`DELETE /api/v1/investigations/{id}` permanently removes an eligible draft. It requires an `If-Match` header with the row's quoted `created_at` timestamp. The workspace displays the canonical domain in the confirmation prompt and supplies that timestamp. The transaction rechecks status, confirmed scope, evidence, and the timestamp under the investigation write lock. Confirmed or evidence-bearing records are rejected. The timestamp check prevents an old confirmation from deleting a replacement row if SQLite reuses a deleted ID.

### Investigation archive

Revision `8ae1c8400018` adds a nullable `archived_at` timestamp. Existing investigations remain active on upgrade. `PATCH /api/v1/investigations/{id}/archive` takes an `archived` boolean on a direct loopback request. Browser requests must be exact-origin JSON. The server requires a confirmed scope, writes under the investigation lock, and preserves the timestamp when a request repeats the same state.

The investigation list defaults to active records. `GET /api/v1/investigations/?archived=true` lists archived records. The workspace displays Archive and Restore accordingly. Archiving changes list visibility and preserves the investigation, confirmed scope, evidence, and direct report links. Unconfirmed, evidence-free drafts retain the existing direct deletion path. For confirmed investigations, permanent deletion is offered in the archive.

## Public domain records

Set `DOMAIN_COLLECTION_ENABLED=true` before starting the local server to enable the **Start Investigation** action on an active, scope-confirmed investigation. Leave the flag off when developing offline. The workspace displays the provider and what is sent before the first request. The default registry entry is `google_dns`, selected by `DOMAIN_RECORDS_CONNECTOR`. No API key or new library is required.

The local, exact-origin `POST /api/v1/investigations/{id}/domain-collection` takes a request UUID. The query name comes from the confirmed investigation; the submitted body contains neither a hostname nor a URL. The provider receives one NS lookup for that exact domain. No discovered nameserver receives a follow-up request. The read endpoint on the same path exposes the latest run and provider availability. An opt-in run creates dedicated connector and source rows if absent. Existing disabled rows remain disabled.

Revision `f12a01900019` adds the investigation/run link and preserves the prior collection tables. The service holds a SQLite write lock while reserving a run and committing results. The outbound request runs outside that transaction. Retrying a UUID reuses its run. Per source there is one in-flight run within the 30-second expiry window and at least six seconds between starts. Provider 429 responses impose at least a 60-second cooldown and respect a longer valid Retry-After. Network failures receive a bounded, operator-readable message. An interrupted run appears failed after the expiry window.

The connector validates a matching question and supported records and preserves original accepted response bytes. It removes unrequested authority, diagnostic, and client-subnet fields before retention and labels the resulting evidence as an extract. Digests cover the stored bytes. For DNS responses, the evidence event time records retrieval. Each accepted NS answer links to its JSON pointer, typed observation, and nameserver relationship. An empty response records a successful retrieval with no records. Neither an empty nor a positive response generates a finding. Reliability stays Not assessed.

The workspace shows the latest run, results, and evidence link. Historical observations remain available through the investigation report and evidence views. No background queue, automatic scope expansion, or direct target checks are included. See the [connector guide](CONNECTORS.md#public-domain-records) for the provider contract.

### Permanent deletion

The local, exact-origin `POST /api/v1/investigations/{id}/permanent-deletion` requires the exact canonical domain in its JSON body. The service takes the investigation lock, rechecks archive status and active runs, then deletes the investigation, confirmed scope, owned collection records, and evidence chain in one transaction. Related source configurations and collection runs outside the investigation are preserved. The run guard treats a running collection younger than one minute as active, allowing cleanup of runs stranded by a server interruption after the provider deadline has elapsed.

Revision `a2b002000020` tracks investigation-owned advisory runs before the outbound request, backfills the ownership of advisory runs with saved evidence, and adds an ID-only retirement table. New investigations and demo seeding use the same allocation path. Retired IDs cannot be reassigned, so stale report and evidence links cannot open a replacement investigation. Legacy failed advisory runs with no retained ownership link are left in collection history. The deletion covers the active SQLite records. Backups, exports, and downloaded documents follow their own retention.

### Public registration evidence

The Milestone 2.0 follow-up adds Verisign RDAP as a separately enabled provider. Set `RDAP_COLLECTION_ENABLED=true` before starting the local server. In a confirmed investigation, select **Registration (RDAP)** under Domain collection. The exact registered domain must end in `.com` or `.net`. An unsupported suffix or a subdomain is rejected without attempting a parent lookup. The API uses the existing collection paths with `?source=rdap`. DNS remains the default source and retains its independent opt-in setting.

Revision `c2a020000021` adds typed registration observations linked to the retained evidence. The adapter preserves an allowlisted extract with recognized statuses, IANA registrar ID, and supported timestamps. Registry and registrar expiry are distinct fields. Contact data, free-text remarks, and referral links are excluded. A registry 404 is recorded as a no-records result with a limited extract containing the request domain and response status. It does not generate an ownership finding. Evidence confidence stays Not assessed.

The workspace displays source disclosure, status, typed registration observations, and evidence links. Reports show registration separately from DNS observations. Archive-first deletion removes the registration observations together with their owning investigation and evidence.

### SSL/TLS Certificate Intelligence

The primary action looks up the confirmed exact name through the opt-in Cert Spotter adapter, reusing scoped domain runs and evidence. One bounded page is filtered to exact-name issuances and allowlisted issuer, dates and fingerprint fields. The retained JSON extract carries a digest and retrieval time. The workspace and reports share the latest completed extract, including empty responses, through the additive `public_certificates` report member. Failures stay in collection history. PEM remains supplemental intake.

The local certificate endpoint accepts a bounded JSON wrapper with one public PEM and an operator-supplied source label. It checks confirmed scope against DNS SANs, preserves the original PEM and SHA-256 in the existing evidence model, and deduplicates identical bytes from the same source within an investigation. Reports and the workspace decode the same verified evidence and show the issuer, in-scope names, stated validity, and import time. The certificate fingerprint covers decoded DER bytes. Evidence links use the normal investigation evidence and retention paths.

Parsing uses CPython's bundled OpenSSL certificate decoder. A runtime without that decoder returns an unavailable error. The section makes no network requests and does not verify deployment, trust, revocation, or a chain. The retained PEM may contain additional names as part of the public certificate. Only in-scope DNS SANs appear in the summary.

### DNS Intelligence

Exact-scope DNS queries reuse the existing domain collection runs, evidence, observations, entities, and relationships. The API accepts an optional `record_type` on DNS collection and defaults to NS. Each accepted record links to its retained answer locator. The resolver summary checks saved payload digests and selects the latest completed response per record type, including negative answers. The additive `dns_records` report member supplies both the workspace and readable report. Failed runs remain separate from saved answers. The request ID continues to identify a single run for replay.

### Nameserver history

The investigation report compares the latest two successful, nonempty nameserver answers from the same source. The comparison includes both retrieval times and evidence IDs and shows set differences. Failed lookups and empty answers cannot produce apparent removals. The workspace overview and readable report show this comparison when both snapshots exist. This is a read-time comparison and does not create a finding or send a provider request.

### Registration intelligence

Structured WHOIS uploads use the investigation write guard and lock, existing evidence rows and typed registration observations. Accepted original extract bytes are stored with SHA-256, observation and ingestion timestamps, operator-stated source, and field locators. Byte-identical imports reuse their existing evidence within the same investigation. Invalid documents are rejected before storage. One transaction persists evidence and observations. The source reads and archive-first deletion use the existing registration evidence model.

The additive report member `registration_summary` is shared by the workspace and readable report. It retains source attribution with each latest observed field and flags disagreements only at matching observation times. Older values remain accessible through registration observations and evidence. UTC-derived age and expiry intervals are calculated at report time. The registration DNSSEC flag describes the provider or supplied extract's delegation claim, independently of DNS validation.

### Domain registration history

The report computes `registration_comparison` once for the workspace, readable report, and JSON export. The service selects the newest verified Verisign RDAP extract and the next usable extract for the same exact domain and source ID. Retrieval time orders candidates and run ID breaks ties. Failed and empty runs, mismatched domains, and payloads that fail the stored SHA-256 check are excluded. Typed observations must agree with their locators in the retained privacy-filtered extract.

Field comparisons use UTC timestamps, sorted unique registration statuses, and canonical public IANA registrar IDs. Missing or conflicting values produce Insufficient evidence. A single snapshot produces No previous snapshot. The overall result is Changed when any field change is established, otherwise missing comparisons yield Insufficient evidence and fully comparable equal results yield Unchanged. Both snapshot links include retrieval time and evidence identity. The comparison does not write findings, change provider scope, or issue collection requests.

### Inventory intake from the workspace

**Software inventory ? Import inventory** posts the JSON file bytes directly to the existing local import endpoint. Browser writes use exact-origin checks. The server enforces the configured byte cap (256 KiB by default), UTF-8 JSON, the existing strict schema, up to 1,000 entries, explicit timestamp offsets and scope for every asset. Extra fields and duplicate JSON keys are rejected. The file is handled as data and has no executable role. Operators should keep secrets and private information out of the source file.

The original bytes, source attribution, observation timestamp, import timestamp, and SHA-256 digest remain in evidence. Product comparison uses Unicode normalization, collapsed whitespace, and case folding. Version normalization preserves case and build labels. Each retained observation points to the first matching input row. Duplicate rows remain visible in the original file. No package ecosystem or version-range ordering is inferred.

An additive request-key table in revision `e21000100022` binds repeat keys for byte-identical files to the canonical evidence. Reusing a bound key for different bytes is rejected. The investigation lock makes duplicate detection and the write atomic. The upload reports the evidence ID, digest, observation count and skipped duplicate entries. Archive-first permanent deletion removes import keys with their evidence.

### NVD advisory synchronization

The source catalog is independent of investigations. A local, same-origin POST to `/api/v1/advisory-sync` advances one page. The status GET exposes the active window, offset, last successful page, cooldown, errors, and recent revisions. Original response downloads verify the stored SHA-256 before returning bytes.

Revision `e22000100023` adds three tables. `advisory_sync_state` stores the selected source checkpoint and links the in-flight request to a collection run. A guarded update claims the checkpoint and makes retries safe after an interrupted worker. `advisory_sync_pages` preserves original response bytes, SHA-256, query window, offset, provider source, and retrieval time. `advisory_sync_revisions` links each distinct source CVE revision to its original page and JSON entry index. It retains the provider status and timestamps, with a unique digest of the canonical CVE object per source and CVE ID. A transaction commits the original page, revisions, successful run, and next checkpoint together. A provider failure leaves the offset available to retry.

The catalog supplies source material for applicability assessment. Inventory observations and investigation findings remain independent of this feed. Confidence remains Not assessed.

### Software applicability assessment

The Software inventory panel pairs one scoped inventory observation with one saved NVD revision. The operator confirms the CPE part, vendor, and product. The local same-origin assessment endpoint rechecks the investigation scope, both original payload digests, the inventory entry, and the advisory revision digest and locator. The rule is a deterministic comparison of saved records. It returns the rule version, status, reason, and JSON pointers for both evidence sources without making external requests.

Revision `e23000100024` adds saved assessments. A save repeats the evidence checks and calculates the result server-side under the investigation write lock. The investigation, inventory observation, advisory revision, confirmed CPE identity, and rule version form the deduplication key. The result and save timestamp are retained as a snapshot. A different revision can coexist with the earlier decision. Archived assessments remain readable. Archive-first permanent deletion removes investigation-owned assessments before their inventory observations and preserves the shared advisory catalog.

Saved results appear separately from findings in the workspace and the readable and JSON reports. Each result links to the original inventory evidence and advisory response, with a pointer for each record.

Rule `nvd-cpe-exact-v1` accepts a single non-negated configuration node with plain exact CPE versions and unrestricted qualifiers. A matching exact alternative can support Applicable. For a comparable dotted numeric version outside a same-product exact list, the rule can return Not applicable to the selected revision. An exact match with additional supported environmental requirements yields Potentially applicable until those conditions are verified. Missing versions, unsupported advisory statuses, version ranges, qualifiers, nested or ambiguous logic, and uncertain exclusions yield Insufficient evidence. Applicability does not establish exploitability.
### HTTP security headers

The primary workspace action captures one response from a configured loopback fixture for an active, confirmed fictional investigation. Its destination and path come from server configuration and fixed code. The collector leaves redirects unfollowed and retains only allowed headers with conservative value redaction, source attribution, timestamp and digest. Workspace and reports show the same observations and explain when the source is unavailable. The scoped backend import remains available for authorized response extracts. An omitted field in a partial import is unavailable.
### Passive Network Intelligence

Live provider access is pending. The workspace and reports distinguish previously saved assessment evidence from unavailable passive provider data. The reusable backend processor validates administrator-configured JSON and Nmap XML against confirmed scope, preserves accepted bytes with SHA-256, and deduplicates identical records. See the [Shodan evaluation](NETWORK_EVIDENCE_TESTING.md) for access and retention blockers.

## Desk deletion and recency

The browser stores a visited flag and up to 100 recently opened case identifiers locally. The dashboard resolves these against the current active list. Opening a case leaves the stored revision unchanged. DELETE /api/v1/cases/{key} requires the current revision and confirmation=DELETE. A guarded transaction accepts only archived, independent, non-demo cases. SQLite foreign keys cascade removal to owned records. Existing domain and demonstration routes remain separate.

## Packaged frontend

The browser loads the Vite entry point and its canvas chunk from the same loopback server. Both report views and the application shells import frontend/src/bayyinah-mark.png. The browser tab uses the complete gold and silver emblem from frontend/public/favicon.ico. The production bundle includes both assets. The launcher serves the icon at /favicon.ico and /workspace/favicon.ico. End users need no JavaScript toolchain.

## Investigation usability and reporting / 2027-01-01

The Desk saves optional poc metadata (title, context and one-based order) in existing card details. The server checks case ownership and image media type. Editorial changes participate in revision history and leave original evidence digests intact. Graph coordinates are view-only. The report editor reuses the objective and conclusion fields. Printing waits for fonts and image decoding and uses the browser PDF destination.

## Nested desks and report state

Revision e25000100026 adds desk_cases.report with an empty JSON default. Cards use nullable parent IDs and store child viewports in layout. The board validator rejects missing parents and cycles. Case-wide links reference the original IDs. The graph is independent of hierarchy. Creation and edit timestamps belong to case activity. Dated events link to supporting records with ordinary links.

An immutable source excerpt is created after the scoped evidence digest check. Saved applicability references must match both inventory evidence and investigation. Summaries may be abbreviated. Original evidence remains in Domain Research. Confidence and severity are separate fields. Report scoring uses the rounded arithmetic mean by unique scored finding card ID. There is no automatic credibility adjustment or semantic deduplication.

## Camera, text and Sakura Room

Revision e26000100027 adds an empty annotations array to existing desks. Up to 250 typed canvas text boxes per case use world coordinates. Each belongs to the graph, main desk or a valid parent ID. Text is rendered as plain content with constrained presentation fields and saved through the optimistic board transaction. Annotations are separate from evidence, findings and report sections. The Sakura exercise uses an independent demo ID to preserve existing edits.

## Sakura demonstration

POST /cases/demo and the compatibility route POST /cases/training open the same local case, sakura-demonstration. Existing demo records are separate and retained. Case evidence and POC images use the standard transaction, file digests, scope and revision checks. The standalone HTML download serializes the displayed article, embeds same-origin PNG and JPEG resources, and sets a restrictive content security policy. This report does not replace the database backup.

## Desk navigation

The case and optional submap ID identify the active desk in the workspace URL. Browser history stores a per-entry camera and prior desk IDs. A saved case viewport supplies the fallback for a new tab. Back and Forward restore the selected entry without adding another. Card contents and attachments stay out of URLs and history state.
