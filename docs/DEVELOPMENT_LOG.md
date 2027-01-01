## 2026-12-30 | Local Desk release candidate

Added launcher, migrated case storage, interactive Desk, evidence review, fictional case, export and recovery. Windows Python 3.12 clean environment passed 276 tests and pip check. TypeScript and Vite passed with a chunk warning. Launcher smoke tests cover restart, foreign origin denial, backup and restore. Corrected the test GET request to mirror same-origin browser reads. Upgrade checks on a database copy preserved seven investigations and fourteen evidence payloads. Chrome checks included board editing, persistence, inspector, graph, timeline, 100 cards with 150 links and seven-page A4 output. Screenshots use fictional records. Hosted CI and publication remain pending.

## Milestone 0.3 — Database Foundation

Status: Completed

- Configured centralized database settings.
- Created SQLAlchemy declarative base.
- Configured SQLite database engine.
- Implemented database session management.
- Created Connector model.
- Created Source model.
- Created CollectionRun model.
- Created IntelligenceItem model.
- Configured Alembic migrations.
- Generated initial database migration.
- Applied initial database migration.
- Added database health endpoint.

### Database

Engine: SQLite

ORM: SQLAlchemy

Migration tool: Alembic

Database file: bayyinah.db

### Database Tables

- connectors
- sources
- collection_runs
- intelligence_items

### API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | / | Application information |
| GET | /api/v1/health | API health |
| GET | /api/v1/health/database | Database connectivity |

## Milestone 0.4 — Connector and Source Management APIs

Status: Completed

- Created Pydantic schemas for Connector creation, updates and responses.
- Created Pydantic schemas for Source creation, updates and responses.
- Implemented Connector management API.
- Implemented Source management API.
- Registered Connector and Source routers.
- Implemented connector creation, listing, retrieval and updating.
- Implemented source creation, listing, retrieval and updating.
- Added request validation and response serialization.
- Added handling for missing connectors and sources.
- Added connector reference validation when creating and updating sources.
- Implemented partial updates using PATCH.
- Verified all five API testing stages successfully through Swagger.

### Connector API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/v1/connectors/ | List connectors |
| POST | /api/v1/connectors/ | Create connector |
| GET | /api/v1/connectors/{connector_id} | Get connector |
| PATCH | /api/v1/connectors/{connector_id} | Update connector |

### Source API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/v1/sources/ | List sources |
| POST | /api/v1/sources/ | Create source |
| GET | /api/v1/sources/{source_id} | Get source |
| PATCH | /api/v1/sources/{source_id} | Update source |

### Testing Results

1. Connector creation — Passed.
2. Connector retrieval and listing — Passed.
3. Source creation — Passed.
4. Source retrieval and listing — Passed.
5. Connector partial update — Passed.

### Notes

- Connector and Source records are stored in the existing SQLite database.
- Permanent deletion endpoints have not been implemented.
- Automated backend tests are pending.
- External intelligence collection has not yet been implemented.---

## Milestone 0.5 — Automated Backend Testing

Status: Completed

### Implementation

- Installed and configured pytest.
- Created the backend automated testing structure.
- Configured an isolated in-memory SQLite test database.
- Implemented shared pytest fixtures in conftest.py.
- Configured FastAPI dependency overrides for database isolation.
- Updated database health endpoint to use the shared database dependency.
- Implemented automated health endpoint tests.
- Implemented automated Connector API tests.
- Implemented automated Source API tests.
- Verified development database isolation.

### Test Files

| File | Purpose |
|---|---|
| backend/tests/conftest.py | Shared fixtures and test database configuration |
| backend/tests/test_health.py | Health endpoint tests |
| backend/tests/test_connectors.py | Connector API tests |
| backend/tests/test_sources.py | Source API tests |

### Testing Results

Total tests: 15

- Health endpoint tests — Passed.
- Connector API tests — Passed.
- Source API tests — Passed.

Overall result: 15 passed.

### Important Notes

- Tests use an isolated in-memory SQLite database.
- The development database is not used for automated API tests.
- FastAPI dependency overrides provide the test database session.
- Automated tests can be executed using pytest -v.
- The Starlette/httpx deprecation warning may require attention during future dependency maintenance.

---

## Milestone 0.6 — Reusable Connector Framework

Status: Completed

### Intelligence Records

- Implemented the standardized IntelligenceRecord model.
- Added external ID, title, content and source URL fields.
- Added content type and verification status.
- Added publication and collection timestamps.
- Implemented tags with independent default lists.
- Added validation and rejection of unexpected fields.

### Connector Base Framework

- Implemented the abstract BaseConnector class.
- Created the reusable ConnectorConfig model.
- Implemented connector configuration validation.
- Implemented the connector execution lifecycle.
- Added validation of connector execution results.
- Implemented configuration and execution exceptions.

### Connector Registry

- Implemented ConnectorRegistry.
- Added connector registration and discovery.
- Added duplicate registration protection.
- Added invalid connector validation.
- Added missing connector handling.
- Implemented a shared connector registry.

### Package Structure

- Organized connector framework exports through connectors/__init__.py.
- Added automated tests for connector records, base classes, registry and package exports.

### Testing Results

39 tests passed at the completion of this milestone.

### Notes

- The connector framework is reusable and independent of individual intelligence sources.
- No external intelligence collection was implemented in this milestone.
- Database persistence and CollectionRun integration remain pending.

---

## Milestone 0.7 — NVD Connector and Collection API

Status: Completed

### NVD Connector

- Integrated the public NVD CVE API 2.0.
- Implemented NVD-specific configuration validation.
- Supported CVE ID searches.
- Supported keyword-based vulnerability searches.
- Added configurable result limits.
- Implemented asynchronous HTTP requests using HTTPX.
- Implemented NVD response parsing and normalization.
- Converted NVD vulnerability information into IntelligenceRecord objects.
- Extracted CVE identifiers, descriptions, publication dates and CWE tags.
- Added NVD source attribution through vulnerability URLs.
- Implemented HTTP error handling.
- Added mock HTTP transport for automated testing.

