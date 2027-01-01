"""Apply new database migrations, in order, each only once.

Run from the project folder: python -m scripts.migrate

A migration is a numbered SQL file in db/migrations. The schema_migrations table
remembers which files have already run.
"""

from pathlib import Path

import psycopg

from backend.database import PROJECT_ROOT, connect

MIGRATIONS_FOLDER = PROJECT_ROOT / "db" / "migrations"


def migrate(connection: psycopg.Connection, folder: Path = MIGRATIONS_FOLDER) -> list[str]:
    """Apply the migrations that have not run yet and return their file names.

    The connection must use autocommit, so each file is saved on its own.
    """
    connection.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations ("
        "name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
    )
    done = {row[0] for row in connection.execute("SELECT name FROM schema_migrations")}
    applied = []
    for file in sorted(folder.glob("*.sql")):
        if file.name in done:
            continue
        # A transaction is all or nothing: if the file fails, none of it is kept.
        with connection.transaction():
            connection.execute(file.read_text(encoding="utf-8"))
            connection.execute("INSERT INTO schema_migrations (name) VALUES (%s)", [file.name])
        applied.append(file.name)
    return applied


def main() -> None:
    with connect(autocommit=True) as connection:
        applied = migrate(connection)
    for name in applied:
        print("Applied", name)
    if not applied:
        print("Nothing to do, the database is up to date.")


if __name__ == "__main__":
    main()
