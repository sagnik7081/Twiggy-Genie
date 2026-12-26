"""Verify authenticated connectivity to the Twiggy Genie MCP server."""

import asyncio

import httpx
import httpx2

from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from mcp_server.config import BACKEND_API_URL, MCP_SERVER_URL


EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


async def main() -> None:
    # 1. Obtain a fresh evaluation token.
    async with httpx.AsyncClient(
        base_url=BACKEND_API_URL,
        timeout=15.0,
    ) as backend:

        response = await backend.post(
            "/api/eval/token",
            json={
                "diet": "veg",
                "allergens": [],
                "city": "Bengaluru",
                "budget": 500,
            },
        )
        response.raise_for_status()
        token = response.json()["token"]

    print("Evaluation token obtained successfully.")

    # 2. Configure an authenticated MCP HTTP client.
    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {token}"},
        timeout=httpx2.Timeout(30.0, read=300.0),
    ) as http_client:

        transport = streamable_http_client(
            MCP_SERVER_URL,
            http_client=http_client,
        )

        # 3. Connect and discover tools.
        async with Client(transport) as client:
            print("Authenticated MCP connection established.")

            result = await client.list_tools()
            actual_tools = {tool.name for tool in result.tools}

            print(f"\nDiscovered tools: {len(actual_tools)}")

            for name in sorted(actual_tools):
                print("-", name)

            # 4. Verify the expected tool set.
            missing = EXPECTED_TOOLS - actual_tools
            unexpected = actual_tools - EXPECTED_TOOLS

            if missing or unexpected:
                raise RuntimeError(
                    f"Tool mismatch. Missing: {missing}; "
                    f"Unexpected: {unexpected}"
                )

            print("\nSUCCESS: All 8 MCP tools are accessible.")


if __name__ == "__main__":
    asyncio.run(main())