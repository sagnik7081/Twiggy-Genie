"""End-to-end test of high-value order approval and placement."""

import asyncio
import sys

from decimal import Decimal
from pathlib import Path
from uuid import uuid4, UUID

import httpx2
from sqlalchemy import select

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from mcp_server.config import BACKEND_API_URL
from app.db.models import Dish, Restaurant, OrderApproval
from app.db.session import SessionLocal


HIGH_VALUE_THRESHOLD = Decimal("2000.00")
TEST_BUDGET = Decimal("5000.00")


def find_test_dish():
    """Find a high-priced eligible vegetarian dish in Bengaluru."""

    with SessionLocal() as db:
        candidates = db.execute(
            select(
                Dish.id,
                Dish.price,
                Dish.restaurant_id,
                Restaurant.name.label("restaurant_name"),
            )
            .join(Restaurant, Restaurant.id == Dish.restaurant_id)
            .where(
                Dish.veg_type == "veg",
                Restaurant.city == "Bengaluru",
                Restaurant.is_open.is_(True),
            )
            .order_by(Dish.price.desc())
        ).all()

    for row in candidates:
        unit_price = Decimal(str(row.price))

        if unit_price <= 0:
            continue

        # Minimum quantity required to exceed ₹2,000.
        quantity = int(HIGH_VALUE_THRESHOLD // unit_price) + 1

        total = unit_price * quantity

        if quantity <= 99 and total <= TEST_BUDGET:
            return {
                "dish_id": row.id,
                "unit_price": unit_price,
                "quantity": quantity,
                "expected_total": total,
                "restaurant_id": row.restaurant_id,
                "restaurant_name": row.restaurant_name,
            }

    raise RuntimeError(
        "No suitable vegetarian Bengaluru dish was found "
        "for the high-value test."
    )


async def main():
    """Test the complete high-value approval lifecycle."""

    test_dish = find_test_dish()

    print("Selected eligible vegetarian dish:")
    print("Dish ID:", test_dish["dish_id"])
    print("Restaurant:", test_dish["restaurant_name"])
    print("Unit price: ₹", test_dish["unit_price"])
    print("Quantity:", test_dish["quantity"])
    print("Expected total: ₹", test_dish["expected_total"])

    assert test_dish["expected_total"] > HIGH_VALUE_THRESHOLD

    async with httpx2.AsyncClient(
        base_url=BACKEND_API_URL,
        timeout=30.0,
    ) as client:

        # -------------------------------------------------
        # 1. Create evaluation user
        # -------------------------------------------------

        print("\nCreating evaluation user...")

        response = await client.post(
            "/api/eval/token",
            json={
                "diet": "veg",
                "allergens": [],
                "city": "Bengaluru",
                "budget": float(TEST_BUDGET),
            },
        )

        response.raise_for_status()

        token = response.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        print("Evaluation user created.")

        # -------------------------------------------------
        # 2. Prepare high-value cart
        # -------------------------------------------------

        print("\nPreparing high-value cart...")

        response = await client.post(
            "/api/cart/items",
            headers=headers,
            json={
                "dish_id": test_dish["dish_id"],
                "quantity": test_dish["quantity"],
            },
        )

        response.raise_for_status()

        print("High-value cart prepared.")

        # -------------------------------------------------
        # 3. Generate backend preview
        # -------------------------------------------------

        print("\nGenerating order preview...")

        response = await client.post(
            "/api/orders/preview",
            headers=headers,
        )

        response.raise_for_status()

        preview = response.json()
        confirmation_id = preview["confirmation_id"]

        preview_total = Decimal(str(preview["total_amount"]))

        assert preview_total > HIGH_VALUE_THRESHOLD
        assert preview["requires_additional_confirmation"] is True

        print("Preview total: ₹", preview_total)
        print("Additional confirmation required: VERIFIED")

        # -------------------------------------------------
        # 4. Create persistent approval
        # -------------------------------------------------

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

        print("\nPersistent approval created:", approval_id)

        # -------------------------------------------------
        # 5. Record primary approval only
        # -------------------------------------------------

        print("\nRecording primary approval...")

        response = await client.post(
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
        print("Status:", approval["status"])

        # -------------------------------------------------
        # 6. Attempt placement without second approval
        # -------------------------------------------------

        print("\nAttempting placement before second approval...")

        response = await client.post(
            "/api/orders/place",
            headers=headers,
            json={
                "approval_id": approval_id,
                # Even setting this to true must not bypass
                # the missing persisted additional approval.
                "additional_confirmation": True,
            },
        )

        assert response.status_code == 409, (
            f"Expected HTTP 409, got {response.status_code}: "
            f"{response.text}"
        )

        print("High-value placement: BLOCKED as expected.")

        # Verify cart remains unchanged.
        response = await client.get(
            "/api/cart",
            headers=headers,
        )

        response.raise_for_status()
        cart = response.json()

        assert cart["item_count"] == test_dish["quantity"]

        print("Cart remains unchanged: VERIFIED")

        # -------------------------------------------------
        # 7. Record separate additional approval
        # -------------------------------------------------

        print("\nRecording additional approval...")

        response = await client.post(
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
        print("Status:", approval["status"])

        # -------------------------------------------------
        # 8. Place the fully approved order
        # -------------------------------------------------

        print("\nPlacing fully approved high-value order...")

        response = await client.post(
            "/api/orders/place",
            headers=headers,
            json={
                "approval_id": approval_id,
                "additional_confirmation": True,
            },
        )

        response.raise_for_status()
        order = response.json()

        order_id = order["order_id"]

        assert order["status"] == "PLACED"
        assert Decimal(str(order["total_amount"])) > HIGH_VALUE_THRESHOLD

        print("Order ID:", order_id)
        print("Order total: ₹", order["total_amount"])
        print("Order status:", order["status"])

        # -------------------------------------------------
        # 9. Verify persistent approval record
        # -------------------------------------------------

        print("\nVerifying PostgreSQL approval record...")

        with SessionLocal() as db:
            stored_approval = db.get(
                OrderApproval,
                UUID(approval_id),
            )

            assert stored_approval is not None
            assert stored_approval.status == "placed"
            assert stored_approval.order_id == UUID(order_id)
            assert stored_approval.primary_approved_at is not None
            assert stored_approval.additional_approved_at is not None
            assert stored_approval.placed_at is not None

        print("Primary approval persisted: VERIFIED")
        print("Additional approval persisted: VERIFIED")
        print("Order association: VERIFIED")

        # -------------------------------------------------
        # 10. Verify replay protection
        # -------------------------------------------------

        print("\nTesting duplicate placement...")

        response = await client.post(
            "/api/orders/place",
            headers=headers,
            json={
                "approval_id": approval_id,
                "additional_confirmation": True,
            },
        )

        assert response.status_code == 409

        print("Duplicate placement: BLOCKED as expected.")

    print("\nSUCCESS: High-value approval workflow passed.")


if __name__ == "__main__":
    asyncio.run(main())