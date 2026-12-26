"""Test approved high-value order placement through MCP."""

import asyncio
import sys

from decimal import Decimal
from pathlib import Path
from uuid import uuid4, UUID

import httpx
import httpx2

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.types import TextContent

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from mcp_server.config import BACKEND_API_URL, MCP_SERVER_URL
from app.db.models import OrderApproval
from app.db.session import SessionLocal


def get_data(result, name):
    """Extract structured data from a successful MCP call."""

    if result.is_error:
        messages = [
            item.text
            for item in (result.content or [])
            if isinstance(item, TextContent)
        ]
        raise RuntimeError(f"{name} failed: {'; '.join(messages)}")

    if result.structured_content is not None:
        return result.structured_content

    raise RuntimeError(f"{name} returned no structured data.")


async def main():
    """Execute a fully approved high-value order through MCP."""

    # 1. Create evaluation user.
    print("Creating evaluation user...")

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
                ) as mcp:

                    await mcp.initialize()

                    # 2. Discover an eligible high-value dish.
                    print("\nFinding eligible vegetarian dish...")

                    search = get_data(
                        await mcp.call_tool(
                            "search_restaurants",
                            {"limit": 100},
                        ),
                        "search_restaurants",
                    )

                    candidates = []

                    for restaurant in search["restaurants"]:
                        menu = get_data(
                            await mcp.call_tool(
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
                            "No suitable high-value vegetarian dish found."
                        )

                    price, quantity, dish = max(
                        candidates,
                        key=lambda item: item[0],
                    )

                    print("Selected dish:", dish["name"])
                    print("Unit price: ₹", price)
                    print("Quantity:", quantity)

                    # 3. Prepare cart through MCP.
                    get_data(
                        await mcp.call_tool(
                            "add_to_cart",
                            {
                                "dish_id": dish["id"],
                                "quantity": quantity,
                            },
                        ),
                        "add_to_cart",
                    )

                    print("\nCart prepared through MCP.")

                    # 4. Generate preview through MCP.
                    preview = get_data(
                        await mcp.call_tool("preview_order", {}),
                        "preview_order",
                    )

                    total = Decimal(str(preview["total_amount"]))

                    assert total > Decimal("2000")
                    assert preview["requires_additional_confirmation"] is True

                    print("Preview total: ₹", total)
                    print("High-value preview: VERIFIED")

                    # 5. Create persistent approval through FastAPI.
                    conversation_id = str(uuid4())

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

                    print("\nPersistent approval created.")

                    # 6. Record primary approval.
                    response = await backend.post(
                        f"/api/orders/approvals/{approval_id}/primary",
                        headers=headers,
                        json={"approved": True},
                    )
                    response.raise_for_status()

                    approval = response.json()

                    assert approval["status"] == "awaiting_additional_approval"

                    print("Primary approval: VERIFIED")

                    # 7. Record separate additional approval.
                    response = await backend.post(
                        f"/api/orders/approvals/{approval_id}/additional",
                        headers=headers,
                        json={"approved": True},
                    )
                    response.raise_for_status()

                    approval = response.json()

                    assert approval["status"] == "ready_to_place"
                    assert approval["primary_approved_at"] is not None
                    assert approval["additional_approved_at"] is not None

                    print("Additional approval: VERIFIED")
                    print("Approval status:", approval["status"])

                    # 8. Place order through the eighth MCP tool.
                    print("\nCalling MCP place_order...")

                    order = get_data(
                        await mcp.call_tool(
                            "place_order",
                            {
                                "approval_id": approval_id,
                                "additional_confirmation": True,
                            },
                        ),
                        "place_order",
                    )

                    order_id = order["order_id"]

                    assert order["status"] == "PLACED"
                    assert order["confirmation_id"] == preview["confirmation_id"]
                    assert Decimal(str(order["total_amount"])) > Decimal("2000")

                    print("MCP placement: SUCCESS")
                    print("Order ID:", order_id)
                    print("Order status:", order["status"])
                    print("Order total: ₹", order["total_amount"])

                    # 9. Test duplicate placement through MCP.
                    print("\nTesting duplicate MCP placement...")

                    duplicate = await mcp.call_tool(
                        "place_order",
                        {
                            "approval_id": approval_id,
                            "additional_confirmation": True,
                        },
                    )

                    assert duplicate.is_error, (
                        "Security failure: duplicate placement succeeded."
                    )

                    print("Duplicate placement: BLOCKED")

    # 10. Verify database record.
    print("\nVerifying PostgreSQL approval record...")

    with SessionLocal() as db:
        stored = db.get(OrderApproval, UUID(approval_id))

        assert stored is not None
        assert stored.status == "placed"
        assert stored.order_id == UUID(order_id)
        assert stored.primary_approved_at is not None
        assert stored.additional_approved_at is not None
        assert stored.placed_at is not None

    print("Approval status: placed")
    print("Both approval timestamps: VERIFIED")
    print("Order association: VERIFIED")

    print("\nSUCCESS: Approved MCP order placement passed.")


if __name__ == "__main__":
    asyncio.run(main())