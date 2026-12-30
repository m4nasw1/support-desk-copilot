"""The FastAPI app. Start it with: python -m uvicorn backend.main:app --reload"""

import logging

import psycopg
from fastapi import FastAPI, HTTPException

from backend.database import get_pgvector_version

logger = logging.getLogger("uvicorn.error")

app = FastAPI(title="Support Desk Copilot")


@app.get("/health")
def health() -> dict[str, str]:
    """Is the app running?"""
    return {"status": "ok"}


@app.get("/health/db")
def database_health() -> dict[str, str]:
    """Can the app reach the database, and is pgvector switched on?"""
    try:
        version = get_pgvector_version()
    except psycopg.Error as error:
        # Details go to our log, not to the caller.
        logger.error("Database check failed: %s", error)
        raise HTTPException(status_code=503, detail="Database is not reachable")

    if version is None:
        raise HTTPException(status_code=503, detail="pgvector is not switched on")
    return {"status": "ok", "pgvector": version}
