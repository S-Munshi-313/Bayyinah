# Bayyinah — Next Steps

## v1.0 publication checklist

The owner approved the application design and Sakura demonstration. Browser history verification is complete. No further features or redesign are planned for v1.0. Keep the clean source export separate from private history. Await explicit commit and publication authorization. Run the Windows and Linux workflows before announcing the release.

## Completed Milestones

### Milestone 0.1 — Project Foundation
- [x] Project structure and documentation
- [x] Python virtual environment and dependencies
- [x] Git initialization and configuration

### Milestone 0.2 — FastAPI Backend
- [x] FastAPI application
- [x] Centralized application configuration
- [x] Root endpoint
- [x] API health endpoint
- [x] Swagger documentation

### Milestone 0.3 — Database Foundation
- [x] SQLite configuration
- [x] SQLAlchemy setup
- [x] Initial database models
- [x] Alembic configuration
- [x] Initial database migration
- [x] Database health endpoint

### Milestone 0.4 — Connector and Source Management APIs
- [x] Connector Pydantic schemas
- [x] Source Pydantic schemas
- [x] Connector management endpoints
- [x] Source management endpoints
- [x] Router registration
- [x] Manual API testing through Swagger

### Milestone 0.5 — Automated Backend Testing
- [x] Install and configure pytest
- [x] Configure isolated SQLite test database
- [x] Configure FastAPI TestClient
- [x] Configure database dependency overrides
- [x] Test health endpoints
- [x] Test Connector API
- [x] Test Source API
- [x] Test validation and error handling
- [x] Verify development database isolation

### Milestone 0.6 — Reusable Connector Framework
- [x] Implement standardized IntelligenceRecord
- [x] Design reusable BaseConnector interface
- [x] Implement connector configuration validation
- [x] Implement connector execution lifecycle
- [x] Implement connector registration system
- [x] Implement shared connector registry
- [x] Add connector error handling
- [x] Add automated framework tests

### Milestone 0.7 — NVD Connector and Collection API
- [x] Integrate public NVD CVE API 2.0
- [x] Implement CVE ID searches
- [x] Implement keyword-based searches
- [x] Normalize NVD responses
- [x] Register NVD as a built-in connector
- [x] Implement application startup registration
- [x] Create reusable collection service
- [x] Implement collection request and response schemas
- [x] Implement Collections API endpoint
- [x] Add automated connector, service and API tests
- [x] Verify collection endpoint through Swagger

### Milestone 0.8 — Collection Persistence and History
- [x] Review existing CollectionRun and IntelligenceItem models
- [x] Design collection persistence workflow
- [x] Persist IntelligenceRecord objects
- [x] Associate intelligence records with their Source
- [x] Prevent duplicate intelligence records
- [x] Update existing records when duplicates are collected
- [x] Create CollectionRun records
- [x] Track collection status and timestamps
- [x] Track records collected
- [x] Handle failed collection runs
- [x] Implement collection history endpoint
- [x] Implement history pagination
- [x] Implement source-based history filtering
- [x] Add automated persistence and history tests
- [x] Verify database persistence through live NVD collection
- [x] Verify collection history through Swagger

Testing result: 63 passed.

### Milestone 0.9 — Intelligence Retrieval and Search API
- [x] Implement intelligence listing endpoint
- [x] Implement intelligence detail retrieval
- [x] Add filtering by source
- [x] Add filtering by content type
- [x] Add filtering by verification status
- [x] Implement pagination
- [x] Implement keyword search
- [x] Support combined filtering and search
- [x] Evaluate SQLite FTS5 suitability
- [x] Add automated API tests
- [x] Verify retrieval and search through Swagger

Testing result: 76 passed.

Search decision: Retain the current SQL-based search implementation. Revisit SQLite FTS5 when justified by data volume or performance requirements.

### Milestone 1.0 — Additional Vulnerability Intelligence Sources
- [x] Implement CISA KEV connector
- [x] Integrate public CISA KEV catalog
- [x] Implement EPSS connector
- [x] Integrate FIRST EPSS API
- [x] Implement OSV connector
- [x] Integrate OSV vulnerability API
- [x] Implement GitHub public security advisory connector
- [x] Integrate GitHub public REST API
- [x] Implement source-specific normalization
- [x] Add configuration validation and error handling
- [x] Add automated connector tests
- [x] Register all five built-in connectors
- [x] Verify GitHub collection through Swagger
- [x] Verify GitHub intelligence persistence and retrieval
- [x] Verify GitHub collection history

