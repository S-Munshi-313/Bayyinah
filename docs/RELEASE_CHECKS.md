# Investigation Desk v1.0

## Browser history regression

Use a disposable Chrome profile and the Sakura demonstration.

1. Fit the main desk. Enter Initial image and zoom in once.
2. Select the file reference, choose Create submap and change the zoom again.
3. Use Back twice and Forward twice. Compare the URL, breadcrumb and camera at each level.
4. Refresh on the deepest desk. Choose Main Desk in the breadcrumb, then Forward through both nested desks.
5. Return from Report. Confirm the current submap is retained. An unknown submap ID must resolve to the main desk.

These checks passed on Windows in Chrome. The nested camera values matched on return, including after reload.

## Sakura demonstration

The current Windows run passed 280 backend tests with one Starlette deprecation warning. The packaged frontend was rebuilt. The demonstration uses the published Sakura exercise and secondary write-up with three Bayyinah illustrations. Verify the six populated submaps and compare the self-contained HTML report with Print / Save PDF. The [release workflow](https://github.com/S-Munshi-313/Bayyinah/actions/runs/53188965831) passed 280 tests and the frontend build on each of Windows and Ubuntu. Ubuntu also checked the documented installation and opened Sakura in headless Chrome.

## Earlier nested Desk checks

The new review supersedes earlier feature counts below. The production build and 279 backend tests passed on Windows. Browser checks used fictional records only. A migration from e24000100025 preserved the prior test cards, links and files. A restored backup matched the live fictional records, including attachments and revision history. Chrome printed eight A4 pages.

## Reproduce the checks

1. Use a fresh checkout without environment files and follow [Installation](INSTALLATION.md) with Python 3.12. Run `python -m pip check` and `python -B -m pytest -q -p no:cacheprovider backend/tests`.
2. Launch with `python bayyinah.py --data-dir review-data` in a disposable checkout. Use fictional data only. Open Sakura and confirm 22 cards, 30 links, two dated entries and three illustrated exhibits. Inspect a source, compare graph and timeline, then check the report, JSON and Markdown.
3. Create a separate case. Add and edit notes, undo and redo, save and reload. Search for note text. Archive, restore and resume the case. Try permanent deletion only on a disposable copy. Confirm that other investigations remain.
4. Stop and restart with the same directory. Restore a trusted backup into an unused directory and compare the saved case. Check that an existing database cannot be overwritten.
5. For frontend development use the locked dependencies and [build instructions](../CONTRIBUTING.md). Check a clean rebuild against the packaged assets. Review the diff for secrets and personal data before publication.

## Earlier Windows test results

Windows, Python 3.12 and Chrome. Installation in a new environment and pip check succeeded. All 277 tests passed, including launcher startup and restart, recovery, scoped evidence, duplicate cases, deletion guards, integrity checks, malformed data and the 100-card, 150-link persistence test. One Starlette TestClient warning remains about the eventual transition from httpx to httpx2. The deprecated HTTP 422 alias was replaced without changing the status code.

The locked offline npm install and production build succeeded. A clean build matched all six packaged files byte for byte after limiting Tailwind discovery to source files. Separating the canvas dependency reduced the main script to 345.64 kB and the canvas chunk to 199.07 kB. The branded build passed without a chunk warning.

Browser checks covered the fictional case, editing, search, undo and redo, reload, archive and restore, domain draft persistence, report views, reduced motion and responsive layouts. The fictional report printed as seven A4 pages. Both structured exports included the sample title, transfer slip and challenge link. During one 120-frame dashboard pointer test, median frame time was 16.7 ms and the 95th percentile was 16.8 ms. This is a local sample, not a hardware guarantee.

## Boundaries

Synthetic data and local services only. No live provider verification, independent penetration test, or complete accessibility audit. Review [security assumptions](../SECURITY.md). The source archive is independent of private development history. The Verify workflow covers Windows and Ubuntu with Python 3.12 and Node 22. It runs on pushes, pull requests or manual dispatch.

## Full-emblem release check

The complete gold arch and Arabic lettering are included at 16, 32 and 48 pixels. Chrome recorded movement of the geometric highlight within the first two seconds of opening the dashboard. Reduced motion disabled it. The release directory contains only the distribution files, with no Git history. Test records and illustrative screenshots are fictional.
