# Bayyinah visual identity

## Investigation Desk v1.0

Preserve the emblem and wordmark with Evidence. Clarity. Truth. The Desk uses #17191C canvas, #222529 panels, #F2EBDD text and #C9A66B accents. Preserve keyboard actions, reduced motion, distinct card types and inspector resizing. Use the same branding in Domain Research and both printable reports. Backlog includes touch ergonomics, screen reader review and dense graph readability.

<img src="../frontend/src/bayyinah-mark.png" alt="Bayyinah emblem" width="112">

The shared transparent artwork is Antique Gold Arch with Silver Calligraphy. Preserve its aspect ratio and use the full arch and Arabic calligraphy in the favicon. The original PNG includes provenance metadata. Keep the full emblem on dashboard, Desk, domain pages and printed reports.

### Historical domain styling

The following Milestone 1.5 notes describe the earlier domain workspace. The release palette and artwork above take precedence.

- Keep the Arabic Bayyinah logo alongside the English Bayyinah wordmark and the tagline **Evidence. Clarity. Truth.**.
- Use Obsidian (`#0B0F14`) and Midnight Blue (`#0D1B2A`) as the primary surfaces. Keep shared color tokens in the frontend stylesheet and reuse components for consistent statuses, navigation, and evidence presentation.
- Preserve the original interwoven eight-point star pattern. Its line color is `#A8B9D4`, with a CSS maximum opacity of 20%. One continuous decorative layer fades horizontally and vertically across the header and upper canvas. Keep it outside the accessibility tree and pointer interaction.
- Use a Midnight Blue navbar with a softened divider and diffuse shadow. Use a 75% black shadow alpha with a diffuse blur. Paint the continuous weave above the header and canvas surfaces. Paint the downward shadow over the canvas portion of the weave and clip it below the navbar edge so the header ornament stays clear. Keep navigation and controls above both layers. On narrow screens, an inset shadow continues the transition into the wrapping section navigation.
- The full gold and silver emblem supplies 16, 32 and 48 pixel favicon sizes. The browser title is **Bayyinah — Evidence. Clarity. Truth.**.
- Preserve keyboard usability, readable contrast, and responsive behavior as individual workflows evolve.

The identity guides future layouts. Build frontend and backend workflows together where appropriate. Navigation items, controls, and statistics should reflect working features and real data. After the major capabilities are in place, review information architecture, investigation flows, evidence and relationship visualization, typography, spacing, state handling, accessibility, and responsive behavior.

## UI/UX review backlog

- [x] Summarize investigation coverage in the overview and readable report. Use a branded A4 layout with a cover summary and evidence appendix. Browser print settings control default browser headers on engines that lack CSS page margin support.

- [ ] Redesign HTTP header results with coverage summary cards, clear present and missing indicators, structured tables, expandable recommendations, recorded values and supporting evidence, and a separate assessment history.

- [ ] Revisit perceived navbar depth. The owner observed that the seamless pattern still reads slightly flat. Keep the approved appearance until the broader review.
- [ ] Reproduce the owner-reported responsiveness issues across devices and input modes. The original report did not specify affected screens or widths. Fix any issue that blocks access to a workflow as it is found. Defer cosmetic layout adjustments to the broader review.
- [ ] Check keyboard focus, screen-reader announcements, browser zoom, and larger text end to end. Current verification covers basic Chrome interaction and layout at selected widths.
- [ ] Review dashboard and navigation structure, investigation flows, evidence and relationship visualizations, typography, spacing, and state handling once the core workflows are in place.

## Local Desk refinement | Owner review

The dashboard shows the fictional case on a first empty visit, a welcome on later empty visits and the last opened active investigation when available. A recently updated fallback is labelled separately. The existing geometric tile masks a 8.69-second travelling gold highlight with a 3.4-second head start. Domain Research uses that tile with a muted #C9A66B tint. Dashboard mouse movement updates proximity-based folder tilt at most once per animation frame. The canvas and dashboard have no cursor-following background light. The paper layers and photograph ease independently. Text and controls remain stationary. Respect reduced motion and the Desk motion preference. Domain screens use the charcoal, paper and gold palette while retaining print-specific styling. The original emblem is unchanged.

## Investigation usability and reporting / 2027-01-01

Keep manual evidence positions on the Desk. Use compact connected components on Graph with relationship labels on focus or selection. Keep categorical filters in Evidence and Timeline. Use white print margins and the rounded black logo tile. Position numbered image proofs after the record appendix.

## Nested Desk interactions

Single-click inspects and double-click enters. Breadcrumbs restore saved cameras. Motion preferences apply to both directions. Assessment bands use maroon at 90, red at 70, orange at 50 and yellow below 50. Unassessed scores use grey. POC green and Technical blue denote category only. The report preserves labels for readers who cannot distinguish the colors.

## Camera, text and Sakura Room

The camera frames a selected card inside the resized canvas. Desk travel uses a zoom, an opaque midpoint, and an inverse arrival. Camera work stays with React Flow. Browser animations handle the curtain and layered entrances, so Motion for React is unnecessary. System reduced motion and the local motion setting bypass transitions.

Design references include [React Bits Tilted Card](https://reactbits.dev/components/tilted-card) and [Fade Content](https://reactbits.dev/animations/fade-content), and the MotionSites [Vineyard Ops](https://motionsites.ai/design/vineyard-ops) and [Obsidian](https://motionsites.ai/design/obsidian) collections. The implementation is original. No third-party components, prompts or templates are bundled. See the [React Bits terms](https://github.com/DavidHDev/react-bits/blob/main/LICENSE.md) and [MotionSites terms](https://motionsites.ai/terms).

## Sakura demonstration candidate

Display Sakura as the only example. Keep recent investigations in the banner for returning users. Separate file references, source comparisons, illustrative diagrams and investigator judgments in the case and report.
