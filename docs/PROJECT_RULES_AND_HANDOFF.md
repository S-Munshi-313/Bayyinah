# BAYYINAH — PROJECT CONSTITUTION & AI HANDOFF

## Current local feature handoff

Use the nested Investigation Desk and offline training instructions in USER_GUIDE.md. Keep archived and domain-specific safeguards. Saved findings carry optional investigator assessments. Keep working databases and exports outside distribution.

## Current handoff

Start with the Investigation Desk in README.md and docs/USER_GUIDE.md. The historical domain plan below is secondary. Keep the application local pending owner review.

## Current implementation status

Milestone 1.2 adds opt-in, operator-selected NVD advisory evidence with source and run provenance. It was verified offline with 153 passing backend tests. Milestone 1.1 established the investigation foundation. The offline workflow records self-attested scope, preserves bundled evidence and derives a finding with traceable support. Fixture ingestion is disabled by default and the investigation API requires direct local access. See the architecture, development log and roadmap for the current design, verification and next approval gate.

Milestone 1.3 adds offline software inventory import and evidence navigation for each observed product and version. Its verification result is 155 passing backend tests. Milestone 1.4 adds a downloadable JSON investigation report with evidence links and coverage indicators. It was verified offline with 157 passing backend tests. Milestone 1.5 adds the local, read-only Obsidian workspace built around the investigation report and evidence preview. Final verification included 162 backend tests, a production frontend build, dependency audit, Chrome checks at four widths, and a live check of SQLite integrity and synthetic evidence. The owner approved the frontend foundation and its visual identity. See DESIGN.md for the approved design decisions and UI/UX backlog. Resolve issues that block access to functionality during development and defer cosmetic refinement. Review the next workflow after the Milestone 1.5 commit and obtain approval before implementation. Milestone 1.6 adds local draft creation and scope confirmation in the workspace. It was verified with 172 backend tests, a production build, and Chrome at desktop and narrow mobile sizes. The owner approved the 1.6 workflow as implemented. Operator and authorization fields record self-attestation and trigger no collection. Milestone 1.7 adds a human-readable report and browser print-to-PDF. It was verified with 172 backend tests, a production build, and Chrome on a disposable local database. Milestone 1.8 adds deletion for unconfirmed, evidence-free drafts and explains how to record an unavailable authorization reference as `N/A`. The milestone also adds reversible archiving for scope-confirmed investigations. Final verification included 180 backend tests, a production build, Chrome on a disposable database, and the local archive migration. Milestone 1.9 adds opt-in public DNS evidence for the exact confirmed domain. Mocked verification and the local schema upgrade passed. A single live NS lookup on an explicitly authorized test domain returned two nameserver observations. The local run, evidence digest, and report links were verified on a disposable database. Confidence remains Not assessed until the approved methodology can explain source reliability, supporting evidence, corroboration, and limitations. Milestone 2.0 adds archive-first permanent deletion with exact-domain confirmation and ID retirement. Verified with 194 backend tests, production build, Chrome, and a backed-up local migration. The Milestone 2.0 follow-up adds opt-in Verisign RDAP evidence for exact registered .com and .net domains, verified with 199 backend tests, the production build, and a mocked Chrome workflow. The earlier Milestone 1.0 results below describe the vulnerability intelligence baseline.

## 1. PROJECT IDENTITY

**Project:** Bayyinah
**Type:** Open-source Domain Intelligence & OSINT Investigation Platform
**Primary purpose:** Build a practical investigation tool that I can personally use, publish on GitHub, and showcase on my cybersecurity CV.

### Product Vision

Bayyinah allows an investigator to enter a domain and generate a unified, evidence-driven intelligence report.

It consolidates public OSINT, domain and infrastructure intelligence, web security observations, technology fingerprints, and vulnerability intelligence.

The central differentiator is **evidence correlation**: Bayyinah should connect findings from different sources, identify relationships, preserve evidence, and explain why findings are related.

**Product philosophy: One domain. One investigation. Connected evidence. One report.**

## 2. AGREED PRODUCT DIRECTION

- Domain-first investigation.
- Passive OSINT as the default collection approach.
- Limited active web security checks only for explicitly authorised targets.
- Unified investigation workspace.
- Evidence-backed relationships between findings.
- Historical investigation data and change tracking.
- Confidence and source reliability indicators.
- Exportable professional investigation reports.
- Modular, extensible architecture.

### Planned Intelligence Modules

