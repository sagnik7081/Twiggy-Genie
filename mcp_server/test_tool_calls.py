"""Test read-only Twiggy Genie MCP tool execution."""

import asyncio

import httpx
import httpx2

from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import TextContent

from mcp_server.config import BACKEND_API_URL, MCP_SERVER_URL


async def get_evaluation_token() -> str:
    """Create a fresh evaluation user and return its bearer token."""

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
        return response.json()["token"]


def check_result(name: str, result) -> None:
    """Check whether an MCP tool executed successfully."""

    if result.is_error:
        messages = [
            block.text
            for block in result.content
            if isinstance(block, TextContent)
        ]

        raise RuntimeError(
            f"{name} failed: {'; '.join(messages)}"
        )

    print(f"{name}: SUCCESS")

    if isinstance(result.structured_content, dict):
        print("  Response fields:", list(result.structured_content.keys()))


async def main() -> None:

    # 1. Get a fresh authenticated user token.
    token = await get_evaluation_token()
    print("Evaluation token obtained.")

    # 2. Establish an authenticated MCP connection.
    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {token}"},
        timeout=httpx2.Timeout(30.0, read=300.0),
    ) as http_client:

        transport = streamable_http_client(
            MCP_SERVER_URL,
            http_client=http_client,
        )

        async with Client(transport) as client:

            print("Authenticated MCP connection established.\n")

            # 3. Test restaurant search.
            search_result = await client.call_tool(
                "search_restaurants",
                {"limit": 5},
            )

            check_result("search_restaurants", search_result)

            # 4. Test menu retrieval.
            menu_result = await client.call_tool(
                "get_menu",
                {"restaurant_id": "R001"},
            )

            check_result("get_menu", menu_result)

            # 5. Test cart retrieval.
            cart_result = await client.call_tool(
                "view_cart",
                {},
            )

            check_result("view_cart", cart_result)

    print("\nSUCCESS: All 3 read-only MCP tools executed.")


if __name__ == "__main__":
    asyncio.run(main())