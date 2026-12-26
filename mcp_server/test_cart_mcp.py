"""Test adding an eligible dish through the MCP server."""

import asyncio
import httpx
import httpx2

from mcp import Client
from mcp.client.streamable_http import streamable_http_client
from mcp.types import TextContent

from mcp_server.config import BACKEND_API_URL, MCP_SERVER_URL


def get_data(result, tool_name):
    """Extract structured data from an MCP tool response."""

    if result.is_error:
        messages = [
            item.text for item in result.content
            if isinstance(item, TextContent)
        ]
        raise RuntimeError(f"{tool_name} failed: {'; '.join(messages)}")

    if result.structured_content is None:
        raise RuntimeError(f"{tool_name} returned no structured content.")

    return result.structured_content


async def main():
    # Create an isolated evaluation user.
    async with httpx.AsyncClient(base_url=BACKEND_API_URL) as backend:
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

    print("Evaluation user created.")

    # Connect to MCP.
    async with httpx2.AsyncClient(
        headers={"Authorization": f"Bearer {token}"},
        timeout=httpx2.Timeout(30.0, read=300.0),
    ) as http_client:

        transport = streamable_http_client(
            MCP_SERVER_URL,
            http_client=http_client,
        )

        async with Client(transport) as client:

            # Find an open restaurant.
            search_result = await client.call_tool(
                "search_restaurants",
                {"limit": 10},
            )
            search_data = get_data(search_result, "search_restaurants")

            selected_dish = None

            for restaurant in search_data["restaurants"]:
                menu_result = await client.call_tool(
                    "get_menu",
                    {"restaurant_id": restaurant["id"]},
                )
                menu_data = get_data(menu_result, "get_menu")

                eligible = [
                    dish for dish in menu_data["dishes"]
                    if dish["eligible_for_user"]
                ]

                if eligible:
                    selected_dish = eligible[0]
                    break

            if selected_dish is None:
                raise RuntimeError("No eligible dishes found.")

            print("Selected dish:", selected_dish["name"])
            print("Dish ID:", selected_dish["id"])

            # Add the dish through MCP.
            add_result = await client.call_tool(
                "add_to_cart",
                {
                    "dish_id": selected_dish["id"],
                    "quantity": 1,
                },
            )
            add_data = get_data(add_result, "add_to_cart")

            print("add_to_cart: SUCCESS")
            print("Cart item count:", add_data["item_count"])

            # Verify the item in the cart.
            cart_result = await client.call_tool("view_cart", {})
            cart_data = get_data(cart_result, "view_cart")

            found = any(
                item["dish_id"] == selected_dish["id"]
                and item["quantity"] == 1
                for item in cart_data["items"]
            )

            if not found:
                raise RuntimeError("Added dish was not found in the cart.")

            print("view_cart verification: SUCCESS")
            print("Verified dish:", selected_dish["name"])

    print("\nSUCCESS: MCP cart operation verified.")


if __name__ == "__main__":
    asyncio.run(main())