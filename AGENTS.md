# Bayyinah project instructions

The approved v1.0 priority is the local, single-user Investigation Desk. This supersedes the earlier domain-first release order. Preserve domain compatibility, use fictional test material, keep the packaged frontend current and require explicit owner approval before publication.

## Product vision

Bayyinah is an open-source, evidence-driven attack surface intelligence and investigation platform. One domain. One investigation. Connected evidence. One report.

Automated Investigation Mode is the primary workflow. Confirm authorized scope before using permitted sources. Preserve source material, derive structured observations, resolve entities and relationships, and present evidence-backed findings in an investigation workspace and report. Analyst review can supplement this workflow.

## Engineering and collaboration

- Read the project handoff, PRD, architecture, connector guide, development log, and roadmap before proposing milestone work. Inspect the implementation and tests. Use repository code and verified results as the source of truth for current behavior.
- Build features around the investigation workflow. Reuse working components, preserve backward compatibility where practical, and avoid unnecessary complexity, premature abstraction, and unrelated rewrites.
- Work in small, reviewable milestones. Explain significant technical decisions, alternatives, and trade-offs in understandable language.
- Discuss major architecture, database, and API decisions before implementation. Obtain approval for proposed changes to approved architecture and record the decision.
- Use additive Alembic revisions for schema changes. Preserve applied migrations and existing data.
- Obtain approval before installing dependencies, committing, or pushing. Honor any milestone-specific approval gates.

## Evidence and AI

- Preserve source material, provenance, source attribution, timestamps, verification status, and historical observations. Keep prior evidence available when later observations disagree.
- Distinguish evidence (source material), observations (structured facts), entities (identifiable objects), relationships (supported connections), and findings (interpretations).
- Give every material relationship and finding traceable support. Use explicit, deterministic correlation and confidence rules. Keep AI suggestions as hypotheses until verified against evidence. The core platform must work without an AI provider.

## Security boundaries

- Use permitted public sources and passive collection by default. Keep any separately reviewed active checks within explicitly authorized environments and scope.
- Exclude exploitation, stealth, evasion, credential theft, unauthorized access, private-data collection, and unrestricted scanning.
- Treat third-party data as untrusted. Validate inputs, protect secrets, and respect source terms and rate limits.

## Frontend design

- Follow the approved standards in docs/DESIGN.md. The branding and decorative identity are established, and layouts can evolve with verified workflows.
- Develop frontend and backend workflows together where appropriate. Use reusable UI components and shared tokens. Keep navigation and statistics tied to implemented functionality and real records.

## Testing, verification, and documentation

- Add automated tests for new behavior and relevant regressions. Use synthetic fixtures and offline tests for the initial investigation foundation. Keep external reconnaissance tools and live target collection outside Milestone 1.1.
- Verify the behavior through its normal entry points. Report actual results, blockers, limitations, assumptions, and decisions made without explicit approval. Mark a milestone complete only after verification.
- Update docs/DEVELOPMENT_LOG.md and docs/NEXT_STEPS.md after verified milestones. Keep docs/ARCHITECTURE.md and docs/CONNECTORS.md aligned with implementation and update the PRD when approved product requirements change.