### Built-in Connector Registration

- Created the built-in connector registration module.
- Registered NVD in the shared connector registry.
- Implemented automatic connector registration during FastAPI application startup.
- Added application startup integration tests.

### Collection Service

- Implemented a reusable intelligence collection service.
- Integrated connector discovery through the shared registry.
- Implemented connector execution through the service layer.
- Added connector configuration error handling.
- Added connector execution error handling.
- Added handling for unavailable connectors.

### Collection API

- Created CollectionRequest and CollectionResponse schemas.
- Implemented the Collections API router.
- Registered the Collections router with the API v1 router.
- Implemented the collection execution endpoint.
- Added request validation and appropriate HTTP error responses.
- Verified successful collection responses through Swagger.

### API Endpoint

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/v1/collections/ | Execute a registered connector and return intelligence records |

### Testing Results

58 tests passed.

2 non-blocking warnings remain.

### Current Limitations

### Limitations at the End of Milestone 0.7

- Collection results were not yet persisted in the database.
- CollectionRun tracking was not yet integrated with the collection service.
- Automatic scheduled collection was not implemented.
- Additional intelligence connectors had not yet been integrated.

The persistence and CollectionRun limitations were addressed in Milestone 0.8.

### Notes

- NVD is the first implemented external intelligence connector.
- Automated tests use mocked HTTP responses rather than depending on the live NVD API.
- The collection service is independent of the FastAPI API layer.


---

## Milestone 0.8 — Collection Persistence and History

Status: Completed

### Collection Persistence

- Integrated the collection service with the SQLAlchemy database session.
- Implemented persistence of IntelligenceRecord objects.
- Associated intelligence records with their configured Source.
- Implemented duplicate detection using source_id and external_id.
- Updated existing intelligence records when matching records are collected again.
- Tracked newly created and updated records separately.

### Collection Run Tracking

- Created CollectionRun records when collection begins.
- Implemented collection run status tracking.
- Recorded collection start and completion timestamps.
- Tracked the number of records collected.
- Implemented failed collection run tracking.
- Added error handling for connector and persistence failures.

### Collection History API

- Implemented collection history retrieval.
- Added newest-first ordering.
- Added pagination using skip and limit.
- Added optional source_id filtering.
- Implemented total matching record count.
- Added response schemas for collection history.

### API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/v1/collections/ | Execute collection and persist intelligence |
| GET | /api/v1/collections/ | Retrieve collection history |

### Automated Testing

- Added collection history endpoint tests.
- Tested newest-first ordering.
- Tested pagination.
- Tested source-based filtering.
- Tested empty history responses.
- Retained existing collection execution and error-handling tests.

### Manual Verification

- Verified live NVD collection through Swagger.
- Verified intelligence record persistence.
- Verified duplicate collection updates existing records.
- Verified collection run history.
- Verified pagination and empty-page behavior.
- Verified source-based history filtering.

### Testing Results

Total automated tests: 63

Overall result: 63 passed.

### Notes

- SQLite remains the development database.
- Collection history is available through the Collections API.
- Scheduled collection is not yet implemented.
- Additional intelligence sources remain planned.


---

## Milestone 0.9 — Intelligence Retrieval and Search API

Status: Completed

### Intelligence Retrieval

- Created the Intelligence API router.
- Implemented intelligence listing.
- Implemented individual intelligence record retrieval.
- Added response schemas for intelligence records and paginated results.
- Added newest-first ordering using collection timestamps and record IDs.
- Implemented pagination using skip and limit.
- Added handling for missing intelligence records.

### Filtering

- Added filtering by source_id.
- Added filtering by content_type.
- Added filtering by verification_status.
- Ensured filters can be combined with keyword search.

### Keyword Search

- Implemented case-insensitive keyword search.
- Added partial matching against intelligence titles.
- Added partial matching against intelligence content.
- Added support for combined filtering and keyword search.

### API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/v1/intelligence/ | List and search intelligence records |
| GET | /api/v1/intelligence/{item_id} | Retrieve an individual intelligence record |

### Automated Testing

- Created backend/tests/test_intelligence.py.
- Tested intelligence listing.
- Tested newest-first ordering.
- Tested pagination.
- Tested individual record retrieval.
- Tested missing-record handling.
- Tested empty results.
- Tested source filtering.
- Tested content-type filtering.
- Tested verification-status filtering.
- Tested title keyword search.
- Tested content keyword search.
- Tested case-insensitive search.
- Tested combined filtering and search.

### Manual Verification

- Verified intelligence listing through Swagger.
- Verified individual record retrieval.
- Verified pagination.
- Verified all three filters.
- Verified keyword searches against stored NVD intelligence.
- Verified combined filtering and keyword search.
- Confirmed successful API responses.

### Search Architecture Decision

- Evaluated whether SQLite FTS5 is necessary at the current development stage.
- Retained the existing SQLAlchemy-based case-insensitive partial matching implementation.
- Deferred FTS5 integration until data volume or search performance justifies it.
- Current keyword search covers title and content fields.

### Testing Results

Total automated tests: 76

Overall result: 76 passed.

### Notes

- SQLite remains the development database.
- Intelligence retrieval is available through the API v1 router.
- No database migration was required.
- Full-text search optimization remains a future consideration.

---

## Milestone 1.0 — Additional Vulnerability Intelligence Sources

Status: Completed

### CISA Known Exploited Vulnerabilities (KEV)

- Implemented the CISA KEV connector.
- Integrated the public CISA KEV JSON catalog.
- Normalized CVE identifiers, descriptions, vendor and product information.
- Extracted catalog dates, required actions, ransomware-use information and CWE identifiers.
- Added source attribution and tags.
- Implemented HTTP error handling and mock HTTP tests.

### Exploit Prediction Scoring System (EPSS)

