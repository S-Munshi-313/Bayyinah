"""End-to-end smoke test with an isolated data directory and the shipped assets."""
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
import time
from urllib.request import urlopen, Request

import pytest
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[2]


def launcher(*args):
    return [sys.executable, "-B", str(ROOT / "bayyinah.py"), *map(str, args)]


def read(base, path, body=None):
    url = base + path
    headers = {"Origin": base, "Sec-Fetch-Site":"same-origin", "Content-Type":"application/json"}
    if body is None:
        headers.pop("Origin")
    request = Request(url, data=json.dumps(body).encode() if body is not None else None, headers=headers)
    with urlopen(request, timeout=6) as r:
        return json.load(r)


def test_clean_launch_reopen_and_recover(tmp_path):
    if not (ROOT / "frontend/bundle/index.html").is_file():
        pytest.skip("Run with the packaged bundle for the release check")
    store = tmp_path / "test data"
    live = store / "bayyinah.db"
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    env = {**os.environ, "PYTHONUTF8":"1", "DATABASE_URL":"sqlite:///./unused.db"}
    root = "/api/v1/cases"
    restore = tmp_path / "restored"
    demo_key = None
    for folder in (store, store, restore):
        log = tmp_path / "server.log"
        with log.open("w") as target:
            proc = subprocess.Popen(launcher("--data-dir", folder, "--port", port, "--no-browser"),
                                    stdout=target, stderr=target, env=env, cwd=tmp_path)
            try:
                for _ in range(160):
                    if proc.poll() is not None:
                        pytest.fail(log.read_text(errors="replace")[-900:])
                    try:
                        with urlopen(base,timeout=3) as res:
                            assert res.url == base + "/workspace/"
                            assert b"/workspace/assets/" in res.read()
                        break
                    except HTTPError:
                        raise
                    except OSError:
                        time.sleep(.12)
                else:
                    pytest.fail("No response from the local launcher")
                with pytest.raises(HTTPError) as denied:
                    urlopen(Request(base + root,headers={"Origin":"https://foreign.example"}),timeout=3)
                assert denied.value.code == 403
                if not demo_key:
                    assert read(base,root) == []
                    demo_key = read(base,root+"/demo",{})["id"]
                desk = read(base,root+"/"+demo_key)
                assert len(desk["cards"]) == 22 and len(desk["links"]) == 30
                assert desk["demo"] and desk["revision"] == 1
            finally:
                proc.terminate()
                proc.wait(timeout=8)
        if not restore.exists():
            subprocess.run(launcher("--data-dir",store,"--backup"),env=env,check=True,capture_output=True)
            file = next((store/"backups").glob("*.db"))
            subprocess.run(launcher("--restore",file,"--data-dir",restore),check=True,capture_output=True)
            assert subprocess.run(launcher("--restore",file,"--data-dir",store),capture_output=True).returncode != 0
    with sqlite3.connect(live) as db:
        assert db.execute("PRAGMA quick_check").fetchone()==("ok",)
    db.close()


def test_backup_rejects_unknown_sqlite(tmp_path):
    source = tmp_path / "unrelated.db"
    with sqlite3.connect(source) as db:
        db.execute("create table unrelated (id integer)")
    db.close()
    response = subprocess.run(launcher("--restore",source,"--data-dir",tmp_path/"fresh"),capture_output=True)
    assert response.returncode
    assert source.exists() and not (tmp_path/"fresh"/"bayyinah.db").exists()
