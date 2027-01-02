<img src="frontend/src/bayyinah-mark.png" width="88" alt="Bayyinah gold arch and silver Arabic calligraphy">

# Bayyinah | بيّنة

**Evidence. Clarity. Truth.**

A local investigation desk for organizing source material, following conflicting accounts and explaining how you reached a conclusion. Work on one computer, keep the evidence in SQLite and print a report from your browser.

![Sakura on the Investigation Desk](docs/screenshots/investigation-desk.png)

## Try the fictional case

Bayyinah runs on your computer. Follow the [Windows or Linux installation instructions](docs/INSTALLATION.md) to install and start it with Python 3.12. The frontend is included. If your virtual environment is already active, run these commands from the project root.

```sh
python -m pip install -r requirements.txt
python bayyinah.py
```

1. With Bayyinah installed and running locally, use the browser window the launcher opens. If it does not open, paste the address printed in the terminal (default `http://127.0.0.1:8001/`) into your address bar on the same computer. Choose **Open demonstration**.
2. Follow **Sakura — Demonstration Investigation** from Initial image to Conclusions. Click to focus, double-click to enter a desk and use the breadcrumb or browser Back to return. Forward reopens the submap and refresh keeps your place.
3. Open Graph to follow evidence across desks. Timeline separates a date in the room from a later publication.
4. Choose Report, then Download report for offline HTML with embedded exhibits or Print / Save PDF for a paginated copy.

## Inside the workspace

![Resume a fictional investigation from the dashboard](docs/screenshots/dashboard.png)

The dashboard remembers the last active investigation opened in this browser. Its card and review counts come from the saved case. The demonstration stays separate.

| Review a statement and its source | Read the executive summary |
| --- | --- |
| [![Evidence inspector](docs/screenshots/evidence-inspector.png)](docs/screenshots/evidence-inspector.png) | [![Report preview](docs/screenshots/report.png)](docs/screenshots/report.png) |

[Domain Research](docs/screenshots/domain-research.png) remains available for existing scoped investigations. The Desk and the fictional demonstration run without external providers. Only use authorized material. All screenshots show fictional records.

## Working with a case

The completed example reviews [OSINT Dojo's Sakura Room](https://tryhackme.com/room/sakura) and [Levent Durdalı's published walkthrough](https://medium.com/@leventd/tryhackme-sakura-room-ctf-write-up-47994b800e64). The example contains original visual explanations and attributed file references. Personal identifiers, locations and original screenshots are excluded. See the [user guide](docs/USER_GUIDE.md).

Create, duplicate, archive or restore investigations. Arrange notes, references, documents and hypotheses on a zoomable board. Attach local images and PDFs. Switch to the graph to follow links or the timeline to compare dated events. Search cards and group selections by category.

| Shortcut | Action |
| --- | --- |
| Ctrl+K | Search |
| A / N | Choose a card / add a note |
| F | Fit the board |
| Ctrl+S | Save now |
| Ctrl+Z / Ctrl+Shift+Z | Undo / redo |
| ? | Show shortcuts |

Archive a case to remove it from the active list. From Archive, restore it or choose **Delete permanently** and type `DELETE`. This removes a standalone case, including its files and history. Existing backups and exports remain. Linked domain records use their own safeguards.

## Local storage and recovery

```mermaid
flowchart LR
  Browser[React and React Flow] -->|loopback| API[FastAPI]
  API --> DB[(SQLite cases and evidence)]
  Launcher[Python launcher] -->|Alembic| DB
  DB --> Backup[SQLite backup]
  Browser --> Exports[Print / JSON / Markdown]
```

The default local file is `bayyinah.db` unless configured otherwise. For sensitive work select a private folder outside cloud sync with `--data-dir`. Files and backups are unencrypted. Stop the server before recovery. Use the same data directory when creating a backup.

```sh
python bayyinah.py --backup
python bayyinah.py --restore backups/REPLACE-WITH-BACKUP.db --data-dir recovered
python bayyinah.py --data-dir recovered
```

## Documentation and roadmap

[Installation](docs/INSTALLATION.md) | [User guide](docs/USER_GUIDE.md) | [Architecture](docs/ARCHITECTURE.md) | [Troubleshooting](docs/TROUBLESHOOTING.md) | [Security](SECURITY.md)

Version 1.0.0 passed Windows and Ubuntu CI with Python 3.12. See [verification scope and limitations](docs/RELEASE_CHECKS.md). OCR, extensions, cloud collaboration and AI remain deferred. See [release notes](CHANGELOG.md) and [contributing](CONTRIBUTING.md).

## Artwork and credits

The original gold and silver logo, its favicon and the project screenshots are available under the project MIT license. Third-party materials retain their own licenses.

Built with FastAPI, SQLAlchemy, Alembic, React, React Flow and Lucide. Review [dependency licensing](docs/DEPENDENCIES.md), the [MIT license](LICENSE) and [bundled notices](THIRD_PARTY_NOTICES.txt).
