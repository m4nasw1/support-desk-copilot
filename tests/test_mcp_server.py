"""MCP tests. The client talks to the server in memory, with no extra process."""

import pytest
from mcp import Client

from mcp_server.server import create_server

# ping does not use the ticket, so these tests need no database.
mcp = create_server(ticket_id=1)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_ping_is_listed_and_replies():
    async with Client(mcp, raise_exceptions=True) as client:
        tools = await client.list_tools()
        assert "ping" in [tool.name for tool in tools.tools]

        result = await client.call_tool("ping", {"message": "hello"})
        assert not result.is_error
        assert result.content[0].text == "pong: hello"


@pytest.mark.anyio
async def test_ping_without_a_message_is_an_error():
    async with Client(mcp) as client:
        result = await client.call_tool("ping", {})
        assert result.is_error