- Implemented the FIRST EPSS connector.
- Integrated the public EPSS API.
- Added CVE ID-based lookups.
- Implemented CVE identifier validation, normalization and deduplication.
- Extracted EPSS scores, percentiles and scoring dates.
- Added source attribution and normalized intelligence records.
- Implemented mock HTTP tests.

### Open Source Vulnerabilities (OSV)

- Implemented the OSV connector.
- Integrated the public OSV vulnerability API.
- Added advisory ID-based lookups.
- Implemented advisory ID validation and normalization.
- Extracted summaries, descriptions, aliases, affected packages, ecosystems, version information and references.
- Added publication and modification timestamps.
- Implemented handling for unavailable advisories and invalid responses.
- Added mock HTTP tests.

### GitHub Public Security Advisories

- Implemented the GitHub Public Security Advisories connector.
- Integrated the public GitHub REST API.
- Added GHSA ID-based advisory lookups.
- Implemented GHSA identifier validation, normalization and deduplication.
- Extracted CVE identifiers, summaries, descriptions, advisory types and severity.
- Extracted affected packages, ecosystems, vulnerable version ranges and patched versions.
- Extracted CVSS v3/v4 information, CWE identifiers, references and publication dates.
- Added GitHub source attribution.
- Implemented HTTP error handling, response validation and mock HTTP tests.
- Corrected advisory ID comparison to handle case differences in API responses.

### Built-in Connector Registration

Registered all five vulnerability intelligence connectors:

- NVD
- CISA KEV
- EPSS
- OSV
- GitHub Public Security Advisories

Updated built-in connector registration tests to verify all five connectors.

### Connector Execution Diagnostics

- Added logging to the BaseConnector execution error handler.
- Added exception traceback logging for improved backend diagnostics.
- Preserved generic connector execution errors at the application interface.

### Manual Verification

- Created the GitHub connector database record.
- Created the GitHub Security Advisories source record.
- Verified live collection of GHSA-jfh8-c2jp-5v3q.
- Confirmed one record collected and one record created.
- Verified the persisted advisory through the Intelligence API.
- Verified successful collection history through the Collections API.
- Confirmed the successful collection run had status `completed` and no error message.

### Database

- No database schema changes were required.
- Existing Connector, Source, CollectionRun and IntelligenceItem models were reused.
- GitHub connector and source records were created using the existing management APIs.

### Automated Testing

- Added dedicated automated tests for CISA KEV, EPSS, OSV and GitHub Security Advisories.
- Updated built-in connector registration tests.
- Verified the complete backend test suite.

Total automated tests: 141

Overall result: 141 passed.

### Notes

- All five connectors use public vulnerability intelligence sources.
- Connector implementations use mocked HTTP responses for automated testing.
- GitHub collection, persistence, intelligence retrieval and collection history were additionally verified through the live API.
- Vulnerability intelligence records retain source attribution.
- Scheduled collection and intelligence correlation remain future work.

---

## Milestone 1.1 ? Investigation and Evidence Foundation

Implemented the local investigation API, fixed scope confirmation with explicit self-attestation, and bundled offline DNS snapshots. Evidence retains original bytes, source attribution, UTC timestamps, and SHA-256 digest. The address difference finding cites two historical assertions. The investigation stays ready for subsequent snapshots.

Fixture ingestion is disabled by default. The 256 KiB default cap is configurable. The API uses direct loopback access for development and testing. No live provider is used by this workflow. Legacy source/run/item references are deferred until an adapter can supply trustworthy provenance.

Revision `b4a01e11c001` adds the investigation tables after `429668071534`. Existing connector and intelligence records stay in their original tables.

Verified 147 tests with two existing Starlette deprecation warnings. The test process blocked external socket connections and DNS resolution. Verification covered fresh and populated upgrades, metadata comparison, downgrade, cross-investigation foreign keys, idempotent and concurrent retries, rollback, and the end-to-end evidence chain. All database migration testing used disposable databases.

The next proposed milestone is design review for one permitted passive source adapter.

## Milestone 1.2 ? NVD Advisory Evidence

### Implementation

- Added opt-in local lookup of one operator-supplied CVE ID through the existing NVD connector.
- Added revision `c7ea012c0012` to link typed advisory observations to preserved evidence and collection runs.
- Stored exact response bytes, digest and timestamps. Preserved each intentional refresh and returned the original observation on successful request replay.
- Kept existing normalized intelligence APIs compatible. Advisory observations make no asset applicability decision.

### Testing Results

153 passed with two existing Starlette deprecation warnings. External network access was blocked for the test process. Mocked API tests covered scope, opt-in, evidence integrity, revised responses, replay, rate limits, oversized responses and mismatched IDs. Migration coverage verified the new head on disposable databases. No live NVD request was made.

## Milestone 1.3 ? Software Inventory Evidence

### Implementation

- Added offline JSON import and a paginated inventory view for a confirmed investigation.
- Preserved exact uploaded bytes, digest, and timestamps and linked each entry to its domain asset and JSON pointer.
- Kept vendor and version optional. Preserved version strings as reported and kept earlier snapshots available.
- Added revision `d2a10f130013` following the advisory evidence revision.

### Testing Results

155 passed with two existing Starlette deprecation warnings. External networking was blocked for the test process. Verification covered exact evidence bytes, version history, missing versions, pagination, investigation isolation, replay, mixed scope rejection, duplicate JSON keys, payload limits, and migration compatibility.

## Milestone 1.4 ? Investigation Report Foundation

### Implementation

- Added a versioned, read-only JSON report and optional download.
- Combined scope, evidence, observations, inventory, advisories, and findings in one consistent SQLite read snapshot.
- Included links to original evidence and section detail endpoints, with coverage flags for empty or truncated sections and findings with missing support.
- Kept original payloads and operator authorization notes outside the report. No schema migration was needed.

### Testing Results

157 passed with two existing Starlette deprecation warnings. External network access was blocked for the test process. API tests verified the draft and populated report, downloads, evidence links, truncation, missing support, and investigation isolation.

## Milestone 1.5 ? Investigation Workspace

### Implementation

