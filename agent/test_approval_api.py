"""Integration test for persistent order approval API endpoints."""

import asyncio
from uuid import uuid4

import httpx2

from mcp_server.config import BACKEND_API_URL


async def main():
    """Test normal order approval without placing an order."""

    async with httpx2.AsyncClient(
        base_url=BACKEND_API_URL,
        timeout=30.0,
    ) as client:

        # -------------------------------------------------
        # 1. Create a fresh evaluation user
        # -------------------------------------------------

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

        headers = {
            "Authorization": f"Bearer {token}"
        }

        print("Evaluation user created.")

        # -------------------------------------------------
        # 2. Prepare a cart
        # -------------------------------------------------

        print("\nPreparing test cart...")

        response = await client.post(
            "/api/cart/items",
            headers=headers,
            json={
                "dish_id": "D2125",
                "quantity": 1,
            },
        )

        response.raise_for_status()
        print("Cart item added.")

        # -------------------------------------------------
        # 3. Generate a backend order preview
        # -------------------------------------------------

        print("\nGenerating order preview...")

        response = await client.post(
            "/api/orders/preview",
            headers=headers,
        )

        response.raise_for_status()
        preview = response.json()

        confirmation_id = preview["confirmation_id"]

        print("Preview total: ₹", preview["total_amount"])
        print("Confirmation generated.")

        # -------------------------------------------------
        # 4. Create persistent approval
        # -------------------------------------------------

        print("\nCreating persistent approval...")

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

        assert approval["status"] == "pending_primary_approval"
        assert approval["order_id"] is None
        assert approval["preview_snapshot"]["confirmation_id"] == confirmation_id

        print("Approval record created:", approval_id)
        print("Initial status:", approval["status"])
        print("Preview snapshot: VERIFIED")

        # -------------------------------------------------
        # 5. Record primary approval
        # -------------------------------------------------

        print("\nRecording primary approval...")

        response = await client.post(
            f"/api/orders/approvals/{approval_id}/primary",
            headers=headers,
            json={"approved": True},
        )

        response.raise_for_status()
        approval = response.json()

        assert approval["status"] == "ready_to_place"
        assert approval["primary_approved_at"] is not None
        assert approval["order_id"] is None

        print("Primary approval: VERIFIED")
        print("Final approval status:", approval["status"])

        # -------------------------------------------------
        # 6. Verify repeated approval is blocked
        # -------------------------------------------------

        print("\nTesting approval replay protection...")

        response = await client.post(
            f"/api/orders/approvals/{approval_id}/primary",
            headers=headers,
            json={"approved": True},
        )

        assert response.status_code == 409, (
            f"Expected HTTP 409, got {response.status_code}: "
            f"{response.text}"
        )

        print("Repeated primary approval: BLOCKED as expected.")

        # -------------------------------------------------
        # 7. Verify additional approval is not required
        # -------------------------------------------------

        response = await client.post(
            f"/api/orders/approvals/{approval_id}/additional",
            headers=headers,
            json={"approved": True},
        )

        assert response.status_code == 409

        print("Unnecessary additional approval: BLOCKED.")

        # -------------------------------------------------
        # 8. Verify order was not placed
        # -------------------------------------------------

        response = await client.get(
            "/api/cart",
            headers=headers,
        )

        response.raise_for_status()
        cart = response.json()

        assert cart["item_count"] == 1
        assert approval["order_id"] is None

        print("\nCart remains unchanged: VERIFIED")
        print("Order placement: NOT PERFORMED")

    print("\nSUCCESS: Persistent approval API test passed.")


if __name__ == "__main__":
    asyncio.run(main())