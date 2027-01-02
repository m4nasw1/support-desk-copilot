"""Start our MCP server, call its ping tool and print the reply.

Run from the project folder: python scripts/call_ping.py
"""

import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

PROJECT_ROOT = Path(__file__).resolve().parent.parent


async def main() -> None:
    server = StdioServerParameters(
        command=sys.executable,  # the same Python that runs this script
        # ping does not use the ticket, so any number works.
        args=["-m", "mcp_server.server", "--ticket-id", "1"],
        cwd=PROJECT_ROOT,
    )
    async with Client(server, read_timeout_seconds=15) as client:
        tools = await client.list_tools()
        print("Tools:", [tool.name for tool in tools.tools])

        result = await client.call_tool("ping", {"message": "hello"})
        if result.is_error:
            sys.exit(f"The ping tool failed: {result.content}")
        print("Reply:", result.content[0].text)


if __name__ == "__main__":
    asyncio.run(main())
