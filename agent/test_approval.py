"""Test the Twiggy Genie application-controlled approval workflow."""

import copy
import json

from datetime import datetime, timedelta, timezone

from agent.approval import (
    ApprovalError,
    ApprovalExpiredError,
    create_pending_approval,
    record_primary_approval,
    record_additional_approval,
    get_placement_arguments,
    mark_order_placed,
)

from agent.order_preview import parse_order_preview


USER_ID = "test-user-123"
THREAD_ID = "test-thread-123"


def sample_preview(
    total: str = "272.00",
    quantity: int = 1,
    additional_required: bool = False,
):
    """Create a valid backend-shaped preview for testing."""

    now = datetime.now(timezone.utc)

    total_decimal = float(total)

    payload = {
        "confirmation_id": "test-confirmation-id",
        "cart_id": "test-cart-id",
        "cart_version": 2,
        "restaurant_id": "R085",
        "restaurant_name": "Sweet Corner 85",
        "items": [
            {
                "dish_id": "D2125",
                "name": "Idli Sambar (Combo)",
                "veg_type": "veg",
                "allergens": [],
                "quantity": quantity,
                "unit_price": (
                    total if quantity == 1
                    else str(total_decimal / quantity)
                ),
                "line_total": total,
            }
        ],
        "item_count": quantity,
        "subtotal": total,
        "delivery_fee": "0.00",
        "total_amount": total,
        "currency": "INR",
        "distance_km": 2.07,
        "estimated_delivery_minutes": 19,
        "delivery_address": "Bengaluru",
        "confirmation_expires_at": (
            now + timedelta(minutes=5)
        ).isoformat(),
        "requires_additional_confirmation": additional_required,
        "additional_confirmation_message": (
            "Additional approval required."
            if additional_required else None
        ),
    }

    return parse_order_preview(json.dumps(payload))


def expect_blocked(function, description: str):
    """Verify that an unsafe operation is rejected."""

    try:
        function()
    except ApprovalError:
        print(f"{description}: BLOCKED as expected.")
    else:
        raise AssertionError(
            f"{description} was incorrectly allowed."
        )


def main():
    """Run approval state-machine tests."""

    # -----------------------------------------------------
    # NORMAL ORDER
    # -----------------------------------------------------

    print("Testing normal order approval...")

    normal_preview = sample_preview()

    normal_record = create_pending_approval(
        normal_preview,
        USER_ID,
        THREAD_ID,
    )

    expect_blocked(
        lambda: get_placement_arguments(
            normal_record,
            USER_ID,
            THREAD_ID,
        ),
        "Placement before approval",
    )

    normal_record = record_primary_approval(
        normal_record,
        USER_ID,
        THREAD_ID,
        approved=True,
    )

    assert normal_record["status"] == "ready_to_place"

    arguments = get_placement_arguments(
        normal_record,
        USER_ID,
        THREAD_ID,
    )

    assert arguments["user_confirmed"] is True
    assert arguments["additional_confirmation"] is False

    normal_record = mark_order_placed(
        normal_record,
        USER_ID,
        THREAD_ID,
        order_id="TEST-ORDER-001",
    )

    assert normal_record["status"] == "placed"

    print("Normal order approval: PASSED")
    print("Placement arguments after approval: PASSED")

    # -----------------------------------------------------
    # HIGH-VALUE ORDER
    # -----------------------------------------------------

    print("\nTesting high-value order approval...")

    high_preview = sample_preview(
        total="2045.00",
        quantity=5,
        additional_required=True,
    )

    high_record = create_pending_approval(
        high_preview,
        USER_ID,
        THREAD_ID,
    )

    high_record = record_primary_approval(
        high_record,
        USER_ID,
        THREAD_ID,
        approved=True,
    )

    assert high_record["status"] == "awaiting_additional_approval"

    expect_blocked(
        lambda: get_placement_arguments(
            high_record,
            USER_ID,
            THREAD_ID,
        ),
        "High-value placement before second approval",
    )

    high_record = record_additional_approval(
        high_record,
        USER_ID,
        THREAD_ID,
        approved=True,
    )

    assert high_record["status"] == "ready_to_place"

    arguments = get_placement_arguments(
        high_record,
        USER_ID,
        THREAD_ID,
    )

    assert arguments["user_confirmed"] is True
    assert arguments["additional_confirmation"] is True

    print("Primary approval: PASSED")
    print("Additional approval: PASSED")
    print("High-value placement arguments: PASSED")

    # -----------------------------------------------------
    # WRONG USER
    # -----------------------------------------------------

    print("\nTesting ownership protection...")

    expect_blocked(
        lambda: record_primary_approval(
            create_pending_approval(
                normal_preview,
                USER_ID,
                THREAD_ID,
            ),
            "another-user",
            THREAD_ID,
            approved=True,
        ),
        "Cross-user approval",
    )

    # -----------------------------------------------------
    # PREVIEW TAMPERING
    # -----------------------------------------------------

    print("\nTesting preview integrity...")

    tampered_record = create_pending_approval(
        normal_preview,
        USER_ID,
        THREAD_ID,
    )

    tampered_record = copy.deepcopy(tampered_record)

    tampered_record["preview_snapshot"]["total_amount"] = "1.00"

    expect_blocked(
        lambda: record_primary_approval(
            tampered_record,
            USER_ID,
            THREAD_ID,
            approved=True,
        ),
        "Modified order preview",
    )

    # -----------------------------------------------------
    # EXPIRY
    # -----------------------------------------------------

    print("\nTesting preview expiration...")

    expired_now = datetime.now(timezone.utc)

    short_lived_preview = parse_order_preview(
        json.dumps(
            {
                **{
                    "confirmation_id": "expiry-test",
                    "cart_id": "expiry-cart",
                    "cart_version": 1,
                    "restaurant_id": "R085",
                    "restaurant_name": "Sweet Corner 85",
                    "items": [
                        {
                            "dish_id": "D2125",
                            "name": "Idli Sambar (Combo)",
                            "veg_type": "veg",
                            "allergens": [],
                            "quantity": 1,
                            "unit_price": "272.00",
                            "line_total": "272.00",
                        }
                    ],
                    "item_count": 1,
                    "subtotal": "272.00",
                    "delivery_fee": "0.00",
                    "total_amount": "272.00",
                    "currency": "INR",
                    "distance_km": 2.07,
                    "estimated_delivery_minutes": 19,
                    "delivery_address": "Bengaluru",
                    "confirmation_expires_at": (
                        expired_now + timedelta(seconds=5)
                    ).isoformat(),
                    "requires_additional_confirmation": False,
                    "additional_confirmation_message": None,
                }
            }
        )
    )

    expired_record = create_pending_approval(
        short_lived_preview,
        USER_ID,
        THREAD_ID,
        now=expired_now,
    )

    try:
        record_primary_approval(
            expired_record,
            USER_ID,
            THREAD_ID,
            approved=True,
            now=expired_now + timedelta(seconds=10),
        )
    except ApprovalExpiredError:
        print("Expired preview approval: BLOCKED as expected.")
    else:
        raise AssertionError(
            "An expired preview was incorrectly approved."
        )

    print("\nSUCCESS: All approval workflow tests passed.")


if __name__ == "__main__":
    main()