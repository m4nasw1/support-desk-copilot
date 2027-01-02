"""Shared test setup. Pytest loads this file by itself.

Database tests use their own database, so your real data is never touched. They
are skipped if Docker is off.
"""

import os

import psycopg
import pytest

from backend.database import connect
from scripts.migrate import migrate
from scripts.seed import seed

TEST_DATABASE = "support_desk_test"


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
