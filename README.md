# Support Desk Copilot

Reads a support ticket, finds relevant help material and drafts a reply with sources. A person must approve anything that changes data. The full design is in [plan.md](plan.md).

**Status:** early setup. The API has health checks, the MCP server has tools that read a ticket, search help articles and past tickets, and check a version, and the database has its tables, made-up customers and searchable sample data. Search only matches keywords for now. There is no chat model or review screen so far.

## What you need
- Python 3.14 (check: `python3 --version` on Mac, `py -3.14 --version` on Windows)
- Git (check: `git --version`)
- [Docker Desktop](https://docs.docker.com/desktop/), open and running (check: `docker info` shows a `Server` section with no error). It runs the database in a container, which is a small isolated environment.

If you have just installed one of these, close your terminal and open a new one, or the command may not be found.

## First-time setup
Open a terminal in the folder where you keep your projects, then get the code (skip this if you already have it):
```
git clone https://github.com/m4nasw1/support-desk-copilot.git
cd support-desk-copilot
```
Stay in this `support-desk-copilot` folder for every command below. Run the steps for your computer. A virtual environment (`.venv`) is a private package folder for this project.

**Mac**
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
```

**Windows (PowerShell)**
```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (!(Test-Path .env)) { Copy-Item .env.example .env }
```
If PowerShell blocks the activate step, run `Set-ExecutionPolicy -Scope Process RemoteSigned` and try again. It affects only that window.

Your prompt should now start with `(.venv)`.

Now open `.env` (`open -e .env` on Mac, `notepad .env` on Windows). If the password is still `replace-me`, change it to your own, using letters and numbers only. Save the file. Do this before starting the database.

## Run it
In each new terminal, go to the project folder and activate the virtual environment (the second setup step). These commands are the same on Mac and Windows.

Start the database first. The first time, it downloads the database image, so it can take a few minutes. The API keeps its terminal busy while it runs, so open a second terminal for the other commands. The MCP test tool and the sample collector need neither the database nor the API. The database tests are skipped if the database is off.

| What | Command |
|---|---|
| Start the database | `docker compose up -d --wait` |
| Create or update the tables | `python -m scripts.migrate` |
| Add made-up customers and tickets | `python -m scripts.seed` |
| Load the sample data, after collecting it | `python -m scripts.ingest` |
| Start the API | `python -m uvicorn backend.main:app --reload` |
| Call the MCP test tool | `python scripts/call_ping.py` |
| Call a real MCP tool | `python scripts/call_tools.py 1 get_ticket` (more below) |
| Run the tests | `python -m pytest` |
| Collect the sample data | `python scripts/collect_samples.py` |
| Stop the API | `Ctrl+C` |
| Stop the database, keeping its data | `docker compose down` |

With the API running, open:
- http://127.0.0.1:8000/health: is the app running? Expect `{"status":"ok"}`
- http://127.0.0.1:8000/health/db: can it reach the database, and is pgvector (the add-on for AI search) on? Expect `{"status":"ok","pgvector":"1.0.0"}`
- http://127.0.0.1:8000/docs: a page for trying the API

Run `scripts.migrate` after the first start, and again whenever you pull a new file in `db/migrations/`. Then run `scripts.seed` once. Both are safe to repeat.

`scripts.ingest` cleans the collected data, splits it into chunks and stores each with its embedding (numbers that capture its meaning). The first run downloads a free model of about 65 MB into `.model_cache/`. A warning about symlinks on Windows is harmless. It is safe to repeat: run it again after `scripts.seed` or after the data changes.

`call_ping.py` starts the MCP server itself and should end with `Reply: pong: hello`. The tests should all pass. They use a separate database, so your data is not touched.

`collect_samples.py` needs internet but no account. It saves 10 Streamlit help articles and 10 past tickets in `data/samples.jsonl`. Git ignores `data/`, so each of us runs it once.

## Call the MCP tools
The database must be on, with the tables and sample data loaded. The number is the ticket to work on: `scripts.seed` makes tickets 1 to 6 in a new database.

```
python scripts/call_tools.py 1 get_ticket
python scripts/call_tools.py 1 search_knowledge "dashboard shows old numbers"
python scripts/call_tools.py 1 check_product_version
```

- `get_ticket` reads the ticket.
- `search_knowledge` finds help articles and solved tickets that share a word with your search. It shows public ones and that customer's own. Each result's `type` says which it is.
- `check_product_version` compares the ticket's Streamlit version with the newest on PyPI, the public Python package list. It needs internet but no account.

Our code chooses the ticket when it starts the server. The tools have no ticket or customer argument, so the model cannot ask for another customer's data.

## Folders
| Path | Purpose |
|---|---|
| `backend/` | FastAPI app |
| `mcp_server/` | MCP server and its tools |
| `scripts/` | Small programs we run by hand |
| `tests/` | Automated tests |
| `.model_cache/` | The embedding model (downloaded by the script, not in Git) |
| `data/` | Collected sample data (created by the script, not in Git) |
| `docs/data-formats.md` | The formats we both build against |
| `db/migrations/` | Numbered SQL files that create and change the tables |
| `db/init.sql` | Switches on pgvector when the database is first created |

## Common problems
- **`No module named 'fastembed'`:** a teammate added a package. Run `python -m pip install -r requirements.txt` again.
- **`docker` is not recognized / command not found:** open Docker Desktop, then close your terminal and open a new one. In VS Code, restart VS Code itself.
- **Cannot connect to Docker:** open Docker Desktop and wait for it to finish starting.
- **Port 8000 is in use:** the API is probably still running in another terminal. Press `Ctrl+C` there.
- **Port 5432 is in use:** change `POSTGRES_PORT` in `.env` to `5433`, then start the database again.
- **Password fails after you edit `.env`:** the database keeps the password it was created with. Put the old one back. If you can lose all local data, `docker compose down -v` deletes the database so you can start again.
