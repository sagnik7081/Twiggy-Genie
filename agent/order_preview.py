"""Validated order-preview data models for Twiggy Genie."""

import json

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping


@dataclass(frozen=True)
class PreviewItem:
    """An immutable item in an order preview."""

    dish_id: str
    name: str
    veg_type: str
    allergens: tuple[str, ...]
    quantity: int
    unit_price: Decimal
    line_total: Decimal


@dataclass(frozen=True)
class OrderPreview:
    """An immutable snapshot of a backend-generated order preview."""

    confirmation_id: str
    cart_id: str
    cart_version: int

    restaurant_id: str
    restaurant_name: str

    items: tuple[PreviewItem, ...]
    item_count: int

    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal
    currency: str

    distance_km: Decimal
    estimated_delivery_minutes: int
    delivery_address: str

    confirmation_expires_at: datetime

    requires_additional_confirmation: bool
    additional_confirmation_message: str | None

    def is_expired(self, now: datetime | None = None) -> bool:
        """Check whether the backend confirmation has expired."""

        current_time = now or datetime.now(timezone.utc)

        if current_time.tzinfo is None:
            raise ValueError("The current time must be timezone-aware.")

        return current_time >= self.confirmation_expires_at


def _require_text(data: Mapping, field: str) -> str:
    """Read a required non-empty string."""

    value = data.get(field)

    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Invalid or missing field: {field}")

    return value.strip()


def _require_int(
    data: Mapping,
    field: str,
    minimum: int = 0,
) -> int:
    """Read a required integer."""

    value = data.get(field)

    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"Invalid integer field: {field}")

    if value < minimum:
        raise ValueError(f"{field} must be at least {minimum}.")

    return value


def _require_decimal(
    data: Mapping,
    field: str,
    minimum: Decimal = Decimal("0"),
) -> Decimal:
    """Read a numeric value without losing monetary precision."""

    value = data.get(field)

    if isinstance(value, bool) or not isinstance(
        value, (str, int, float, Decimal)
    ):
        raise ValueError(f"Invalid numeric field: {field}")

    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Invalid decimal value: {field}") from None

    if not result.is_finite() or result < minimum:
        raise ValueError(f"Invalid value for {field}: {value}")

    return result


def parse_order_preview(
    content: str | Mapping[str, Any],
) -> OrderPreview:
    """
    Parse and validate the JSON response from preview_order.

    The backend remains the authority for order prices,
    confirmation IDs, expiry and additional approval requirements.
    """

    # MCP currently returns the preview as JSON text.
    if isinstance(content, str):
        try:
            data = json.loads(content)
        except json.JSONDecodeError as exc:
            raise ValueError(
                "The order preview is not valid JSON."
            ) from exc

    elif isinstance(content, Mapping):
        data = content

    else:
        raise ValueError(
            "The order preview must be a JSON string or mapping."
        )

    if not isinstance(data, Mapping):
        raise ValueError("The order preview must be a JSON object.")

    # Parse the individual order items.
    raw_items = data.get("items")

    if not isinstance(raw_items, list) or not raw_items:
        raise ValueError("The order preview must contain at least one item.")

    items = []

    for index, raw_item in enumerate(raw_items):
        if not isinstance(raw_item, Mapping):
            raise ValueError(f"Invalid order item at index {index}.")

        allergens = raw_item.get("allergens")

        if not isinstance(allergens, list) or not all(
            isinstance(value, str) for value in allergens
        ):
            raise ValueError(
                f"Invalid allergens in order item {index}."
            )

        items.append(
            PreviewItem(
                dish_id=_require_text(raw_item, "dish_id"),
                name=_require_text(raw_item, "name"),
                veg_type=_require_text(raw_item, "veg_type"),
                allergens=tuple(allergens),
                quantity=_require_int(raw_item, "quantity", minimum=1),
                unit_price=_require_decimal(raw_item, "unit_price"),
                line_total=_require_decimal(raw_item, "line_total"),
            )
        )

    # Parse confirmation expiry.
    expiry_text = _require_text(data, "confirmation_expires_at")

    try:
        expiry = datetime.fromisoformat(
            expiry_text.replace("Z", "+00:00")
        )
    except ValueError as exc:
        raise ValueError(
            "Invalid confirmation expiry timestamp."
        ) from exc

    if expiry.tzinfo is None:
        raise ValueError(
            "Confirmation expiry must include a timezone."
        )

    # Parse high-value confirmation requirement.
    additional_confirmation = data.get(
        "requires_additional_confirmation"
    )

    if not isinstance(additional_confirmation, bool):
        raise ValueError(
            "Invalid additional confirmation requirement."
        )

    total_amount = _require_decimal(data, "total_amount")

    # Independently enforce the known high-value threshold.
    if (
        total_amount > Decimal("2000")
        and not additional_confirmation
    ):
        raise ValueError(
            "High-value order is missing its additional "
            "confirmation requirement."
        )

    additional_message = data.get(
        "additional_confirmation_message"
    )

    if additional_message is not None and not isinstance(
        additional_message, str
    ):
        raise ValueError(
            "Invalid additional confirmation message."
        )

    # Construct the immutable preview.
    return OrderPreview(
        confirmation_id=_require_text(data, "confirmation_id"),
        cart_id=_require_text(data, "cart_id"),
        cart_version=_require_int(data, "cart_version"),

        restaurant_id=_require_text(data, "restaurant_id"),
        restaurant_name=_require_text(data, "restaurant_name"),

        items=tuple(items),
        item_count=_require_int(data, "item_count", minimum=1),

        subtotal=_require_decimal(data, "subtotal"),
        delivery_fee=_require_decimal(data, "delivery_fee"),
        total_amount=total_amount,
        currency=_require_text(data, "currency"),

        distance_km=_require_decimal(data, "distance_km"),
        estimated_delivery_minutes=_require_int(
            data,
            "estimated_delivery_minutes",
            minimum=1,
        ),
        delivery_address=_require_text(data, "delivery_address"),

        confirmation_expires_at=expiry,

        requires_additional_confirmation=additional_confirmation,
        additional_confirmation_message=additional_message,
    )