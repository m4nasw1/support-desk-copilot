"""Database tests. They need the Docker database, and are skipped if it is off.

They use their own database, support_desk_test, so your real data is never touched.
"""

import os

import psycopg
import pytest

from backend.database import VISIBLE_TO_CUSTOMER, connect
from scripts.migrate import migrate
from scripts.seed import seed

TEST_DATABASE = "support_desk_test"
TABLES = {
    "customers", "users", "tickets", "documents", "chunks",
    "drafts", "citations", "proposed_actions", "action_logs",
}


@pytest.fixture(scope="module")
def test_database():
    """Create an empty test database with our tables, and delete it afterwards."""
    assert os.getenv("POSTGRES_DB") != TEST_DATABASE, "Use another POSTGRES_DB in .env"
    try:
        server = connect(autocommit=True)
    except psycopg.OperationalError as error:
        pytest.skip(f"Cannot connect to the database. Is it running? {error}")
    with server:
        server.execute(f"DROP DATABASE IF EXISTS {TEST_DATABASE} WITH (FORCE)")
        server.execute(f"CREATE DATABASE {TEST_DATABASE}")
        with connect(TEST_DATABASE, autocommit=True) as connection:
            migrate(connection)
        yield
        server.execute(f"DROP DATABASE {TEST_DATABASE} WITH (FORCE)")


@pytest.fixture
def db(test_database):
    """A connection with the sample data. Each test's changes are undone."""
    connection = connect(TEST_DATABASE)
    seed(connection)
    yield connection
    connection.rollback()
    connection.close()


def count(db, table):
    return db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def add_document(db, source_id="doc-test", type="help_article", visibility="public",
                 customer_id=None):
    return db.execute(
        "INSERT INTO documents (source_id, type, title, licence, visibility, customer_id) "
        "VALUES (%s, %s, 'Test', 'Apache-2.0', %s, %s) RETURNING id",
        [source_id, type, visibility, customer_id],
    ).fetchone()[0]


def add_chunk(db, document_id, position=0, text="Use caching to load data once."):
    return db.execute(
        "INSERT INTO chunks (document_id, position, text) VALUES (%s, %s, %s) RETURNING id",
        [document_id, position, text],
    ).fetchone()[0]


def test_migrations_create_all_tables_and_run_once(test_database):
    with connect(TEST_DATABASE, autocommit=True) as connection:
        assert migrate(connection) == []
        rows = connection.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
        ).fetchall()
    assert {row[0] for row in rows} == TABLES | {"schema_migrations"}


def test_failed_migration_leaves_nothing_behind(test_database, tmp_path):
    (tmp_path / "999_bad.sql").write_text("CREATE TABLE half_done (id int); SELECT oops;")
    with connect(TEST_DATABASE, autocommit=True) as connection:
        with pytest.raises(psycopg.Error):
            migrate(connection, tmp_path)
        assert connection.execute("SELECT to_regclass('half_done')").fetchone()[0] is None
        assert connection.execute(
            "SELECT 1 FROM schema_migrations WHERE name = '999_bad.sql'"
        ).fetchone() is None


def test_seed_runs_only_once(db):
    assert seed(db) is False  # the db fixture already ran it
    assert count(db, "customers") == 3
    assert count(db, "tickets") == 6
    assert count(db, "documents") == 3
    assert count(db, "chunks") == 3


def test_unknown_ticket_status_is_refused(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        db.execute("UPDATE tickets SET status = 'banana'")


def test_ticket_needs_a_real_customer(db):
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        db.execute("INSERT INTO tickets (customer_id, subject, body) VALUES (-1, 'a', 'b')")


def test_unknown_document_type_is_refused(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        add_document(db, type="blog")


def test_private_document_needs_a_customer(db):
    with pytest.raises(psycopg.errors.CheckViolation):
        add_document(db, visibility="private")


def test_public_document_cannot_have_a_customer(db):
    customer_id = db.execute("SELECT min(id) FROM customers").fetchone()[0]
    with pytest.raises(psycopg.errors.CheckViolation):
        add_document(db, customer_id=customer_id)


def test_same_source_id_twice_is_refused(db):
    add_document(db)
    with pytest.raises(psycopg.errors.UniqueViolation):
        add_document(db)


def test_same_chunk_position_twice_is_refused(db):
    document_id = add_document(db)
    add_chunk(db, document_id)
    with pytest.raises(psycopg.errors.UniqueViolation):
        add_chunk(db, document_id)


def test_new_action_starts_as_pending(db):
    status = db.execute(
        "INSERT INTO proposed_actions (tool, arguments) VALUES ('create_ticket', '{}') "
        "RETURNING status"
    ).fetchone()[0]
    assert status == "pending"


def test_customer_sees_public_and_only_their_own_private_chunks(db):
    public_document = add_document(db)
    add_chunk(db, public_document)
    for (customer_id,) in db.execute("SELECT id FROM customers").fetchall():
        owners = db.execute(
            "SELECT documents.customer_id FROM chunks "
            "JOIN documents ON documents.id = chunks.document_id "
            f"WHERE {VISIBLE_TO_CUSTOMER}",
            {"customer_id": customer_id},
        ).fetchall()
        assert sorted(owners, key=str) == sorted([(None,), (customer_id,)], key=str)


def test_missing_customer_sees_only_public_chunks(db):
    add_document(db)
    rows = db.execute(
        f"SELECT visibility FROM documents WHERE {VISIBLE_TO_CUSTOMER}", {"customer_id": None}
    ).fetchall()
    assert rows == [("public",)]


def test_keyword_index_matches_other_word_forms(db):
    chunk_id = add_chunk(db, add_document(db), text="Uploading large files")
    rows = db.execute(
        "SELECT id FROM chunks WHERE search_vector @@ plainto_tsquery('english', 'upload file')"
    ).fetchall()
    assert rows == [(chunk_id,)]


def test_deleting_a_document_removes_chunks_but_keeps_the_quote(db):
    document_id = add_document(db)
    chunk_id = add_chunk(db, document_id)
    draft_id = db.execute(
        "INSERT INTO drafts (ticket_id, text, model) "
        "SELECT min(id), 'Try caching.', 'test' FROM tickets RETURNING id"
    ).fetchone()[0]
    db.execute(
        "INSERT INTO citations (draft_id, chunk_id, quoted_passage) VALUES (%s, %s, 'Use caching')",
        [draft_id, chunk_id],
    )
    db.execute("DELETE FROM documents WHERE id = %s", [document_id])
    assert db.execute("SELECT 1 FROM chunks WHERE id = %s", [chunk_id]).fetchone() is None
    citation = db.execute("SELECT chunk_id, quoted_passage FROM citations").fetchone()
    assert citation == (None, "Use caching")
