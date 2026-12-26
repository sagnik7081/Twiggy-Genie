
"""Integration test: explicit primary approval through the FastAPI endpoint."""

import asyncio
import sys
from pathlib import Path
from uuid import uuid4

import httpx2
from langchain_core.messages import HumanMessage
from sqlalchemy import text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_PATH = PROJECT_ROOT / "backend"

if str(BACKEND_PATH) not in sys.path:
    sys.path.insert(0, str(BACKEND_PATH))

from app.db.session import SessionLocal
from agent.graph import build_genie_graph
from mcp_server.config import BACKEND_API_URL


async def main():
    conversation_id = str(uuid4())

    print("\n=== EXPLICIT PRIMARY APPROVAL TEST ===")

    async with httpx2.AsyncClient(
        base_url=BACKEND_API_URL,
        timeout=30.0,
    ) as client:

        # 1. Create a fresh evaluation user.
        response = await client.post(
            "/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Bengaluru",
                "budget": 500,
            },
        )
        response.raise_for_status()

        access_token = response.json()["token"]
        headers = {"Authorization": f"Bearer {access_token}"}

        print("Evaluation user: CREATED")

        # 2. Add one dish to the cart.
        response = await client.post(
            "/api/cart/items",
            headers=headers,
            json={"dish_id": "D2125", "quantity": 1},
        )
        response.raise_for_status()

        print("Test cart: READY")

        # 3. Ask the agent to create the preview and pending approval.
        graph = await build_genie_graph(
            access_token=access_token,
            conversation_id=conversation_id,
        )

        result = await graph.ainvoke(
            {
                "messages": [
                    HumanMessage(
                        content=(
                            "Preview my current cart using preview_order. "
                            "Show the total. Do not approve or place the order."
                        )
                    )
                ]
            },
            config={
                "configurable": {"thread_id": conversation_id},
                "recursion_limit": 12,
            },
        )

        tool_calls = [
            message
            for message in result.get("messages", [])
            if getattr(message, "type", None) == "tool"
            and getattr(message, "name", None) == "preview_order"
        ]

        if not tool_calls:
            raise AssertionError("Agent did not invoke preview_order.")

        print("Agent preview: VERIFIED")

        # 4. Retrieve the approval created by the agent.
        db = SessionLocal()

        try:
            approval = db.execute(
                text("""
                    SELECT id, user_id, status
                    FROM order_approvals
                    WHERE conversation_id = :conversation_id
                """),
                {"conversation_id": conversation_id},
            ).mappings().one()

            approval_id = str(approval["id"])
            user_id = str(approval["user_id"])

            if approval["status"] != "pending_primary_approval":
                raise AssertionError(
                    f"Unexpected initial status: {approval['status']}"
                )

            print("Initial approval status:", approval["status"])

        finally:
            db.close()

        # 5. Simulate a deliberate approval action from the application.
        # This is a direct API call, NOT an LLM/MCP tool call.
        print("\nSending explicit primary approval to FastAPI...")

        approval_response = await client.post(
            f"/api/orders/approvals/{approval_id}/primary",
            headers=headers,
            json={"approved": True},
        )
        approval_response.raise_for_status()

        approval_data = approval_response.json()

        print("API approval response:", approval_data["status"])

        if approval_data["status"] != "ready_to_place":
            raise AssertionError(
                "Normal-value order should become ready_to_place "
                "after primary approval."
            )

        # 6. Verify the database state.
        db = SessionLocal()

        try:
            stored = db.execute(
                text("""
                    SELECT status, primary_approved_at,
                           additional_approved_at, order_id
                    FROM order_approvals
                    WHERE id = :approval_id
                """),
                {"approval_id": approval_id},
            ).mappings().one()

            order_count = db.execute(
                text("""
                    SELECT COUNT(*)
                    FROM orders
                    WHERE user_id = :user_id
                """),
                {"user_id": user_id},
            ).scalar_one()

            cart_item_count = db.execute(
                text("""
                    SELECT COUNT(*)
                    FROM cart_items ci
                    JOIN carts c ON c.id = ci.cart_id
                    WHERE c.user_id = :user_id
                """),
                {"user_id": user_id},
            ).scalar_one()

            if stored["status"] != "ready_to_place":
                raise AssertionError("Database approval status is incorrect.")

            if stored["primary_approved_at"] is None:
                raise AssertionError("Primary approval timestamp is missing.")

            if stored["additional_approved_at"] is not None:
                raise AssertionError(
                    "Additional approval should not be recorded for this order."
                )

            if stored["order_id"] is not None or order_count != 0:
                raise AssertionError("An order was unexpectedly placed.")

            if cart_item_count != 1:
                raise AssertionError("The cart should still contain one item.")

            print("\nPrimary approval timestamp: VERIFIED")
            print("Additional approval: NOT REQUIRED")
            print("Approval status: ready_to_place")
            print("Order count: 0 — VERIFIED")
            print("Cart item count:", cart_item_count, "— VERIFIED")

        finally:
            db.close()

    print("\nSUCCESS: Explicit primary approval test passed.")
    print("The order is authorized but NOT placed.")


if __name__ == "__main__":
    asyncio.run(main())
