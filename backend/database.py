"""Connects to PostgreSQL using the settings in the .env file."""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# Every search must include this condition and pass customer_id from the ticket
# record. It allows public documents plus that customer's own private ones.
VISIBLE_TO_CUSTOMER = (
    "(documents.visibility = 'public' OR documents.customer_id = %(customer_id)s)"
)


def connect(dbname: str | None = None, autocommit: bool = False) -> psycopg.Connection:
    """Open a connection to our database, or to another one on the same server."""
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=dbname or os.getenv("POSTGRES_DB"),
        user=os.getenv("POSTGRES_USER"),
        password=os.getenv("POSTGRES_PASSWORD"),
        connect_timeout=3,
        autocommit=autocommit,
    )


def get_pgvector_version() -> str | None:
    """Return the installed pgvector version, or None if it is not switched on."""
    with connect() as connection:
        row = connection.execute(
            "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
        ).fetchone()
    return row[0] if row else None
