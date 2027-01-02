# Run locally

Extract the release archive first or start in a trusted local checkout. Open a terminal in the folder containing bayyinah.py. If using Git, clone the repository URL into a folder named Bayyinah and change into that folder. Use a current desktop browser. Python 3.12 is the tested version. Node.js is only needed to rebuild frontend sources.

## Windows PowerShell

Use the Python launcher with Python 3.12 installed. These commands do not require changing the PowerShell execution policy.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe bayyinah.py
```

## Linux

Install Python 3.12 with venv and pip support from your distribution. On systems where python3 already selects 3.12, python3 may replace python3.12 below.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python bayyinah.py
```

For other commands in this guide use the same environment executable in place of python, or activate the environment first. The Verify workflow checks these commands and opens the Sakura desk in headless Chrome on Ubuntu. Check the run for your release commit.

The first install downloads packages. The Desk and fictional case work offline thereafter. Keep the launcher running. It opens your browser automatically. If needed, paste the printed address (default `http://127.0.0.1:8001/`) directly into the address bar on the computer where Bayyinah is installed and running. Links from other sites can be blocked by the local access policy. Use `--no-browser` to skip automatic opening or `--port PORT` with an available port from 1024 to 65535. Stop with Ctrl+C.

For a separate workspace run `python bayyinah.py --data-dir "private-folder"`. Repeat that option on every launch and backup. Without it check DATABASE_URL and .env before upgrading an existing installation. Only local SQLite is supported by this launcher. Stop older instances and make a separate copy first. Pending upgrades create a backup before migration.

Run `python bayyinah.py --data-dir "private-folder" --backup` and store the resulting database securely. Test recovery with `python bayyinah.py --restore "path/to/backup.db" --data-dir "restored"`. Use a new directory. Start with --data-dir restored and verify cases and attachments before switching.
