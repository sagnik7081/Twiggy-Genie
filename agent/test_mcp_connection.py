"""Test authenticated MCP access from the Genie agent."""

import asyncio

import httpx2

from mcp_server.config import BACKEND_API_URL
from agent.mcp_client import list_remote_tools


EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "set_cart_item_quantity",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


async def main():
    """Create a test user and discover authenticated MCP tools."""

    print("Creating evaluation user...")

    async with httpx2.AsyncClient(timeout=30.0) as client:

        response = await client.post(
            f"{BACKEND_API_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Bengaluru",
                "budget": 500,
            },
        )

        response.raise_for_status()

        access_token = response.json()["token"]

    print("Evaluation token obtained successfully.")
    print("Connecting to authenticated MCP server...")

    tools = await list_remote_tools(access_token)

    actual_tools = {tool.name for tool in tools}

    for name in sorted(actual_tools):
        print(f"- {name}")

    if actual_tools != EXPECTED_TOOLS:
        missing = EXPECTED_TOOLS - actual_tools
        unexpected = actual_tools - EXPECTED_TOOLS

        raise AssertionError(
            f"Tool mismatch. Missing: {missing}; "
            f"Unexpected: {unexpected}"
        )

    print("\nAuthenticated MCP connection: SUCCESS")
    print(f"Discovered tools: {len(actual_tools)}")
    print("SUCCESS: Genie agent can access all 9 MCP tools.")


if __name__ == "__main__":
    asyncio.run(main())