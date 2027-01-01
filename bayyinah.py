"""Local-only launcher, upgrade and offline recovery for Bayyinah."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import os
from pathlib import Path
import socket
import sqlite3
import sys
import threading
import time
import webbrowser

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))


def copy_database(source: Path, destination: Path):
    """Snapshot a consistent DB, including committed WAL data. Never replace a file."""
    if not source.is_file():
        raise ValueError("Database not found. Check the path.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb"):
        pass
    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as old, \
                closing(sqlite3.connect(destination)) as new:
            old.backup(new)
            if new.execute("PRAGMA integrity_check").fetchone() != ("ok",):
                raise ValueError("Backup failed the SQLite integrity check.")
            if not new.execute("SELECT version_num FROM alembic_version").fetchone():
                raise ValueError("No Bayyinah schema revision in this file.")
    except Exception:
        destination.unlink(missing_ok=True)
        raise


def backup(path):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    destination = path.parent / "backups" / f"{path.stem}-{stamp}.db"
    copy_database(path, destination)
    print(f"Verified backup saved to {destination}")


def initialize(path):
    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from sqlalchemy import URL

    os.environ["DATABASE_URL"] = URL.create("sqlite", database=path.as_posix()).render_as_string(hide_password=False)
    cfg = Config(str(ROOT / "alembic.ini"))
    head = ScriptDirectory.from_config(cfg).get_current_head()
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.stat().st_size:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            row = db.execute("SELECT version_num FROM alembic_version").fetchone()
            if row and row[0] == head:
                return
        backup(path)
    command.upgrade(cfg, "head")
    with closing(sqlite3.connect(path)) as db:
        if db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Migration integrity check failed. Keep your backup and contact support.")


def serve(args, path):
    import uvicorn

    if not (ROOT / "frontend/bundle/index.html").is_file():
        raise ValueError("Frontend missing. Use a complete release or build the frontend first.")
    host = "127.0.0.1"
    with socket.socket() as listener:
        try:
            if os.name == "posix":
                # Allow immediate restart while old connections are in TIME_WAIT.
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((host, args.port))
            listener.listen()
        except OSError as exc:
            raise ValueError(f"Port {args.port} is unavailable. Close the other instance or use --port 8002.") from exc
        initialize(path)
        from app.main import app

        url = f"http://{host}:{args.port}"
        print(f"Bayyinah   {url}   |   {path}\nPress Ctrl+C to stop.", flush=True)
        server = uvicorn.Server(uvicorn.Config(app, host=host, port=args.port, proxy_headers=False,
                                               access_log=False, log_level="warning"))

        def open_when_ready():
            for _ in range(120):
                if server.started:
                    webbrowser.open(url)
                    return
                time.sleep(0.1)

        if not args.no_browser:
            threading.Thread(target=open_when_ready, daemon=True).start()
        server.run(sockets=[listener])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--data-dir", type=Path, help="Explicit directory containing bayyinah.db")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--backup", action="store_true", help="Save a complete snapshot and exit")
    mode.add_argument("--restore", type=Path, help="Copy a trusted backup into a new data directory")
    args = parser.parse_args()
    os.chdir(ROOT)
    os.environ["ENVIRONMENT"] = "local"
    if os.name == "posix":
        os.umask(0o077)
    if not 1024 <= args.port <= 65535:
        parser.error("Choose a port from 1024 through 65535.")
    if args.data_dir:
        path = args.data_dir.resolve() / "bayyinah.db"
    else:
        from app.core.config import settings
        from sqlalchemy.engine import make_url
        url = make_url(settings.database_url)
        if url.drivername != "sqlite" or not url.database or url.database == ":memory:" or url.query:
            parser.error("Use a local SQLite file or specify --data-dir.")
        path = Path(url.database).resolve()
    if args.restore:
        if not args.data_dir or path.exists():
            parser.error("For safe recovery specify --data-dir with a new location.")
        copy_database(args.restore.resolve(), path)
        print(f"Restored to {path}. Run again with the same --data-dir and without --restore.")
    elif args.backup:
        backup(path)
    else:
        serve(args, path)


if __name__ == "__main__":
    try:
        main()
    except ImportError as error:
        sys.exit(f"Missing dependency ({error}). Run python -m pip install -r requirements.txt")
    except (ValueError, OSError, sqlite3.Error, RuntimeError) as error:
        sys.exit(f"Bayyinah could not start: {error}\nCheck the data directory and docs/TROUBLESHOOTING.md.")
