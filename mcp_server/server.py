"""Twiggy Genie authenticated MCP server."""

from pydantic import AnyHttpUrl
from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings
from mcp_server.tools import register_tools

from mcp_server.auth import TwiggyTokenVerifier
from mcp_server.config import (
    BACKEND_API_URL,
    MCP_HOST,
    MCP_PORT,
    MCP_SERVER_URL,
)


mcp = MCPServer(
    name="twiggy-genie",
    title="Twiggy Genie",
    description="An AI-powered food ordering MCP server.",
    instructions=(
        "Help users discover restaurants, explore menus, manage their "
        "cart, preview orders, place confirmed orders, and track deliveries."
    ),
    token_verifier=TwiggyTokenVerifier(),
    auth=AuthSettings(
        issuer_url=AnyHttpUrl(BACKEND_API_URL),
        resource_server_url=AnyHttpUrl(MCP_SERVER_URL),
        required_scopes=["twiggy:tools"],
        validate_token_resource=False,
    ),
)

register_tools(mcp)

if __name__ == "__main__":
    mcp.run(
        transport="streamable-http",
        host=MCP_HOST,
        port=MCP_PORT,
    )