- Built a local read-only workspace with the approved Obsidian colors, Bayyinah logo and header lockup, and Arabic-inspired geometric pattern.
- Added paginated investigation discovery, a report overview, and section views for findings, evidence, observations, inventory, and advisories.
- Added evidence preview and report download using existing reads. Existing scope and import APIs remain the creation workflow.
- Served the built app from FastAPI on the same origin. No schema migration was required.

### Testing Results

159 backend tests passed with two existing Starlette deprecation warnings. TypeScript and the Vite production build passed. In headless Chrome with a disposable SQLite database and synthetic fixtures, verified the empty list, opening a saved investigation, logo and pattern loading, desktop evidence preview, JSON download, and the stacked mobile layout.

### Local database repair and workspace verification

The local installation was still at `429668071534`. SQLite raised `no such table: investigations` when the workspace requested its list. Created and verified a SQLite backup, then applied the three pending migrations through `d2a10f130013`. Compared every original row with the backup and verified that the two connectors, two sources, six collection runs, and two intelligence items were unchanged.

Verified the successful empty state in Chrome at port 8000 before loading the synthetic demonstration. Repeated the seed command and checked that it reused the same investigation. Verified the labelled workspace, original evidence links, and JSON report against the migrated local database. The production frontend build passed and 161 backend tests passed with two existing deprecation warnings.

### Obsidian ornament refinement

Replaced the radial line pattern with an original Persian-inspired eight-point star-and-cross tessellation. The local SVG uses muted steel-blue linework, an 8% header opacity, and a 5.5% canvas opacity that drops to 4% on narrow screens. Radial masks fade the ornament toward the center and bottom.

The TypeScript and Vite production build passed. Captured and inspected Chrome screenshots of the local synthetic investigation at 1440, 820, and 390 pixels wide. Verified that the evidence preview opens, the layout has no page-level horizontal overflow at those sizes, the ornament ignores pointer input and is hidden from assistive technologies, and the evidence panel's primary text contrast is 14.4:1.

### Interwoven reference refinement

Redrew the approved reference as an original seamless double-outline ribbon tile. The SVG uses only `#A8B9D4` on transparency. One CSS layer spans the header and upper canvas with a fixed 20% maximum opacity and separate horizontal and vertical fades. Extended the layer on narrow screens so the fade reaches the canvas below the navigation.

The production build passed. Captured Chrome screenshots at 1440, 820 and 390 pixels wide, verified the layer reaches the main canvas, and checked evidence interaction, the decorative accessibility attributes, and the absence of horizontal page overflow. Evidence-panel primary text contrast measured 14.4:1 at all three widths.

### Navbar surface refinement

Applied the existing Midnight Blue token, softened the one-pixel divider, and added a diffuse shadow. The weave asset and layer were untouched. The production build passed and Chrome verified the continuous pattern and evidence preview at desktop, tablet and mobile widths.

### Milestone 1.5 final review

Verified the running local application against SQLite at Alembic head `d2a10f130013`. Alembic detected no pending schema operations. SQLite integrity and foreign-key checks passed, and legacy rows matched the pre-upgrade backup. The live synthetic report returned three evidence records, two DNS observations, one software inventory observation, no advisories, and one finding. Both supporting evidence digests matched their original bytes. Cross-origin and forwarded requests to the workspace and investigation list were rejected.

The backend regression suite passed with 161 tests and two existing deprecation warnings. The TypeScript check and Vite production build passed, and npm audit reported zero known vulnerabilities in the locked frontend dependencies. Chrome verified evidence preview, no page overflow, decorative accessibility, and primary evidence-panel text contrast of 14.4:1 at 1440, 820, and 390 pixels.

The approved visual identity is recorded in DESIGN.md. The approved navbar revision sets the black shadow alpha to 75%, with the woven layer painted above it. The workspace remains local and read-only. Investigation creation and imports use the API, export is JSON, and full assistive-technology testing remains outstanding.

The proposed milestone commit includes application files, the frontend lockfile and assets, tests, the demo seed, and documentation. Working previews, built output, dependency folders, databases, and backups remain outside the commit. The final commit follows the owner's conditional approval.

### Navbar shadow and favicon verification

Applied the approved 75% black alpha with a diffuse shadow below the navbar. Chrome screenshot comparisons with the shadow enabled and disabled confirmed visible separation that fades into surrounding surfaces on desktop and mobile. The original woven SVG, mask settings, and opacity were preserved.

Generated a transparent 16, 32, and 48 pixel ICO from the existing emblem and verified HTTP 200 from both the root and workspace favicon URLs. Chrome loaded the production page title and rendered the icon. The TypeScript and Vite production build passed. The backend regression suite passed with 162 tests and the two existing Starlette deprecation warnings.

### Navbar stacking correction

Raised the clipped navbar shadow above the continuous weave while keeping navigation and content above both. Chrome screenshots at 1440, 820, and 390 pixels showed aligned pattern placement and working evidence preview. Desktop screenshot comparisons confirmed that the shadow darkens the body weave and leaves the header weave unaffected. The production build passed.

### Milestone 1.5 closeout

The owner approved the stacking correction and the current frontend appearance. Verified all 162 backend tests, with two existing Starlette deprecation warnings, and the TypeScript and Vite production build. The live local synthetic demo opened the original evidence in Chrome at 320, 390, 820, and 1440 pixels without horizontal page overflow. Both favicon URLs returned HTTP 200, and Chrome loaded the favicon and tab title.

Recorded the remaining flat appearance and owner-reported responsive concerns in the UI/UX review backlog. Functionality-blocking responsive issues should be fixed as they are found. Full assistive-technology testing remains outstanding.

## Milestone 1.6 ? Local Investigation Setup

Added the workspace flow for saving a domain draft, reviewing its normalized value, and recording scope self-attestation. Drafts can be reopened from the investigation list. Existing CLI requests retain their behavior. Browser writes are limited to direct, exact-origin JSON requests to the two setup operations. No migration, new dependency, or collection operation was required.

