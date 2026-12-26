"""End-to-end test of approved normal-order placement."""

import asyncio
import sys

from pathlib import Path
from uuid import uuid4, UUID

import httpx2

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from mcp_server.config import BACKEND_API_URL
from app.db.models import OrderApproval
from app.db.session import SessionLocal


async def main():
    async with httpx2.AsyncClient(
        base_url=BACKEND_API_URL,
        timeout=30.0,
    ) as client:

        # 1. Create evaluation user
        print("Creating evaluation user...")

        response = await client.post(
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
        headers = {"Authorization": f"Bearer {token}"}

        print("Evaluation user created.")

        # 2. Prepare cart
        print("\nAdding test dish...")

        response = await client.post(
            "/api/cart/items",
            headers=headers,
            json={"dish_id": "D2125", "quantity": 1},
        )
        response.raise_for_status()

        print("Dish added successfully.")

        # 3. Generate preview
        print("\nGenerating order preview...")

        response = await client.post(
            "/api/orders/preview",
            headers=headers,
        )
        response.raise_for_status()

        preview = response.json()
        confirmation_id = preview["confirmation_id"]

        print("Restaurant:", preview["restaurant_name"])
        print("Total: ₹", preview["total_amount"])

        assert preview["requires_additional_confirmation"] is False

        # 4. Create persistent approval
        conversation_id = str(uuid4())

        response = await client.post(
            "/api/orders/approvals",
            headers=headers,
            json={
                "confirmation_id": confirmation_id,
                "conversation_id": conversation_id,
            },
        )
        response.raise_for_status()

        approval = response.json()
        approval_id = approval["approval_id"]

        print("\nPersistent approval created:", approval_id)
        assert approval["status"] == "pending_primary_approval"

        # 5. Record primary approval
        print("\nRecording explicit primary approval...")

        response = await client.post(
            f"/api/orders/approvals/{approval_id}/primary",
            headers=headers,
            json={"approved": True},
        )
        response.raise_for_status()

        approval = response.json()

        assert approval["status"] == "ready_to_place"
        assert approval["primary_approved_at"] is not None

        print("Primary approval: VERIFIED")
        print("Approval status:", approval["status"])

        # 6. Place order using approval_id
        print("\nPlacing approved order...")

        response = await client.post(
            "/api/orders/place",
            headers=headers,
            json={
                "approval_id": approval_id,
                "additional_confirmation": False,
            },
        )

        response.raise_for_status()
        order = response.json()

        order_id = order["order_id"]

        assert order["status"] == "PLACED"
        assert order["confirmation_id"] == confirmation_id

        print("Order ID:", order_id)
        print("Order status:", order["status"])

        # 7. Verify approval persisted as placed
        print("\nVerifying PostgreSQL approval record...")

        with SessionLocal() as db:
            stored_approval = db.get(
                OrderApproval,
                UUID(approval_id),
            )

            assert stored_approval is not None
            assert stored_approval.status == "placed"
            assert stored_approval.order_id == UUID(order_id)
            assert stored_approval.placed_at is not None

        print("Approval status in PostgreSQL: placed")
        print("Order association: VERIFIED")

        # 8. Verify cart consumed
        response = await client.get(
            "/api/cart",
            headers=headers,
        )
        response.raise_for_status()

        cart = response.json()

        assert cart["item_count"] == 0

        print("Cart consumed: VERIFIED")

        # 9. Verify replay protection
        print("\nTesting duplicate placement...")

        response = await client.post(
            "/api/orders/place",
            headers=headers,
            json={
                "approval_id": approval_id,
                "additional_confirmation": False,
            },
        )

        assert response.status_code == 409, (
            f"Expected 409, got {response.status_code}: "
            f"{response.text}"
        )

        print("Duplicate placement: BLOCKED as expected.")

    print("\nSUCCESS: Approved normal-order placement passed.")


if __name__ == "__main__":
    asyncio.run(main())