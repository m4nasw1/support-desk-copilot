"""Health endpoint tests. They fake the database, so Docker is not needed."""

import psycopg
from fastapi.testclient import TestClient

from backend import main

client = TestClient(main.app)


def test_health_is_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_database_health_is_ok(monkeypatch):
    monkeypatch.setattr(main, "get_pgvector_version", lambda: "1.0.0")
    response = client.get("/health/db")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "pgvector": "1.0.0"}


def test_database_down_gives_503_without_details(monkeypatch):
    def fail():
        raise psycopg.OperationalError("private connection details")

    monkeypatch.setattr(main, "get_pgvector_version", fail)
    response = client.get("/health/db")
    assert response.status_code == 503
    assert "private" not in response.text


def test_missing_pgvector_gives_503(monkeypatch):
    monkeypatch.setattr(main, "get_pgvector_version", lambda: None)
    assert client.get("/health/db").status_code == 503