The production frontend build and 172 backend tests passed with two existing Starlette deprecation warnings. Chrome verified invalid domain handling, normalized draft creation, resume from the list, a required attestation checkbox, reachable controls at 320 pixels, and confirmation persistence after reload on a disposable local database.

The owner manually tested and approved the implementation. Final closeout repeated all 172 backend tests, the production build, and the Chrome draft and confirmation workflow on a disposable database. The configured local database was already at Alembic head d2a10f130013.

## Milestone 1.7 ? Human-Readable Investigation Reports

Added a read-only report view, numbered evidence links to the workspace preview, and browser printing with a dedicated print stylesheet. The report preserves section limits and identifies empty, unsupported, or truncated records. The JSON download remains available. Observation rows include their linked entity values, with no database migration.

The production frontend build and 172 backend tests passed with two existing Starlette deprecation warnings. Chrome on a disposable local database verified the report and evidence link at desktop width, draft and truncated states, JSON download, the 320-pixel layout, and PDF output.

The owner reported that a mistyped domain cannot be removed from the workspace. Added draft cleanup to the roadmap for separate scope review. The proposed first slice focuses on unconfirmed, evidence-free drafts. The owner approved committing Milestone 1.7.

## Milestone 1.8 ? Draft Investigation Cleanup

Added confirmed deletion for unconfirmed, evidence-free drafts and explicit `N/A` guidance for the authorization reference. The server verifies draft eligibility and the selected row's timestamp in one transaction. Confirmed investigations and their evidence stay available. The workspace uses the exact-origin loopback policy, and no schema migration or dependency was required.

The production frontend build and 178 backend tests passed with two existing Starlette deprecation warnings. Chrome on a disposable database verified scope confirmation with `N/A`, protection of a confirmed record, cancellation, deletion, and the 320-pixel layout. No live user records were deleted during development.

### Archive and restore

Added reversible archiving for scope-confirmed investigations, including those with saved evidence. Revision `8ae1c8400018` adds one nullable timestamp. Archive changes list visibility while leaving evidence and report links available. The local SQLite database was backed up and upgraded. Verified all prior rows against the backup and checked integrity, foreign keys, and the live archive endpoint. No user investigations were archived or deleted.

Final verification passed with 180 backend tests, two existing warnings, and the production build. Chrome at 320 pixels verified the archive list, evidence access from an archived investigation, and restore on a disposable database.

The owner approved committing Milestone 1.8.

### Workspace navigation

Added working Domain and Reports destinations. Reports lists saved and archived investigations and links to readable reports and JSON downloads. The workspace reuses existing APIs and schemas. The production build passed, and Chrome at 320 pixels verified both destinations, report and evidence navigation, and the report archive on a disposable database.

## Milestone 1.9 ? Public Domain Records

Implemented the approved opt-in, exact-domain NS workflow through the existing connector registry. The new run link preserves compatibility with existing collection data. The frontend identifies the provider, reflects real running and terminal status, and links the resulting evidence. Privacy-filtered extracts are labelled, and evidence reliability remains Not assessed.

The TypeScript and Vite production build passed. All 190 backend tests passed with two existing Starlette deprecation warnings. Coverage includes exact-name enforcement, duplicate requests in flight, empty answers, response validation, timeouts, rate limits, and evidence integrity. In Chrome at 320 pixels, verified provider disclosure, starting a run against a mocked resolver, reload while running, completion, and the evidence preview on a disposable database.

Backed up the local SQLite database, applied revision `f12a01900019`, compared previous rows with the backup, and checked SQLite integrity and foreign keys. Verified that the actual local status endpoint reports Google Public DNS disabled by default. The local migration and mocked checks sent no external requests.

### Authorized live verification

Ran one exact-domain NS lookup through the production connector against Google Public DNS after the operator confirmed explicit permission. The run returned two nameserver observations. The stored response was a privacy-filtered extract. Verified the stored SHA-256 digest, run attribution, observation links, and report in a disposable local database. The website itself received no request from Bayyinah. The normal developer workspace still has live collection disabled by default.

The operator's own run showed two observations but the readable report omitted their nameserver values. Updated the report to render the linked values and state the exact NS collection coverage. Verified the existing saved report in Chrome without starting another lookup. The production build and 190-test backend suite passed.

## Milestone 2.0 ? Investigation Retention and Deletion

Added archive-first permanent deletion. The operator must type the exact domain. The server requires archived status, blocks active domain and advisory runs, and removes the case and its evidence chain atomically. Shared sources and unrelated records are preserved. Revision `a2b002000020` adds run ownership for advisories and retires deleted investigation IDs so old links cannot be reassigned.

The production build passed. All 194 backend tests passed with two existing deprecation warnings. Tests covered archive and domain checks, cross-origin rejection, active-run protection, evidence and run cleanup, retention of unrelated records, and ID retirement. Chrome at 320 pixels verified Archive, Restore visibility, cancellation, exact-domain confirmation, and report removal using synthetic data.

Backed up and upgraded the local database, confirmed previous rows were unchanged, and checked its integrity, foreign keys, and live investigation list. No real investigations were deleted. The owner approved the local milestone commit. The active investigation list explains that scope-confirmed cases must be archived first. The production build passed with the guidance in place.

### Milestone 2.0 follow-up ? Public Domain Registration Evidence

Added opt-in Verisign RDAP lookup for the exact confirmed `.com` or `.net` registered domain. Preserves typed registration observations and a privacy-filtered extract through the existing run and evidence pipeline. DNS remains available separately. Workspace and reports retain separate expiry fields and evidence links.

The production build passed. All 199 backend tests passed with two existing warnings. Chrome at 320 pixels verified source selection, provider disclosure, collection, filtered evidence, and distinct expiry fields on a disposable database. The local database was backed up, upgraded to `c2a020000021`, and verified unchanged for prior records. RDAP is disabled by default. One authorized live Verisign RDAP lookup passed in a disposable database. It returned seven typed observations across status, registration time, last change, and registry expiry. The response supplied no retained registrar ID or registrar expiry. Verified the extract allowlist, source and run attribution, evidence digest, and report links. The lookup sent no requests directly to the website.

