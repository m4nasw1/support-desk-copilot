"""Tests for the MCP read tools. They need the Docker database, but no internet."""

import httpx2
import pytest
from mcp import Client

from backend.database import connect
from conftest import TEST_DATABASE
from mcp_server import versions
from mcp_server.server import create_server
from scripts.seed import CUSTOMERS, seed

NAMES = [customer["name"] for customer in CUSTOMERS]
# These words match the private past ticket of every made-up customer.
MATCHES_EVERYONE = "dashboard warehouse appointment"
# The titles that every customer may see. The tickets fixture adds them.
PUBLIC = {"Public ticket", "Public article"}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="module")
def tickets(test_database):
    """Save the sample data, so the tools' own connections can see it.

    Returns one ticket number for each customer name.
    """
    with connect(TEST_DATABASE) as connection:
        seed(connection)
        for source_id, type, title in [
            ("issue-1", "past_ticket", "Public ticket"),
            ("doc-1", "help_article", "Public article"),
        ]:
            connection.execute(
                "WITH document AS (INSERT INTO documents "
                "(source_id, type, title, licence, visibility) "
                "VALUES (%s, %s, %s, 'Apache-2.0', 'public') RETURNING id) "
                "INSERT INTO chunks (document_id, position, text) "
                "SELECT id, 0, 'Public dashboard advice' FROM document",
                [source_id, type, title],
            )
        return dict(connection.execute(
            "SELECT customers.name, min(tickets.id) FROM tickets "
            "JOIN customers ON customers.id = tickets.customer_id GROUP BY customers.name"
        ).fetchall())


@pytest.fixture(autouse=True)
def use_test_database(tickets, monkeypatch):
    """Make the tools connect to the test database."""
    monkeypatch.setenv("POSTGRES_DB", TEST_DATABASE)


async def call(ticket_id, tool, arguments=None):
    async with Client(create_server(ticket_id)) as client:
        return await client.call_tool(tool, arguments or {})


def sources(result):
    """The titles that a search found."""
    return {item["title"] for item in result.structured_content["result"]}


@pytest.mark.anyio
async def test_get_ticket_returns_the_agreed_format(tickets):
    result = await call(tickets["Acorn Analytics"], "get_ticket")
    assert not result.is_error
    ticket = result.structured_content
    assert set(ticket) == {
        "id", "customer_id", "subject", "body", "status", "product_version", "created_at",
    }
    assert ticket["id"] == tickets["Acorn Analytics"]
    assert ticket["subject"] == "App reloads my data every time"


@pytest.mark.anyio
@pytest.mark.parametrize("tool", ["get_ticket", "search_knowledge", "check_product_version"])
async def test_missing_ticket_is_an_error(tool):
    arguments = {"query": "dashboard"} if tool == "search_knowledge" else {}
    result = await call(-1, tool, arguments)
    assert result.is_error
    assert "does not exist" in result.content[0].text


@pytest.mark.anyio
async def test_search_returns_the_agreed_format_best_first(tickets):
    result = await call(tickets["Acorn Analytics"], "search_knowledge",
                        {"query": "old sales dashboard"})
    found = result.structured_content["result"]
    assert set(found[0]) == {
        "chunk_id", "document_id", "type", "title", "text", "source_url",
        "product_version", "score",
    }
    assert found[0]["title"] == "Sales dashboard shows old numbers"
    assert [item["score"] for item in found] == sorted(
        (item["score"] for item in found), reverse=True)
    assert {item["type"] for item in found} == {"help_article", "past_ticket"}


@pytest.mark.anyio
@pytest.mark.parametrize("query", ["zebra", "the", "!!! & | ' :*"])
async def test_search_without_a_match_is_empty(tickets, query):
    result = await call(tickets["Acorn Analytics"], "search_knowledge", {"query": query})
    assert not result.is_error
    assert result.structured_content["result"] == []


@pytest.mark.anyio
@pytest.mark.parametrize("arguments", [
    {}, {"query": ""}, {"query": "a" * 501}, {"query": "app", "limit": 0},
    {"query": "app", "limit": 11},
])
async def test_bad_search_arguments_are_refused(tickets, arguments):
    result = await call(tickets["Acorn Analytics"], "search_knowledge", arguments)
    assert result.is_error


@pytest.mark.anyio
async def test_search_limit_is_respected(tickets):
    result = await call(tickets["Acorn Analytics"], "search_knowledge",
                        {"query": "dashboard", "limit": 1})
    assert len(result.structured_content["result"]) == 1


# --- One customer cannot read another's data ---

@pytest.mark.anyio
@pytest.mark.parametrize("customer", CUSTOMERS, ids=NAMES)
async def test_search_never_shows_another_customers_tickets(tickets, customer):
    result = await call(tickets[customer["name"]], "search_knowledge",
                        {"query": MATCHES_EVERYONE, "limit": 10})
    assert sources(result) == PUBLIC | {customer["past_ticket"]["title"]}


@pytest.mark.anyio
async def test_model_cannot_choose_another_customer(tickets):
    """Send extra arguments, as a tricked model might. They must change nothing."""
    mine, other = tickets["Acorn Analytics"], tickets["Cedar Clinic"]
    with connect() as connection:
        other_customer = connection.execute(
            "SELECT customer_id FROM tickets WHERE id = %s", [other]).fetchone()[0]
    extra = {"ticket_id": other, "customer_id": other_customer}

    ticket = await call(mine, "get_ticket", extra)
    assert ticket.is_error or ticket.structured_content["id"] == mine

    found = await call(mine, "search_knowledge",
                       {"query": MATCHES_EVERYONE, "limit": 10, **extra})
    assert found.is_error or sources(found) == PUBLIC | {"Sales dashboard shows old numbers"}


@pytest.mark.anyio
async def test_no_tool_offers_a_ticket_or_customer_argument():
    async with Client(create_server(1)) as client:
        tools = (await client.list_tools()).tools
    arguments = {tool.name: set(tool.input_schema.get("properties", {})) for tool in tools}
    assert arguments == {
        "ping": {"message"},
        "get_ticket": set(),
        "search_knowledge": {"query", "limit"},
        "check_product_version": set(),
    }


# --- Versions ---

@pytest.mark.parametrize("ticket_version, status", [
    ("1.9.0", "outdated"),  # as text, "1.9" would wrongly come after "1.10"
    ("1.10.0", "up_to_date"),
    ("1.10", "up_to_date"),
    (None, "unknown"),
    ("the new one", "unknown"),
])
def test_versions_are_compared_as_numbers(ticket_version, status):
    assert versions.compare_versions(ticket_version, "1.10.0").status == status


@pytest.mark.anyio
async def test_check_product_version_uses_the_ticket(tickets, monkeypatch):
    monkeypatch.setattr(versions, "get_latest_version", lambda: "1.50.0")
    result = await call(tickets["Acorn Analytics"], "check_product_version")
    assert result.structured_content == {
        "ticket_version": "1.40.1", "latest_version": "1.50.0", "status": "outdated",
    }


@pytest.mark.anyio
async def test_version_lookup_failure_is_a_clear_error(tickets, monkeypatch):
    def fail():
        raise httpx2.ConnectError("no internet")

    monkeypatch.setattr(versions, "get_latest_version", fail)
    result = await call(tickets["Acorn Analytics"], "check_product_version")
    assert result.is_error
    assert "Could not look up the newest version" in result.content[0].text
