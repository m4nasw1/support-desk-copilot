# Support Desk Copilot

Reads a support ticket, finds relevant help material and drafts a reply with sources. A person must approve anything that changes data. The full design is in [plan.md](plan.md).

**Status:** setup only. The API has health checks, the MCP server has one test tool, and the database has no tables yet. There is no AI model, search or review screen so far.

## What you need
- Python 3.14 (`python3 --version` on Mac, `py --version` on Windows)
- Git
- Docker Desktop, open and running. It runs the database in a container, which is a small isolated environment.

## First-time setup
Get the code, open a terminal in the project folder, then run the steps for your computer. A virtual environment (`.venv`) is a private package folder for this project.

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

Now open `.env`. If the password is still `replace-me`, change it to your own, using letters and numbers only. Do this before starting the database.

## Run it
Activate the virtual environment in each new terminal (the second setup step). These commands are the same on Mac and Windows.

| What | Command |
|---|---|
| Start the database | `docker compose up -d --wait` |
| Start the API | `python -m uvicorn backend.main:app --reload` |
| Call the MCP test tool | `python scripts/call_ping.py` |
| Run the tests | `python -m pytest` |
| Stop the API | `Ctrl+C` |
| Stop the database, keeping its data | `docker compose down` |

With the API running, open:
- http://127.0.0.1:8000/health: is the app running?
- http://127.0.0.1:8000/health/db: can it reach the database, and is pgvector on?
- http://127.0.0.1:8000/docs: a page for trying the API

`call_ping.py` starts the MCP server itself and should end with `Reply: pong: hello`.

## Folders
| Path | Purpose |
|---|---|
| `backend/` | FastAPI app |
| `mcp_server/` | MCP server and its tools |
| `scripts/` | Small programs we run by hand |
| `tests/` | Automated tests |
| `db/init.sql` | Switches on pgvector when the database is first created |

## Common problems
- **Cannot connect to Docker:** open Docker Desktop and wait for it to finish starting.
- **Port 5432 is in use:** change `POSTGRES_PORT` in `.env` to `5433`, then start the database again.
- **Password fails after you edit `.env`:** the database keeps the password it was created with. Put the old one back. If you can lose all local data, `docker compose down -v` deletes the database so you can start again.