1. Domain and Infrastructure Intelligence
   - DNS, RDAP/WHOIS, IP and ASN information.
   - Certificate Transparency.
   - Infrastructure relationships.

2. Subdomain and Asset Intelligence
   - Passive subdomain discovery.
   - Asset inventory and deduplication.
   - DNS resolution and historical observations.

3. Web Security Posture
   - HTTP security headers.
   - TLS certificate observations.
   - Cookie security attributes.
   - HTTPS and redirect behaviour.
   - CORS observations.
   - Public robots.txt and sitemap.xml.

4. Technology Intelligence
   - Web server and framework identification.
   - CMS and JavaScript library observations.
   - Publicly exposed version information.
   - Confidence indicators.

5. Vulnerability Intelligence
   - CVE intelligence.
   - CISA KEV.
   - EPSS.
   - OSV.
   - GitHub Security Advisories.
   - Evidence-backed technology-to-vulnerability associations.

6. Organisation OSINT
   - Public organisational information.
   - Official websites and public profiles.
   - Public GitHub organisations and repositories.
   - Publicly documented technology and services.

7. Intelligence Correlation
   - Entity resolution.
   - Relationship mapping.
   - Evidence provenance.
   - Confidence scoring.
   - Historical changes.
   - Investigation graph.

8. Reporting
   - Executive summary.
   - Technical findings.
   - Asset inventory.
   - Evidence and source references.
   - Risk prioritisation.
   - Remediation references.
   - Exportable reports.

These are planned capabilities, not claims that they have already been implemented.

## 3. NON-NEGOTIABLE SECURITY RULES

- Only collect publicly accessible information through permitted sources.
- Active checks must only target domains and assets I own or have explicit permission to assess.
- Respect source terms, rate limits, robots policies where applicable, and applicable laws.
- Do not implement stealth, evasion, exploitation, credential theft, unauthorised access, or intrusion.
- Do not access private accounts, groups, or restricted systems.
- Do not build personal dossiers or collect sensitive private information.
- Never expose secrets, API keys, or credentials in source code or logs.
- Include scope controls, safe request limits, and auditability.
- Treat third-party data as untrusted input.

## 4. ENGINEERING PRINCIPLES

- Use modular, maintainable, production-minded code.
- Prefer reusable connectors over hardcoded integrations.
- Keep collection, normalization, storage, correlation, and reporting separate.
- Preserve source attribution and collection timestamps.
- Avoid duplicate entities and duplicate intelligence records.
- Do not present assumptions as confirmed findings.
- Every important relationship must have supporting evidence.
- Distinguish observed, associated, unverified, and confirmed findings.
- Make confidence scores explainable.
- Keep core functionality independent of AI providers.
- Do not introduce unnecessary dependencies or complexity.
- Do not rewrite working components without a technical reason.
- Use database migrations for schema changes; do not modify an already-applied initial migration.

## 5. DEVELOPMENT WORKFLOW RULES

The AI assistant must follow these rules:

1. Act as my technical mentor and development partner.
2. Read this document and the latest project documentation before proposing work.
3. Inspect existing code before modifying it.
4. Never assume a file's contents or invent existing functions, classes, or endpoints.
5. Give me exact file paths and complete code where appropriate.
6. Work in small, sequential steps.
7. Explain what each step accomplishes without unnecessary theory.
8. Do not give me ten unrelated tasks at once.
9. Do not ask questions that have already been answered in project documentation or conversation context.
10. Ask only when an essential decision or missing technical detail prevents progress.
11. Preserve existing working functionality.
12. Add automated tests for new functionality.
13. Do not claim something works until it has been tested.
14. Let me run commands and report the actual output before proceeding when local verification is required.
15. Troubleshoot errors using the actual traceback and code, not guesses.
16. Do not mark a milestone complete until its implementation and verification are finished.

### Standard milestone completion procedure

After each completed milestone:

- Update docs/DEVELOPMENT_LOG.md.
- Update docs/NEXT_STEPS.md.
- Update docs/ARCHITECTURE.md or docs/CONNECTORS.md if affected.
- Provide complete, ready-to-copy documentation updates.
- Provide Git commit commands.
- Wait for my confirmation before treating the commit as completed or moving on.

## 6. CURRENT TECHNICAL BASELINE

### Development environment

- Operating system: Windows.
- Editor: VS Code.
- Terminal: PowerShell.
- Python: 3.12.5.
- Virtual environment: .venv.
- Backend: FastAPI.
- ORM: SQLAlchemy.
- Database: SQLite.
- Migrations: Alembic.
- HTTP client: HTTPX.
- Testing: pytest.
- Planned frontend: React, TypeScript, Vite and Tailwind CSS.