Testing result: 141 passed.

Manual verification: GitHub advisory collection, persistence, retrieval and collection history successfully verified.

### Milestone 1.1 — Investigation and Evidence Foundation
- [x] Add investigation identity and scope self-attestation
- [x] Add investigation and evidence tables through an additive Alembic migration
- [x] Add opt-in local ingestion for bundled synthetic DNS snapshots
- [x] Preserve original evidence bytes, attribution, timestamps, and digest
- [x] Derive domain and IP entities, observations, and historical relationships
- [x] Link a deterministic address difference finding to its supporting snapshots
- [x] Expose evidence, observation history, and findings through the API
- [x] Verify retry safety, rollback, SQLite foreign keys, and migration compatibility

Testing result: 147 passed with two existing deprecation warnings. External network access was blocked for the test process.

### Milestone 1.2 ? NVD Advisory Evidence
- [x] Approve NVD as the first public advisory evidence source
- [x] Add opt-in lookup by operator-supplied CVE ID
- [x] Require confirmed investigation scope and an enabled NVD source
- [x] Preserve the response, digest, retrieval time and collection run provenance
- [x] Expose typed advisory observations and retrieval history
- [x] Verify request replay, provider failures and migration compatibility offline

Testing result: 153 passed with two existing deprecation warnings.

### Milestone 1.3 ? Software Inventory Evidence
- [x] Define the offline JSON inventory format and scope validation
- [x] Preserve the original inventory bytes, digest, and timestamps
- [x] Link typed software observations to domain assets and original entries
- [x] Expose paginated inventory history alongside existing advisory reads
- [x] Verify version handling, replay, isolation, and migration compatibility offline

Testing result: 155 passed with two existing deprecation warnings.

### Milestone 1.4 ? Investigation Report Foundation
- [x] Define a versioned JSON report and optional download
- [x] Assemble scope, evidence, observations, software inventory, advisories, and findings
- [x] Include evidence links and indicate truncated or unsupported records
- [x] Verify draft and populated reports with offline integration tests

Testing result: 157 passed with two existing deprecation warnings.

### Milestone 1.5 ? Investigation Workspace
- [x] Approve the workspace scope and Obsidian design direction
- [x] Build a responsive saved-investigation workspace and evidence preview
- [x] Add paginated investigation discovery and reuse the report API
- [x] Verify the finding-to-evidence flow and JSON report download in a browser

Testing result: 162 backend tests passed with two existing deprecation warnings. The frontend production build and Chrome verification against the migrated local database passed, including the empty state, synthetic demo, favicon, and evidence preview at 320, 390, 820, and 1440 pixels.

### Milestone 1.6 ? Local Investigation Setup

- [x] Approve the workspace form, validation, and same-origin request design
- [x] Create a draft from a domain and record scope self-attestation in the workspace
- [x] Verify the workflow and loopback security boundaries in browser and API tests

Testing result: 172 backend tests passed with two existing deprecation warnings. The frontend production build and Chrome setup verification passed.

### Milestone 1.7 ? Human-Readable Investigation Reports

- [x] Approve the report layout and browser print-to-PDF approach
- [x] Render a report from stored findings, evidence references, and scope status
- [x] Label incomplete and truncated sections clearly
- [x] Verify screen and print layouts using the synthetic investigation

Testing result: 172 backend tests passed with two existing deprecation warnings. The frontend production build and Chrome print and navigation checks passed.

### Milestone 1.8 ? Draft Investigation Cleanup

- [x] Add explicit confirmation for deleting a mistyped draft
- [x] Protect confirmed, evidence-bearing, and stale records from permanent deletion
- [x] Add reversible archive and restore for scope-confirmed investigations
- [x] Document how to enter `N/A` for an unavailable authorization reference
- [x] Verify retention, same-origin restrictions, and the narrow-screen workflow

Testing result: 180 backend tests passed with two existing deprecation warnings. The production build and Chrome draft cleanup and archive checks passed.

---

## Current Milestone

