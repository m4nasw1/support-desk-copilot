"""Our MCP server. It has one test tool for now; the real tools come in week 2."""

from mcp.server import MCPServer

mcp = MCPServer("Support Desk Copilot")


@mcp.tool()
def ping(message: str) -> str:
    """Return the message, to prove the server works."""
    return f"pong: {message}"


if __name__ == "__main__":
    # The default transport is stdio: the client starts this program and the two
    # exchange messages through its input and output. Do not use print() here,
    # because it would mix with those messages.
    mcp.run()
