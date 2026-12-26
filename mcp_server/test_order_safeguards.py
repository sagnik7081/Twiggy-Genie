"""Verify persistent approval safeguards through MCP."""

import asyncio
from decimal import Decimal
from uuid import uuid4

import httpx
import httpx2

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import TextContent

from mcp_server.config import BACKEND_API_URL, MCP_SERVER_URL


def get_data(result, name):
    """Extract successful structured MCP results."""

    if result.is_error:
        messages = [
            item.text
            for item in result.content
            if isinstance(item, TextContent)
        ]
        raise RuntimeError(f"{name} failed: {'; '.join(messages)}")

    if result.structured_content is None:
        raise RuntimeError(f"{name} returned no structured data.")

    return result.structured_content


async def main():
    """Test that MCP cannot bypass persistent high-value approval."""

    # 1. Create a fresh evaluation user.
    async with httpx.AsyncClient(
        base_url=BACKEND_API_URL,
        timeout=30.0,
    ) as backend:

        response = await backend.post(
            "/api/eval/token",
            json={
                "diet": "veg",
                "allergens": [],
                "city": "Bengaluru",
                "budget": 5000,
            },
        )
        response.raise_for_status()

        token = response.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

    print("Evaluation user created.")

    async with httpx2.AsyncClient(
        headers=headers,
        timeout=httpx2.Timeout(30.0, read=300.0),
    ) as http_client:

        async with streamable_http_client(
            MCP_SERVER_URL,
            http_client=http_client,
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream, 
                write_stream,
            ) as client:

                await client.initialize()


                # 2. Find an eligible vegetarian dish.
                search = get_data(
                    await client.call_tool(
                        "search_restaurants",
                        {"limit": 100},
                    ),
                    "search_restaurants",
                )

                candidates = []

                for restaurant in search["restaurants"]:
                    menu = get_data(
                        await client.call_tool(
                            "get_menu",
                            {"restaurant_id": restaurant["id"]},
                        ),
                        "get_menu",
                    )

                    for dish in menu["dishes"]:
                        price = Decimal(str(dish["price"]))

                        if not dish["eligible_for_user"] or price <= 0:
                            continue

                        quantity = int(
                            Decimal("2000") // price
                        ) + 1

                        total = price * quantity

                        if quantity <= 99 and total <= Decimal("5000"):
                            candidates.append(
                                (price, quantity, dish)
                            )

                if not candidates:
                    raise RuntimeError(
                        "No eligible high-value test dish found."
                    )

                price, quantity, dish = max(
                    candidates,
                    key=lambda item: item[0],
                )

                print("Selected dish:", dish["name"])
                print("Unit price: ₹", price)
                print("Quantity:", quantity)

                # 3. Prepare a high-value cart.
                get_data(
                    await client.call_tool(
                        "add_to_cart",
                        {
                            "dish_id": dish["id"],
                            "quantity": quantity,
                        },
                    ),
                    "add_to_cart",
                )

                print("High-value cart prepared.")

                # 4. Generate the backend preview.
                preview = get_data(
                    await client.call_tool("preview_order", {}),
                    "preview_order",
                )

                total = Decimal(str(preview["total_amount"]))

                assert total > Decimal("2000")
                assert preview["requires_additional_confirmation"] is True

                print("Preview total: ₹", total)
                print("High-value preview: VERIFIED")

                # 5. Create persistent approval through FastAPI.
                conversation_id = str(uuid4())

                async with httpx.AsyncClient(
                    base_url=BACKEND_API_URL,
                    timeout=30.0,
                ) as backend:

                    response = await backend.post(
                        "/api/orders/approvals",
                        headers=headers,
                        json={
                            "confirmation_id": preview["confirmation_id"],
                            "conversation_id": conversation_id,
                        },
                    )
                    response.raise_for_status()

                    approval = response.json()
                    approval_id = approval["approval_id"]

                    assert approval["status"] == "pending_primary_approval"

                    print("Persistent approval created.")

                    # 6. Record primary approval only.
                    response = await backend.post(
                        f"/api/orders/approvals/{approval_id}/primary",
                        headers=headers,
                        json={"approved": True},
                    )
                    response.raise_for_status()

                    approval = response.json()

                    assert approval["status"] == "awaiting_additional_approval"
                    assert approval["primary_approved_at"] is not None
                    assert approval["additional_approved_at"] is None

                print("Primary approval: VERIFIED")
                print("Additional approval: NOT RECORDED")

                # 7. Try to bypass the second approval through MCP.
                # Even though the request sends True, PostgreSQL
                # must reject it because the second approval is absent.
                print("\nAttempting MCP placement without second approval...")

                blocked = await client.call_tool(
                    "place_order",
                    {
                        "approval_id": approval_id,
                        "additional_confirmation": True,
                    },
                )

                if not blocked.is_error:
                    raise AssertionError(
                        "SECURITY FAILURE: MCP placed an order "
                        "without persisted additional approval."
                    )

                error_messages = [
                    item.text
                    for item in blocked.content
                    if isinstance(item, TextContent)
                ]

                error_text = " ".join(error_messages).lower()

                if not any(
                    code in error_text
                    for code in (
                        "approval_required",
                        "additional_approval_required",
                    )
                ):
                    raise AssertionError(
                        f"Unexpected MCP rejection: {error_messages}"
                    )

                print("MCP placement: BLOCKED as expected.")
                print("Backend approval enforcement: VERIFIED")

                # 8. Verify that the cart was not consumed.
                cart = get_data(
                    await client.call_tool("view_cart", {}),
                    "view_cart",
                )

                item_exists = any(
                    item["dish_id"] == dish["id"]
                    and item["quantity"] == quantity
                    for item in cart["items"]
                )

                assert item_exists

                print("Cart remains unchanged: VERIFIED")

    print("\nMCP additional-approval bypass: BLOCKED")
    print("Order placement: NOT PERFORMED")
    print("SUCCESS: Updated MCP safeguards test passed.")


if __name__ == "__main__":
    asyncio.run(main())