### Nameserver history

Added a read-only comparison of the latest two saved nameserver answers from the same source. The workspace and report show additions, names absent from the newer answer, and links to both evidence records. Empty responses are skipped. The production build and 200 backend tests passed with two existing deprecation warnings. No migration or live lookup was required.

### Evidence Intake from the Workspace

Added a local browser JSON upload with a summary, digest, and evidence link. Kept existing schema and scope validation, added normalized product and version values, skipped duplicate entries within a file, and made byte-identical uploads reuse evidence. Revision `e21000100022` records request-key bindings so conflicting replays are rejected. Rollback removes partial imports.

All 203 backend tests passed with two existing Starlette deprecation warnings. The frontend production build passed. Chrome with a disposable database verified malformed input, valid upload, duplicate reuse, evidence preview, and the 320-pixel layout. The local database was backed up and upgraded, and prior rows, integrity, and foreign keys were verified.

Added creation-order display numbers to the workspace and readable report. Stable investigation IDs still identify saved links and API records. Evidence Intake was committed as `dff9ffe` after 204 backend tests and the production build passed.

### NVD advisory synchronization

Added the workspace Advisories page, one-page NVD synchronization, resumable checkpoints, provider cooldown, immutable revisions, and verified original response downloads. Reused the existing connector, local access checks, source records, and collection runs. Added Alembic revision `e22000100023`. The prior revision upgraded successfully on a disposable SQLite database.

The production build passed. Chrome exercised the sync action at 320 pixels against the production frontend and local FastAPI with a synthetic NVD response. The stored revision rendered, the original download returned the expected data, and there was no horizontal overflow. All 208 backend tests passed with two existing Starlette warnings. Tests used synthetic responses, including malformed pages, rate limiting, changed totals, retries, deduplication, cross-origin rejection, and digest verification.

Sync is operator-triggered, with a recent initial window and no historical backfill. NVD pagination may shift as records change. Inventory applicability and unattended scheduling are later work.

The local workspace initially reported unavailable storage because the database was still on `e21000100022`. Backed up the SQLite database, upgraded to `e22000100023`, and verified integrity, foreign keys, both existing investigations, and the running status endpoint. Enabled NVD locally through the ignored environment file.

Verified the operator's live NVD download against the database payload and the running download endpoint byte for byte. Page 1 contained 284,318 bytes and 50 records at offset 0, with 1,118 total results reported by NVD. The calculated and stored page SHA-256 both matched `da949d66e2bf39cbf06588642d4b4113fd68cbc38b02d564992cf34396e86210`. All 50 revisions pointed to the correct CVE object in the preserved page, with matching source and canonical revision SHA-256. Final verification passed with 208 backend tests, two existing Starlette warnings, and a successful production build.

### Software Applicability Assessment

Added an on-demand exact-version assessment in Software inventory using one imported entry, one saved NVD revision, and an operator-confirmed CPE identity. The result shows the rule version, explanation, and evidence pointers. The server checks scope, evidence digests, and both record locators before evaluating. Unsupported or ambiguous conditions produce Insufficient evidence. Confidence remains Not assessed.

All 228 backend tests passed with two existing Starlette warnings. The production frontend build passed. Headless Chrome verified the assessment, inventory evidence preview, and original advisory download through the production workspace at 320 pixels on a disposable SQLite database with synthetic evidence. The milestone requires no migration and performs no external provider requests. Version ranges, complex applicability conditions, automated correlation, and persisted assessments remain later work.

### Saved Assessments and Reporting

Committed the exact-version assessment milestone as `cd8dbda`. The next milestone adds saving, deduplication, evidence links, and saved assessment history in the investigation workspace and reports. Saving verifies both original records again. Archive-first deletion removes the saved assessment and leaves the shared advisory evidence intact.

All 228 backend tests passed with two existing Starlette warnings. The production build passed. Chrome rendered a synthetic saved assessment and both evidence links in the readable report. The local SQLite database was backed up and upgraded to `e23000100024`. Existing investigation, evidence, inventory, and advisory records matched the backup, SQLite integrity and foreign-key checks passed, and both existing reports loaded. Version ranges and automated reassessment remain future work.

The offline workspace on port 8001 was still running the earlier backend against revision `e22000100023` while serving newly built frontend assets. Chrome recorded a 404 for the correct assessment-save POST, which was absent from that process's OpenAPI schema. The demo database was copied before restarting, then migrated to `e23000100024` and reopened with its investigation and inventory intact. Chrome verified the first save returned 201, a duplicate returned 200 with one saved record, and that record survived a refresh and appeared in both reports with working evidence links. The operator independently confirmed all of these checks in the offline workspace.

### Domain Registration History

Added deterministic field comparisons of the latest two usable saved Verisign RDAP extracts for the same domain and source. The workspace and reports share the comparison result and reference both retained extracts with retrieval times. Field-level outcomes preserve unknowns and avoid treating omitted fields as confirmed removals. No migration or live collection was required.

All 237 backend tests passed with two existing Starlette warnings. Tests cover normalized dates and statuses, missing values, registrar identifiers, insufficient history, domain and source isolation, failed and empty lookups, deterministic ordering, and evidence links. Chrome rendered the synthetic comparison in the workspace at 320 pixels. On the main local server, all four fictional outcomes matched their JSON exports. A follow-up Chrome check verified the Changed case's readable report and both original evidence previews. The fixture setup preserved all existing database rows and made no provider requests.

The workspace breadcrumb and readable report show a three-digit display number. Active and archived records are numbered separately in creation order. Stable internal IDs and report URLs continue to identify records. Verified numbering after archive and deletion with the 204-test backend suite.

### Registration Intelligence v1.0

