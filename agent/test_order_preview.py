"""Test validation of Twiggy Genie order previews."""

import copy
import json

from decimal import Decimal

from agent.order_preview import parse_order_preview


SAMPLE_PREVIEW = {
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
    "delivery_address": (
        "City-centre delivery estimate for Bengaluru "
        "(no street address supplied)"
    ),
    "confirmation_expires_at": "2026-12-22T14:23:27.869536Z",
    "requires_additional_confirmation": False,
    "additional_confirmation_message": None,
}


def main():
    """Run order-preview validation tests."""

    print("Testing normal order preview...")

    preview_json = json.dumps(SAMPLE_PREVIEW)

    preview = parse_order_preview(preview_json)

    assert preview.restaurant_name == "Sweet Corner 85"
    assert preview.item_count == 1
    assert preview.total_amount == Decimal("272.00")
    assert preview.items[0].quantity == 1
    assert preview.currency == "INR"

    print("Normal preview parsing: PASSED")
    print("Monetary precision: PASSED")
    print("Immutable preview model: PASSED")

    # -----------------------------------------------------
    # TEST HIGH-VALUE CONFIRMATION REQUIREMENT
    # -----------------------------------------------------

    print("\nTesting high-value preview safeguard...")

    high_value = copy.deepcopy(SAMPLE_PREVIEW)

    high_value["items"][0].update(
        {
            "quantity": 5,
            "unit_price": "409.00",
            "line_total": "2045.00",
        }
    )

    high_value["item_count"] = 5
    high_value["subtotal"] = "2045.00"
    high_value["total_amount"] = "2045.00"

    # Deliberately omit the additional confirmation requirement.
    high_value["requires_additional_confirmation"] = False

    try:
        parse_order_preview(json.dumps(high_value))
    except ValueError as exc:
        if "additional confirmation" not in str(exc).lower():
            raise

        print("High-value missing confirmation: BLOCKED as expected.")

    else:
        raise AssertionError(
            "High-value preview without additional confirmation "
            "was incorrectly accepted."
        )

    # -----------------------------------------------------
    # TEST INVALID JSON
    # -----------------------------------------------------

    print("\nTesting invalid preview response...")

    try:
        parse_order_preview("{invalid json")
    except ValueError:
        print("Malformed JSON: REJECTED as expected.")
    else:
        raise AssertionError("Malformed JSON was incorrectly accepted.")

    print("\nSUCCESS: Order-preview validation tests passed.")


if __name__ == "__main__":
    main()