### Project location

<local checkout>/Bayyinah

### Backend startup command

From the project root:

python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --no-proxy-headers

Swagger:

http://127.0.0.1:8000/docs

Run tests from the project root:

pytest -v

### Existing backend capabilities

- FastAPI application foundation.
- Database and migration foundation.
- Connector and Source management.
- Reusable connector framework.
- IntelligenceRecord normalization.
- Connector registry.
- Collection execution API.
- Collection persistence and history.
- Duplicate intelligence record prevention.
- Intelligence retrieval, filtering, pagination and keyword search.
- NVD connector.
- CISA KEV connector.
- EPSS connector.
- OSV connector.
- GitHub Public Security Advisories connector.

### Existing database models

- Connector
- Source
- CollectionRun
- IntelligenceItem

Do not assume additional models exist. Inspect the repository first.

### Last recorded testing status

**141 tests passed** at completion of Milestone 1.0.

GitHub advisory collection, persistence, retrieval and collection history were manually verified.

This is the last documented status, not a guarantee that the current working tree has no subsequent changes.

## 7. PROJECT DOCUMENTATION

Always consult these files:

- docs/PRD.md — Product requirements.
- docs/ARCHITECTURE.md — Technical architecture.
- docs/CONNECTORS.md — Connector architecture and integrations.
- docs/DEVELOPMENT_LOG.md — Completed development history.
- docs/NEXT_STEPS.md — Current progress and roadmap.
- docs/PROJECT_RULES_AND_HANDOFF.md — This constitution and handoff.

The actual repository is the source of truth for current implementation.

## 8. UPDATED ROADMAP DIRECTION

The previous roadmap proposed vulnerability correlation as the next milestone. Do not blindly continue that roadmap.

The product direction has changed to domain-first OSINT investigation.

The revised roadmap was defined as follows. Steps 1?5 culminated in the verified offline foundation. Review the current NEXT_STEPS.md before starting another milestone.

1. Review the existing repository and documentation.
2. Finalise the revised product requirements.
3. Update the architecture and roadmap.
4. Design the investigation, asset, evidence, and relationship data models.
5. Implement domain investigation foundations.
6. Add passive intelligence connectors.
7. Add authorised web security posture checks.
8. Implement entity resolution and evidence correlation.
9. Add investigation history and reporting.
10. Build the frontend investigator workspace.

The exact milestone boundaries must be decided after reviewing the current codebase.

## 9. IMPORTANT COLLABORATION EXPECTATIONS

I want to build and understand this project, not blindly copy code.

- Treat me as a serious OSINT and cybersecurity project builder.
- Give technically sound explanations.
- Focus on practical investigator workflows.
- Challenge weak architectural decisions.
- Recommend genuinely useful capabilities rather than features added just to increase the feature count.
- Do not turn Bayyinah into merely a vulnerability scanner.
- Do not turn it into a collection of unrelated API wrappers.
- Prioritise evidence correlation, investigation usability, reliability, and maintainability.
- Keep the project suitable for public open-source release and professional CV presentation.

## 10. INSTRUCTIONS FOR A NEW CHATGPT CONVERSATION

When I provide this document:

1. Read and understand the entire handoff.
2. Do not ask me to explain the project again.
3. Use the latest repository files and development documentation available.
4. Establish what has actually been completed and what remains.
5. Identify the next logical task.
6. Briefly tell me where we left off.
7. Continue from the next task using the established development workflow.
8. Ask only one essential question if something genuinely blocks progress.

**First response expected:** Acknowledge the project context, summarise the verified current state, and tell me the exact next development step. Do not restart planning from zero.
## December 2026 release scope

Normal investigations use authorized automatic collection and process available evidence without file upload forms. When a source is unavailable, explain why in the workspace. Preserve backend intake and provenance for controlled evidence workflows.

The v1.0 scope is frozen around Domain Investigation, basic privacy-aware Person and Organization investigation, essential dashboard and workflow design, shared professional A4 PDF reports, and release verification. The target is December 14 and the final deadline is December 17. The [release schedule](NEXT_STEPS.md#december-v10-release-schedule) records dependencies and contingency. Person evidence is limited to public professional information, publications, and affiliations. Organization evidence prioritizes official records and publications. Public publication requires owner approval.
