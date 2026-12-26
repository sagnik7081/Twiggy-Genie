
"""Integration test: LangGraph order preview and persistent approval."""

import asyncio
import sys
from pathlib import Path
from uuid import uuid4

import httpx2
from langchain_core.messages import HumanMessage
from sqlalchemy import text

# Make backend's "app" package importable when running from the project root.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

if str(BACKEND_PATH) not in sys.path:
    sys.path.insert(0, str(BACKEND_PATH))

from app.db.session import SessionLocal
from agent.graph import build_genie_graph
from mcp_server.config import BACKEND_API_URL


async def main():
    conversation_id = str(uuid4())

    print("\n=== LANGGRAPH PREVIEW + APPROVAL TEST ===")
    print("Conversation ID:", conversation_id)

    # 1. Create a fresh evaluation user.
    async with httpx2.AsyncClient(
        base_url=BACKEND_API_URL,
        timeout=30.0,
    ) as client:

        token_response = await client.post(
            "/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Bengaluru",
                "budget": 500,
            },
        )
        token_response.raise_for_status()

        access_token = token_response.json()["token"]
        headers = {"Authorization": f"Bearer {access_token}"}

        print("Evaluation user: CREATED")

        # 2. Add a known test dish to the user's cart.
        cart_response = await client.post(
            "/api/cart/items",
            headers=headers,
            json={
                "dish_id": "D2125",
                "quantity": 1,
            },
        )
        cart_response.raise_for_status()

        print("Test dish added to cart: VERIFIED")

        # 3. Build the graph using the same conversation UUID
        # that will be stored with the persistent approval.
        graph = await build_genie_graph(
            access_token=access_token,
            conversation_id=conversation_id,
        )

        # 4. Ask the agent to preview the cart.
        result = await graph.ainvoke(
            {
                "messages": [
                    HumanMessage(
                        content=(
                            "Please use the preview_order tool to preview "
                            "my current cart. Show me the items and total. "
                            "Do not approve or place the order."
                        )
                    )
                ]
            },
            config={
                "configurable": {
                    "thread_id": conversation_id,
                },
                "recursion_limit": 12,
            },
        )

    print("\nAgent response:")
    for message in result.get("messages", []):
        if getattr(message, "type", None) == "ai":
            if message.content:
                print(message.content)

    # 5. Verify that the agent actually invoked preview_order.
    preview_tool_calls = [
        message
        for message in result.get("messages", [])
        if getattr(message, "type", None) == "tool"
        and getattr(message, "name", None) == "preview_order"
    ]

    if not preview_tool_calls:
        raise AssertionError(
            "The agent did not call the preview_order tool."
        )

    print("\nPreview tool invocation: VERIFIED")

    # 6. Inspect the persistent approval and order/cart state in PostgreSQL.
    db = SessionLocal()

    try:
        approval_count = db.execute(
            text("""
                SELECT COUNT(*)
                FROM order_approvals
                WHERE conversation_id = :conversation_id
            """),
            {"conversation_id": conversation_id},
        ).scalar_one()

        if approval_count != 1:
            raise AssertionError(
                f"Expected exactly one approval record; found {approval_count}."
            )

        approval = db.execute(
            text("""
                SELECT
                    id,
                    user_id,
                    confirmation_id,
                    status,
                    order_id
                FROM order_approvals
                WHERE conversation_id = :conversation_id
            """),
            {"conversation_id": conversation_id},
        ).mappings().one()

        print("Persistent approval ID:", approval["id"])
        print("Confirmation ID:", approval["confirmation_id"])
        print("Approval status:", approval["status"])

        if approval["status"] != "pending_primary_approval":
            raise AssertionError(
                "Approval should remain pending_primary_approval."
            )

        if approval["order_id"] is not None:
            raise AssertionError(
                "An order was unexpectedly associated with the approval."
            )

        # Verify no order exists for this evaluation user.
        order_count = db.execute(
            text("""
                SELECT COUNT(*)
                FROM orders
                WHERE user_id = :user_id
            """),
            {"user_id": approval["user_id"]},
        ).scalar_one()

        if order_count != 0:
            raise AssertionError(
                f"Expected zero placed orders; found {order_count}."
            )

        # Verify the cart was not consumed.
        cart_item_count = db.execute(
            text("""
                SELECT COUNT(*)
                FROM cart_items ci
                JOIN carts c ON c.id = ci.cart_id
                WHERE c.user_id = :user_id
            """),
            {"user_id": approval["user_id"]},
        ).scalar_one()

        if cart_item_count == 0:
            raise AssertionError(
                "The cart should still contain its test item."
            )

        print("Pending approval record: VERIFIED")
        print("Order count: 0 — VERIFIED")
        print("Cart item count:", cart_item_count, "— VERIFIED")

    finally:
        db.close()

    print("\nSUCCESS: Agent preview and persistent approval test passed.")
    print("No approval was granted.")
    print("No order was placed.")


if __name__ == "__main__":
    asyncio.run(main())
