"""Start our MCP server for one ticket, call a tool and print the reply.

Run from the project folder, with the database on:

    python scripts/call_tools.py 1 get_ticket
    python scripts/call_tools.py 1 search_past_tickets "dashboard shows old numbers"
    python scripts/call_tools.py 1 check_product_version

The number is the ticket. Here you choose it; in the app, the backend will.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TOOLS = ["get_ticket", "search_past_tickets", "check_product_version"]


async def call(ticket_id: int, tool: str, arguments: dict) -> None:
    server = StdioServerParameters(
        command=sys.executable,  # the same Python that runs this script
        args=["-m", "mcp_server.server", "--ticket-id", str(ticket_id)],
        cwd=PROJECT_ROOT,
    )
    async with Client(server, read_timeout_seconds=30) as client:
        result = await client.call_tool(tool, arguments)
    if result.is_error:
        sys.exit(f"The tool failed: {result.content[0].text}")
    print(json.dumps(result.structured_content, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Call one of our MCP tools")
    parser.add_argument("ticket_id", type=int)
    parser.add_argument("tool", choices=TOOLS)
    parser.add_argument("query", nargs="?", help="only for search_past_tickets")
    args = parser.parse_args()
    if (args.tool == "search_past_tickets") != (args.query is not None):
        parser.error("search_past_tickets needs a query, and the other tools take none")
    asyncio.run(call(args.ticket_id, args.tool, {"query": args.query} if args.query else {}))


if __name__ == "__main__":
    main()
