# Bayyinah product requirements

## Current release scope

The local Investigation Desk takes priority over earlier collection plans. A single operator can arrange attributed records, compare conflicting accounts and export a reasoned report without network providers. Preserve existing domain records. Defer AI, OCR, extensions and multi-user services.

Bayyinah helps security analysts, students, and researchers investigate an authorized domain and trace each significant finding to source evidence. The primary workflow is Automated Investigation Mode. An analyst review workspace can supplement it.

## Product workflow

1. Enter a domain and confirm its authorized scope.
2. Use permitted public intelligence sources within that scope.
3. Preserve source evidence, derive typed observations, and connect relevant entities.
4. Show findings with supporting evidence, timestamps, verification status, and the reasoning used.
5. Present the investigation in a workspace and export a report.

Use passive collection by default. Any active checks require separate review and explicit authorization. Keep deterministic rules and evidence independent of AI. Optional AI may suggest hypotheses for later validation.

## Current backend

Milestone 1.0 supplies vulnerability intelligence and search. Milestone 1.1 supplies the offline investigation foundation with bundled DNS snapshots, preserved evidence, historical observations, and an address difference finding. Scope confirmation records operator self-attestation. The local development API requires direct loopback access. Milestone 1.2 adds opt-in NVD advisory evidence by operator-supplied CVE ID. Advisory observations record what NVD published. A separate asset finding requires supporting asset evidence. Milestone 1.3 imports operator-supplied software inventories and links each asset, product, and version observation to the original file. Milestone 1.4 assembles a read-only JSON report from stored investigation records, with coverage indicators and evidence links.

## Next product slices

Milestone 1.5 provides the local read-only workspace for browsing reports and tracing findings to original evidence. Milestone 1.6 adds draft creation and scope self-attestation to the same local workspace. Milestone 1.7 adds a readable, printable report with evidence references and coverage notices. Review the scope of the next workflow before implementation. Review UX direction before frontend implementation. Milestone 1.9 adds opt-in exact-domain public DNS collection for confirmed investigations. Evidence confidence remains Not assessed until an approved, tested methodology accounts for source reliability, supporting evidence, corroboration, and documented limitations.

## Boundaries

Exclude unrestricted scanning, exploitation, evasion, unauthorized access, credential collection, and private-data collection. Preserve source attribution, historical evidence, and practical compatibility with the existing API.
## Automated evidence in the normal workflow

An investigation uses permitted automatic collection and processes available authorized evidence. Show the reason when evidence is unavailable. File uploads belong outside the normal investigation interface. Scoped backend intake remains available for controlled evidence workflows and existing records retain their provenance. This applies to Domain Investigation and the remaining release sections.