Added exact-domain structured WHOIS intake across TLDs, byte-identical deduplication, and an evidence-backed summary shared by the workspace and reports. Added registered nameserver and DNSSEC delegation extraction to Verisign RDAP while preserving the existing privacy allowlist and history. Registrar name is available from supplied records. The summary distinguishes missing values, same-time disagreements, and earlier observations. Derived age and expiry intervals are labelled and use the report time.

All 240 backend tests passed with two existing Starlette warnings. The production frontend build passed. Headless Chrome verified fictional file uploads, deduplication, the 320-pixel layout, evidence preview, and the desktop readable report on a disposable SQLite database. The JSON report was checked through the running API. No live provider calls, migrations, or dependency changes were needed. Broader live RDAP routing remains a separate approval decision.

### DNS Intelligence v1.0

Registration Intelligence v1.0 closed in local commit `59e5604`. DNS Intelligence adds A, AAAA, MX, and CNAME to the existing exact-domain NS lookup and preserves source attribution, per-answer evidence locators, and the nameserver history. The workspace and reports share the latest saved result per type. The collection panel shows failures separately. No provider, dependency, or migration was added.

All 249 backend tests passed with two existing Starlette warnings, and the production build passed. Chrome verified an IPv6 answer, an empty alias response, an evidence preview at 320 pixels, and the desktop readable report on a disposable offline database. The JSON report matched the workspace outcomes. See the [offline demo instructions](DNS_TESTING.md). The expanded live record types were verified through fixtures.

Manual testing found that the original offline resolver returned fixture HTTP 404 for domains other than `dns-demo.test`. The demo now creates four labelled and scope-confirmed fictional cases, with a separate successful alias case, an empty answer, and a simulated HTTP 502 failure. Chrome exercised all five supported record types and both negative scenarios. Verified successful responses against saved digests, typed observations, and both report formats. DNS values are also shown directly in the workspace Observations list. All 249 tests and the final production build passed.

The operator verified DNS Intelligence in the main workspace. Final regression verification isolated the disabled-source test from the developer's local DNS opt-in setting.

### SSL/TLS Certificate Intelligence v1.0

DNS Intelligence closed in local commit `a80c8d4`. Added scoped public PEM intake, original evidence preservation, byte and certificate digests, issuer and validity summaries, and matching workspace and report views. No migration, dependency, or provider was added. The workflow does not contact the domain.

All 250 backend tests passed with two existing Starlette warnings, and the production build passed. Chrome verified synthetic upload, the 320-pixel layout, evidence preview, and the readable desktop report against a disposable database. The JSON report was verified through the running API. See [browser verification](TLS_TESTING.md).

Added the approved Cert Spotter exact-name lookup as the primary collection action. It retains a bounded, filtered issuance extract with evidence attribution and leaves PEM upload available. All 256 backend tests and the production build passed. Chrome verified the file-free lookup, evidence preview at 320 pixels, readable report, and JSON export against the offline demo. Backend fixtures cover empty responses, provider failure, throttling, and exclusion of unrelated names. Live provider operation was not exercised.

### Subdomain Intelligence v1.0

Certificate Intelligence closed in local commit `881eb34`. Added a separate passive Cert Spotter action that requires explicit subdomain scope and shares the provider opt-in and cooldown. The workspace and both reports show deduplicated names from one page of public certificate issuances, with the source, retrieval time, and supporting extract. Wildcards, the root domain, and unrelated names are excluded. No migration, new provider, or dependency was needed.

All 257 backend tests and the production build passed. Offline browser verification checked the workspace and readable report after an API-triggered lookup. The JSON report and evidence endpoint matched. No live provider requests were made.
### HTTP Security Headers v1.0

Subdomain Intelligence was committed locally as `4f1d5f4`. HTTP Security Headers adds in-scope supplied response intake, evidence deduplication, and matching workspace and report views. Tests cover unavailable and absent headers, scope, unsupported fields, redirect metadata, and evidence integrity. All 258 tests passed with two existing warnings. The production build passed. Chrome rendered the workspace, evidence preview, and readable report after an API import on a disposable database. The JSON report matched. See [the fictional fixture and browser guide](HTTP_HEADERS_TESTING.md).
### Automation-first workspace corrections

Removed file uploads from the normal workspace and retained scoped backend intake. The HTTP section collects a single response from the configured loopback fixture, redacts complex values before evidence storage, and reports header coverage with recommendations and limitations. A real controlled HTTP response passed automated collection and was verified in Chrome and the JSON report. The full backend suite passed with 259 tests and two existing warnings. Focused checks passed after adding the subdomain cooldown assertion.

The main investigation returned available for Cert Spotter with no saved subdomain run at inspection time. The original generic message could not identify the rejected request. A controlled case reproduced scope and cooldown rejections and verified the messages. The UI now surfaces the server's reason directly.
### HTTP header result review

Verified the live HTTPS response extract and SHA-256 against investigation evidence 22. The response returned 200 with two of six headers present, which maps to E on Bayyinah's equal-weight presence scale. The workspace and readable report lead with coverage counts and the latest assessment. Earlier assessments and the grade methodology are expandable. JSON retains the ordered assessment records and evidence links. The redesign backlog records the requested HTTP presentation improvements. The public-release deadline remains December 17.
### Network and Port Assessment Evidence

Committed HTTP Security Headers locally as `6fdad27`. The network section now processes the administrator-configured authorized record without file uploads or network probes. It preserves separately dated reports and displays source, reported state, time, and evidence in the workspace and both reports. All 260 backend tests and the production build passed. Chrome verified the workspace and readable report after processing the synthetic file through the API. The JSON report matched. The previous live subdomain incident remains an outstanding verification blocker.
### Nmap evidence and subdomain verification

Added bounded Nmap XML processing to the configured network assessment source. A fictional lab report verified reported ports, protocols, states, products and versions across the workspace and JSON export. Chrome rendered the same results in the printable report and generated a PDF. Original XML bytes and digest were verified. Existing JSON evidence remains readable.

Fixed the subdomain availability check to use the requested provider rather than the database source row. The main investigation excludes subdomains. Its status now explains the restriction and its collection endpoint returns 409 before contacting Cert Spotter. Controlled regression tests cover both scope rejection and successful in-scope collection. December 17 remains the release deadline.
### One-click network assessment lab

