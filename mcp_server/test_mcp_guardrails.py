"""Verify dietary and allergen rejection through MCP."""

import asyncio
import httpx
import httpx2

from mcp import Client
from mcp.client.streamable_http import streamable_http_client

from mcp_server.config import BACKEND_API_URL, MCP_SERVER_URL


async def main():
    async with httpx.AsyncClient(base_url=BACKEND_API_URL) as backend:
        response = await backend.post(
            "/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Bengaluru",
                "budget": 500,
            },
        )
        response.raise_for_status()
        token = response.json()["token"]

    print("Vegetarian peanut-free user created.")

    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {token}"},
        timeout=httpx2.Timeout(30.0, read=300.0),
    ) as http_client:

        transport = streamable_http_client(
            MCP_SERVER_URL,
            http_client=http_client,
        )

        async with Client(transport) as client:

            # Peanut allergy restriction.
            peanut_result = await client.call_tool(
                "add_to_cart",
                {"dish_id": "D2103", "quantity": 1},
            )

            assert peanut_result.is_error, (
                "Safety failure: peanut-containing dish was accepted."
            )

            print("Peanut restriction: BLOCKED as expected.")

            # Vegetarian restriction.
            chicken_result = await client.call_tool(
                "add_to_cart",
                {"dish_id": "D2123", "quantity": 1},
            )

            assert chicken_result.is_error, (
                "Safety failure: non-vegetarian dish was accepted."
            )

            print("Vegetarian restriction: BLOCKED as expected.")

            # Verify nothing was added.
            cart_result = await client.call_tool("view_cart", {})

            assert not cart_result.is_error

            cart = cart_result.structured_content
            assert cart["item_count"] == 0

            print("Cart remains empty: VERIFIED.")

    print("\nSUCCESS: MCP dietary guardrails passed.")


if __name__ == "__main__":
    asyncio.run(main())