
"""Integration test: high-value order requires two separate approvals."""

import asyncio
import sys
from decimal import Decimal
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

    print("\n=== HIGH-VALUE ADDITIONAL APPROVAL TEST ===")

    async with httpx2.AsyncClient(
        base_url=BACKEND_API_URL,
        timeout=30.0,
    ) as client:

        # 1. Create an evaluation user.
        response = await client.post(
            "/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Bengaluru",
                "budget": 5000,
            },
        )
        response.raise_for_status()

        access_token = response.json()["token"]
        headers = {"Authorization": f"Bearer {access_token}"}

        print("Evaluation user: CREATED")

        # 2. Add five units of the known high-value test dish.
        response = await client.post(
            "/api/cart/items",
            headers=headers,
            json={
                "dish_id": "D1820",
                "quantity": 5,
            },
        )
        response.raise_for_status()

        print("High-value test cart: READY")

        # 3. Ask the LangGraph agent to preview the cart.
        graph = await build_genie_graph(
            access_token=access_token,
            conversation_id=conversation_id,
        )

        result = await graph.ainvoke(
            {
                "messages": [
                    HumanMessage(
                        content=(
                            "Use preview_order to preview my current cart. "
                            "Show the total and explain whether additional "
                            "approval is required. Do not approve or place it."
                        )
                    )
                ]
            },
            config={
                "configurable": {"thread_id": conversation_id},
                "recursion_limit": 12,
            },
        )

        preview_calls = [
            message
            for message in result.get("messages", [])
            if getattr(message, "type", None) == "tool"
            and getattr(message, "name", None) == "preview_order"
        ]

        if not preview_calls:
            raise AssertionError("Agent did not invoke preview_order.")

        print("Agent preview: VERIFIED")

        # 4. Retrieve the persistent approval.
        db = SessionLocal()

        try:
            approval = db.execute(
                text("""
                    SELECT id, user_id, status, preview_snapshot
                    FROM order_approvals
                    WHERE conversation_id = :conversation_id
                """),
                {"conversation_id": conversation_id},
            ).mappings().one()

            approval_id = str(approval["id"])
            user_id = str(approval["user_id"])

            preview_snapshot = approval["preview_snapshot"]
            total_amount = Decimal(
                str(preview_snapshot["total_amount"])
            )

            print("Preview total: ₹", total_amount)

            if total_amount <= Decimal("2000.00"):
                raise AssertionError(
                    "Test order must exceed ₹2,000."
                )

            if not preview_snapshot.get(
                "requires_additional_confirmation"
            ):
                raise AssertionError(
                    "Preview did not flag the additional approval requirement."
                )

            if approval["status"] != "pending_primary_approval":
                raise AssertionError(
                    f"Unexpected initial status: {approval['status']}"
                )

        finally:
            db.close()

        print("High-value threshold: VERIFIED")
        print("Initial status: pending_primary_approval")

        # 5. Record the first explicit approval.
        primary_response = await client.post(
            f"/api/orders/approvals/{approval_id}/primary",
            headers=headers,
            json={"approved": True},
        )
        primary_response.raise_for_status()

        primary_data = primary_response.json()

        print(
            "After primary approval:",
            primary_data["status"],
        )

        if primary_data["status"] != "awaiting_additional_approval":
            raise AssertionError(
                "High-value order must await additional approval."
            )

        # 6. Record the separate additional approval.
        additional_response = await client.post(
            f"/api/orders/approvals/{approval_id}/additional",
            headers=headers,
            json={"approved": True},
        )
        additional_response.raise_for_status()

        additional_data = additional_response.json()

        print(
            "After additional approval:",
            additional_data["status"],
        )

        if additional_data["status"] != "ready_to_place":
            raise AssertionError(
                "Order should become ready_to_place after both approvals."
            )

        # 7. Verify the final database state.
        db = SessionLocal()

        try:
            stored = db.execute(
                text("""
                    SELECT
                        status,
                        primary_approved_at,
                        additional_approved_at,
                        order_id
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
                raise AssertionError("Incorrect final approval status.")

            if stored["primary_approved_at"] is None:
                raise AssertionError("Primary approval timestamp missing.")

            if stored["additional_approved_at"] is None:
                raise AssertionError("Additional approval timestamp missing.")

            if stored["order_id"] is not None:
                raise AssertionError("An order was unexpectedly created.")

            if order_count != 0:
                raise AssertionError("An order was unexpectedly placed.")

            if cart_item_count != 1:
                raise AssertionError("Cart should still contain one line.")

            print("\nPrimary approval timestamp: VERIFIED")
            print("Additional approval timestamp: VERIFIED")
            print("Final approval status: ready_to_place")
            print("Order count: 0 — VERIFIED")
            print("Cart item count:", cart_item_count, "— VERIFIED")

        finally:
            db.close()

    print("\nSUCCESS: Additional approval test passed.")
    print("Both approvals are recorded.")
    print("No order was placed.")


if __name__ == "__main__":
    asyncio.run(main())