The development workspace can replay the bundled fictional Nmap record in a confirmed investigation for `network-demo.test` without source configuration or an upload. The lab action reuses the scoped parser, digest, and report pipeline. The evidence source identifies the replay and the workspace shows processing, completed, unavailable, and failed states. Live Nmap execution is deferred. The December 17 deadline stands.
### Passive Network Intelligence scope revision

Removed the Nmap replay and manual assessment controls from the normal workspace. The scoped backend processor and stored evidence remain available. Shodan is the candidate passive source. Live access is blocked pending eligible host API access and confirmation of rate and data-handling terms. InternetDB lacks per-service observation timestamps. The December 17 release deadline remains in effect.
### Release-focused investigation review

Deferred live Shodan integration beyond v1.0 and consolidated release work in NEXT_STEPS.md. Added a shared coverage table to the investigation overview and readable report, distinguishing saved responses, empty coverage, and excluded scope. The report now includes Bayyinah branding, an executive summary and methodology, and an A4 print layout. Software entries show vendor, version, asset and supporting evidence, with the locator under record details. All 262 backend tests and the production build passed.
### Release research briefs and print layout

Committed the approved investigation coverage and network evidence changes as `c9a77ef`. Added tab-local Person and Organization briefs for analyst-supplied public source references, with source categories and JSON and PDF export. Domain print styling now uses A4 page margins, Bayyinah page furniture, a cover summary, and an evidence appendix. Chrome verified source entry for both brief types and generated all three PDFs. The 262-test backend suite and production build passed.

## UI refinement | Pending review

Updated dashboard states, folder parallax, radar sweep, canvas illumination, dialog focus and domain navigation and styling. Added guarded permanent deletion for archived Desk cases. Matched test database foreign-key enforcement to the launcher. Verified 277 tests, production build and Chrome review at desktop, tablet and phone widths. Checked resume, hover, reduced motion, cancel, restore and permanent deletion with fictional cases. No publication.

Dashboard motion review. Replaced the radar with a masked golden highlight, added dashboard-wide cursor response and independent folder layers, and tinted the Domain Research pattern. The production build passed. Chrome checks covered 1400, 840 and 390 px widths, stationary controls, reduced motion and reopening the last case.

## Final local verification | Awaiting approval

Removed cursor-following lights and changed the geometric illumination cycle from 14 to 12.17 seconds while preserving folder tilt and parallax. Restricted Tailwind source discovery after identifying differences between clean and incremental builds. Verified identical packaged assets, refreshed the fictional screenshots and isolated obsolete generated files outside the release tree. See [release checks](RELEASE_CHECKS.md).

## 2026-12-31 | Branded local candidate

Replaced the shared emblem with the transparent owner-provided PNG and generated a central-emblem ICO at 16, 32 and 48 pixels. Rebuilt the production bundle and captured fictional Chrome screenshots. The release copy passed 277 tests and pip check. Removed the obsolete HTTP 422 alias and split the canvas chunk. Reviewed distribution notices, installation commands and staged versus working-tree privacy. An earlier handoff path remains in the old index and Git history. No repository history was changed.

## 2026-12-31 | Public snapshot preparation

Restored the complete arch and calligraphy to the favicon. Accelerated the travelling highlight to 8.69 seconds with a negative delay. Recorded owner authorization for MIT artwork redistribution and configured Windows and Ubuntu checks. The source snapshot excludes private version history.

## Investigation usability and reporting / 2027-01-01

Verified the production workspace with 100 fictional records, 90 connections, category filtering, timeline filtering, inspector expansion and saved report edits. Chrome produced 35 A4 pages including portrait and landscape proofs, a long record and page numbers. Corrected dark print margins during inspection. Production build passed. Backend suite passed 278 tests with one Starlette deprecation warning. No new dependencies or migrations.

## Local v1.0 feature review

Implemented nested desks, event references, separate activity history, domain reference placement, investigator scoring, report fields and an original offline exercise. Fixed a duplicate viewport key on reload. Verified 279 backend tests, production build, score boundaries, nested navigation, filtering, event addition, domain evidence placement, an eight-page Chrome PDF, migration of a 100-card fictional case and restoration to an empty directory. The existing Starlette TestClient deprecation warning remains.

## Sakura Room and motion verification

The current training route loads an attributed task walkthrough under a new case ID. Earlier exercise edits are preserved. The source files are linked only. Local plates are original, explicitly labeled teaching diagrams. The date in the timeline is a prompt checkpoint. The format answer is checked locally.

The production build and 280 backend tests passed. One existing Starlette warning remains. Chrome verification covered single-click center alignment after inspector resize, forward and reverse camera transitions with an opaque swap, exact viewport return, six populated submaps, reduced motion, answer validation, and formatted text movement and resizing in both views. Restarting the launcher preserved both annotations without increasing evidence counts. A ten-page A4 training export included the diagrams and excluded decorative text. Migration testing with a copy of the previous fictional database preserved cards, edges, attachments and history.

## Sakura demonstration candidate

The dashboard now offers a single completed Sakura demonstration. Both creation routes resolve to the same case through the normal board transaction. Backup & recovery keeps links to older saved examples. The new case includes six populated submaps, investigator annotations, source and publication dates, 22 connected records, 30 links and three illustrated exhibits. No original challenge images or private identifiers are included. HTML reports embed images with scripts and network requests disabled. Chrome verification covered all six desks, Graph, Timeline, the downloaded HTML and a 13-page PDF. The 280 backend tests and production frontend build passed on Windows.

## v1.0 browser navigation

Submap entry now updates browser history. Each local entry retains its camera and ancestor trail. Breadcrumbs reuse prior entries when available. Unknown card IDs fall back to the main desk. Verified nested Back, Forward, reload, report return and direct links in Chrome. Production build and 280 regression tests passed on Windows. The existing Starlette test client warning remains.