Release execution now follows the [December v1.0 schedule](#december-v10-release-schedule) and the approved ten-section roadmap below. Earlier milestone notes are historical.

Last completed milestone: 1.8 ? Draft Investigation Cleanup

Next proposed milestone: 2.1 — Public Domain Registration Evidence. Select and approve one registry integration before implementation.

## Upcoming Milestones

The workspace now has working Domain and Reports navigation. Organization research is a proposed separate investigation type for official profiles, filings, announcements, and sourced coverage. Review the scope for any Person workflow separately. A shared evidence model should preserve source attribution without mixing observations about domains, organizations, and individuals.

The next Domain workflow should connect scoped investigations to permitted public records or operator-provided assessment evidence and verify the evidence chain with controlled fixtures. Each reliability percentage needs a rule suited to the specific claim and source.

### Milestone 1.9 ? Public Domain Records

- [x] Approve one opt-in Google Public DNS lookup for the exact domain
- [x] Connect collection runs, retained evidence, observations, and nameserver relationships
- [x] Show provider disclosure, progress, and outcome in the workspace
- [x] Verify mocked results, duplicate requests, limits, and error handling
- [x] Verify one live request for an owned or explicitly authorized domain

### Next milestone — Investigation Retention and Deletion

Add an archive-first permanent deletion workflow with exact-domain confirmation. Preserve shared records and block deletion during collection.

### Milestone 2.0 follow-up ? Public Domain Registration Evidence

- [x] Select and approve one public registry provider
- [x] Add bounded Verisign RDAP for exact registered .com and .net domains
- [x] Preserve typed observations and a privacy-filtered extract
- [x] Verify the report and workspace with mocked responses
- [x] Verify a single live lookup for an explicitly authorized domain

### Evidence Intake from the Workspace

- [x] Expose the existing JSON import in active, scope-confirmed investigations
- [x] Verify scope, size, schema, preservation, SHA-256, normalization, and duplicate handling
- [x] Verify atomic rollback, evidence navigation, and narrow-screen upload

Committed as `dff9ffe`. All 204 backend tests and the production build passed before commit. The Chrome upload workflow passed during milestone verification.

### Emerging Vulnerability Intelligence — NVD synchronization

The workspace Advisories page advances NVD synchronization one page per operator action. It stores original responses, immutable revisions, and a resumable checkpoint. NVD focused CVE and keyword lookups remain available through existing integrations.

Live verification confirmed one page of 50 advisories, byte-for-byte evidence downloads, and every revision pointer. See the [verification record](DEVELOPMENT_LOG.md#nvd-advisory-synchronization).

### Software Applicability Assessment

Use **Assess advisory applicability** in a confirmed investigation's **Software inventory** section. Select an entry on the current page, select a saved revision or search by CVE ID, and confirm the CPE product identity. The result includes the supporting inventory and advisory evidence.

### Saved Assessments and Reporting

Use **Save assessment** after reviewing a result. Saved results appear in the investigation's **Software assessments** section and in the readable and JSON reports. Ecosystem-specific version ranges and automated reassessment remain future work.

Implementation and manual verification are complete. The offline demo's earlier save error was resolved by restarting the stale backend and migrating a preserved copy of its database. See the [development log](DEVELOPMENT_LOG.md#saved-assessments-and-reporting).

### Domain Registration History

The workspace Registration section and both report formats compare the latest two usable saved Verisign RDAP snapshots for the same confirmed registered domain and source. They show previous and current registration status, public registrar IANA ID, registration time, last change, registry expiry, and registrar expiry. Review snapshot selection and field-level results with offline fixtures. A future milestone can add manual historical snapshot selection.

### Future phases

OSV and GitHub retrieve named advisories and carry alias and package information. CISA KEV supplies catalog and remediation context. EPSS supplies dated CVE-level probability data for defensive prioritization. Neither KEV nor EPSS determines whether a specific inventory item is affected.

1. Review multi-page live coverage, longer-term retention, and coverage monitoring before unattended synchronization. Track withdrawn and superseded records using source semantics.
2. Deduplicate through explicit CVE, GHSA, and OSV aliases. Preserve vendor and source attribution, version ranges, fixed versions, patch guidance, and disagreements.
3. Extend the exact-version assessment with supported ecosystem-specific version comparisons. Reassess affected records when advisory or inventory versions change and preserve the earlier results.
4. Report **Applicable** when comparable evidence supports a match, **Potentially applicable** when conditions remain unresolved, **Not applicable** when comparable evidence explicitly excludes the item, and **Insufficient evidence** when required facts or comparison rules are missing. Link decisions to evidence and vendor remediation. Applicability does not establish exploitability.
5. Consider CycloneDX and SPDX imports once the matching contract is stable. Verify changes with synthetic advisories and inventories. Keep the workflow focused on patching and remediation.

## Approved consolidated Domain Investigation roadmap

The ten-section roadmap is approved. Each major milestone completes a functional section within its agreed v1.0 scope. Present the section plan for approval before coding. Connector work, individual record types, comparison controls, and report components are internal tasks. Preserve existing workflows and exports during delivery. Domain Investigation comes first. Person OSINT and Organization OSINT will each receive a separate plan after Domain Investigation is complete.

| Priority and section | Current implementation | Remaining scope and expected output | Section acceptance |
|---|---|---|---|
| 1. Registration intelligence | Complete for v1.0. Exact .com/.net Verisign RDAP, structured WHOIS extracts across TLDs, and registration history. | See future enhancements below. | Browser and reports distinguish source, expiry types, unsupported domains, missing fields, and conflicting claims. Tests verify privacy boundaries and provenance. |
| 2. DNS intelligence | Complete for v1.0. Opt-in exact-domain A, AAAA, NS, MX and CNAME through Google Public DNS. | See [offline verification](DNS_TESTING.md). Keep name discovery under Subdomain Intelligence and historical pair selection under Historical Intelligence. | Main workspace manual verification, offline browser checks, and backend regressions passed. |
| 3. SSL/TLS certificate intelligence | Complete. Committed as `881eb34`. | Opt-in, exact-name Cert Spotter collection with supplemental PEM intake. | See [offline verification](TLS_TESTING.md). |
| 4. Subdomain intelligence | Implemented, awaiting review. | Opt-in passive Cert Spotter collection in a scope that explicitly includes subdomains. | Scope, deduplication, and evidence references verified with fictional records. See [offline verification](TLS_TESTING.md). |
| 5. HTTP security header analysis | Complete in local commit `6fdad27`. | Automated scoped header assessment with evidence and coverage counts. | See [verification guide](HTTP_HEADERS_TESTING.md). |
| 6. Passive Network Intelligence | Live Shodan deferred until after v1.0. | Preserve existing assessment evidence and disclose unavailable passive coverage. | See [provider evaluation](NETWORK_EVIDENCE_TESTING.md). |
| 7. Technology and software inventory | Partial. Scoped JSON import, deduplication, and original evidence links work. | Finish the asset-level inventory view and explicit product and version identity handling. Show observed software and versions, including unknowns and source disagreements. Treat other formats as scope decisions. | Verify valid and malformed intake, repeat imports, unchanged original values, identity ambiguity, and traceable export. |
| 8. Vulnerability intelligence and applicability | Partial. Existing advisory integrations, NVD sync and revision evidence, and exact-version saved assessments work. | Add supported version comparisons and reproducible reassessment for authorized inventories. Show applicability, uncertainty, evidence, and sourced remediation. Extend source coverage only after review. | Test applicable, potentially applicable, not applicable, and insufficient evidence outcomes, including ambiguous logic and advisory updates. Retain prior decisions. Applicability does not establish exploitability. |
| 9. Historical intelligence | Partial. Latest-pair NS and registration comparisons work. | Add authorized historical pair selection as an internal task. Build a timeline that shows when each comparable record was observed and what changed. | Test older pairs, mismatched scope and sources, missing fields, and consistent workspace and report results. |
| 10. Integrated investigation and reporting | Partial. Confirmed scope, individual collection actions, workspace, evidence preview, readable and JSON reports, archiving, and deletion work. | Integrate approved source actions, supplied evidence, coverage, and reporting into one workflow. Show useful results as they become available, including disabled, failed, and incomplete sections. Begin shared workflow conventions in section 1. | Exercise the full scope-to-report workflow with offline fixtures, including partial failure and retry. Verify consistent results and evidence links across workspace, readable report, and JSON. |

### Shared definition of done

- Use approved automatic collection and process available authorized evidence in the normal workflow. Keep manual intake outside that interface. Explain unavailable information, including HTTP or network evidence with no configured source.
- The normal workspace workflow includes backend validation, functional controls, readable results, and actionable loading, empty, error, and partial-coverage states.
- Use plain-language results first. Keep hashes, JSON pointers, CPE identifiers, and rule versions accessible through evidence or details views and JSON export.
- Preserve source attribution, timestamps, scope, and traceable evidence. Keep observations, applicability assessments, and supported findings distinct. Confidence stays Not assessed until an explainable methodology is approved.
- Verify with offline automated tests, production build, and desktop and narrow-screen browser checks. Exercise supported live sources only after approval. Update the architecture, connector documentation where relevant, and development log before closeout.
- Provide ready-to-use synthetic test data and simple browser instructions for each completed section. Record optional improvements in the backlog and close the section when its approved acceptance criteria pass.
- Track usability and visual work in the [UI/UX backlog](DESIGN.md#uiux-review-backlog). Fix issues that block operation during development. Schedule the comprehensive redesign after the core investigation modules.

Confidence stays Not assessed until there is an approved and tested methodology. Its eventual presentation should explain the relevant evidence, source reliability, corroboration, and limitations.

Preserve the [approved workspace design](DESIGN.md) and address functionality-blocking responsiveness issues as they are found.

### Registration Intelligence v1.0

**Purpose.** Answer who the public registry lists as registrar, when the domain record was created or updated, when registry and registrar expiry are reported, and what statuses the source recorded. Keep the results useful when the provider omits information or two records disagree.

**Sources and formats.** Keep the existing opt-in Verisign RDAP lookup for exact confirmed registered .com and .net domains. Structured WHOIS intake accepts any exact confirmed domain supported by the investigation workflow. The extract requires an operator-stated source and observation time and accepts the documented public registration fields. See [synthetic verification](REGISTRATION_TESTING.md). Live WHOIS, free-text parsing, and additional registries remain in the backlog.

**Workspace workflow.** Open a confirmed investigation and select Registration. Run the existing RDAP lookup or upload the supplied WHOIS extract. Show the source, what the action covers, progress, and errors at the point of action. Display a plain-language summary followed by observations and history. Expand evidence details for the stored extract, digest, field locator, and timestamps. The readable and JSON reports use the same summary and evidence references.

**Output rules.** Show domain, registrar name and IANA ID, registration, last-change and expiry dates, status explanations, registered nameservers, and reported DNSSEC delegation. Age and time until reported expiry are derived and labelled. The newest observation time is selected per field. Divergent claims at that same time are shown as Conflicting evidence, and older observations remain available separately. Use Unavailable if there is no observation. Keep registry, registrar and unspecified expiry separate. Registration records cannot establish ownership, security impact, or present control. The existing same-source history remains available.

**Internal implementation tasks.** Define and validate a bounded UTF-8 JSON contract with an explicit timezone and exact-domain scope check. Reject unexpected keys, oversized input, and invalid or duplicate fields. Preserve accepted sanitized extract bytes with SHA-256, source and observation time, and import time. Reuse the existing evidence and typed registration observation tables and link every value to its source field. Use the local same-origin write guard, investigation lock, and atomic persistence. Reuse a previous import for identical bytes and keep later observations independently traceable. Build the registration summary backend and share it across workspace and reports. Verify archive and deletion behavior. No new dependency or migration is proposed.

**Limitations.** The supplied extract is attributed to the operator and their stated source. The version-one allowlist limits coverage, and evidence verification confirms the stored bytes and links. Optional expansion includes additional registries, additional import formats, historical pair selection under Historical Intelligence, and scheduled monitoring.

**Completion criteria.** Automated tests cover valid, malformed, oversized, duplicate, out-of-scope, and archived imports, privacy filtering, atomic rollback, timestamps, digest verification, evidence links, and observed, unavailable, and conflicting fields. Existing RDAP, history, reports, and retention regressions pass. Provide an offline fixture set that exercises success, disagreement, and missing fields, plus browser steps for upload, evidence preview, history, and both report formats. Verify the production build and desktop and narrow-screen browser flows. Update the development log, architecture, connector documentation, and roadmap before closeout.

### Future enhancement backlog

- Registration: broader live RDAP coverage using independently approved registry endpoints, alternate structured import formats, and monitoring subject to separate approval. Registration v1.0 is closed.
- DNS: additional record types and batch controls can be reviewed after v1.0. DNS historical selection belongs to Historical Intelligence.
- Certificates: chain and revocation assessment and additional import formats require separate review.

### Certificate Intelligence v1.0 automatic collection

The approved [Cert Spotter CT Search API](https://sslmate.com/help/reference/ct_search_api_v1) looks up only the exact confirmed name, with subdomain and wildcard expansion disabled. The existing collection run and evidence paths retain one bounded filtered page with source, retrieval time, digest, and links to issuance entries. Coverage is limited to the first page. The connector does not contact the investigated host.

Show issuer, names, and validity dates as public issuance records. Current deployment, trust, revocation, and comprehensive historical coverage remain unverified. Keep the existing PEM form as supplemental evidence. Verify the primary button without a file upload through a mocked provider response, including matching records, unrelated names, empty results, failures, and rate limiting. Confirm that workspace, evidence, and both reports agree. No additional milestone is required.

## December v1.0 release schedule

Person and Organization research now show an unavailable state pending approval of automated sources. OpenAlex and the Research Organization Registry are candidates for a bounded scholarly workflow. The final release checks still include clean setup, manual print review, publication hygiene and owner approval.

**Subdomain availability issue resolved.** The main investigation excludes subdomains. The status endpoint now explains that restriction instead of offering a lookup. The start endpoint was verified to reject the request before contacting the provider. The permitted collection path passes with controlled records.

Target December 14, 2026. Final deadline December 17, 2026. December 14 is a release-candidate target if the remaining core sections pass promptly. December 17 is the realistic public-release window given the new modules, design work, and verification.

| Date | Delivery and acceptance |
|---|---|
| Dec 10 | Close Subdomain Intelligence, implement HTTP header intake and reporting, and run regression and browser checks. |
| Dec 11 | Review Shodan access for Passive Network Intelligence and finish software inventory identity and evidence views. |
| Dec 12 | Finish scoped vulnerability applicability, historical selection, and the Domain investigation workflow and report integration. Review each section against its acceptance criteria. |
| Dec 13 | Implement basic Person and Organization workflows with attributed public professional or official organizational records, using controlled fixtures where live sources lack approval. |
| Dec 14 | Exercise core workflows end to end, improve dashboard and navigation, and assess release-candidate readiness. |
| Dec 15 | Finish shared A4 PDF reporting and essential responsive and accessible workflow fixes. |
| Dec 16 | Verify fresh setup, security and configuration defaults, synthetic data isolation, screenshots, license, README, and release notes. |
| Dec 17 | Fix release blockers, rerun the affected checks, and request approval for the public push. |

**Completed.** Registration, DNS, certificates, and passive subdomain records. HTTP security headers are implemented in the working tree and await closeout.

**Required.** Finish the Domain review-to-report workflow with existing evidence, software applicability and history. Ship basic Person and Organization research limited to attributed professional and official public records respectively. Finish the branded PDF and verify the portfolio release on a clean setup. Track unfinished work here in one release queue. Review significant architecture and provider decisions and obtain commit and push approval under the existing rules. See [project handoff](PROJECT_RULES_AND_HANDOFF.md).

**Approval gates.** New live data sources, significant architecture changes, dependencies, local commits, and the public push require approval. Verified fixture or supplied-evidence workflows can proceed within approved scope. An unavailable or unapproved source must remain clearly identified.

**Deferred.** Live Shodan, optional sources and imports, broader registration coverage, background monitoring, and cosmetic improvements beyond the release usability baseline. If delivery slips, trim optional breadth and visual polish before reducing security, evidence integrity, or verification.

## Development Rules

1. Verify implementation before marking tasks complete.
2. Preserve established architectural decisions.
3. Update DEVELOPMENT_LOG.md and NEXT_STEPS.md after verified milestones.
4. Keep architecture and connector documentation aligned with implementation.
5. Keep core functionality independent of AI providers.
6. Respect authorized access boundaries.
7. Obtain approval before committing.

## UI refinement review

Review the local preview and screenshots before committing. Restart older servers with the updated backend before using permanent Desk deletion. Gold branding is now in the review candidate.

Review the updated dashboard motion and antique-gold Domain Research pattern on the local preview before approving any commit.

## Public release gate

Review the final local candidate and screenshots. Review earlier personal path metadata and author information before sharing repository history. The index predates the verified working copy. Review the complete file selection before authorizing a commit. Review the new gold arch and silver calligraphy in the updated screenshots. Run hosted CI when authorized. No publication is approved.

## Final publication review

Only the reviewed release files should be considered for publication. The older staged snapshot contains a local path and obsolete assets. Keep the current development repository private. A separate verified source snapshot with new public history and a reviewed author identity is the preferred option subject to approval. Artwork permissions were confirmed by the owner on 31 December 2026. Hosted Windows and Linux checks are pending.

## Investigation usability and reporting / 2027-01-01

Owner review pending for Desk, Graph and reporting. PDF export uses the browser Save as PDF destination. A direct binary download would require a PDF renderer or browser automation in the application. Keep fictional review files out of distribution. Refresh the separate release candidate only after approval.

## Camera, text and Sakura Room

Review the Sakura Room training case and camera transitions. Review the clean Sakura candidate separately from prior archives. Keep all distribution and Git operations pending owner approval.
