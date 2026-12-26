"""Application-controlled order approval state machine."""

import copy
import hashlib
import json

from datetime import datetime, timezone
from typing import Any

from agent.order_preview import OrderPreview, parse_order_preview


class ApprovalError(ValueError):
    """Raised when an order approval operation is invalid."""


class ApprovalExpiredError(ApprovalError):
    """Raised when the backend order confirmation has expired."""


def _current_time(now: datetime | None = None) -> datetime:
    """Return a timezone-aware UTC timestamp."""

    current = now or datetime.now(timezone.utc)

    if current.tzinfo is None or current.utcoffset() is None:
        raise ApprovalError("Approval timestamps must be timezone-aware.")

    return current.astimezone(timezone.utc)


def _preview_to_dict(preview: OrderPreview) -> dict[str, Any]:
    """Convert the immutable preview into JSON-serializable data."""

    return {
        "confirmation_id": preview.confirmation_id,
        "cart_id": preview.cart_id,
        "cart_version": preview.cart_version,
        "restaurant_id": preview.restaurant_id,
        "restaurant_name": preview.restaurant_name,
        "items": [
            {
                "dish_id": item.dish_id,
                "name": item.name,
                "veg_type": item.veg_type,
                "allergens": list(item.allergens),
                "quantity": item.quantity,
                "unit_price": str(item.unit_price),
                "line_total": str(item.line_total),
            }
            for item in preview.items
        ],
        "item_count": preview.item_count,
        "subtotal": str(preview.subtotal),
        "delivery_fee": str(preview.delivery_fee),
        "total_amount": str(preview.total_amount),
        "currency": preview.currency,
        "distance_km": str(preview.distance_km),
        "estimated_delivery_minutes": (
            preview.estimated_delivery_minutes
        ),
        "delivery_address": preview.delivery_address,
        "confirmation_expires_at": (
            preview.confirmation_expires_at.isoformat()
        ),
        "requires_additional_confirmation": (
            preview.requires_additional_confirmation
        ),
        "additional_confirmation_message": (
            preview.additional_confirmation_message
        ),
    }


def _snapshot_digest(snapshot: dict) -> str:
    """Calculate a SHA-256 digest of the exact preview snapshot."""

    canonical = json.dumps(
        snapshot,
        sort_keys=True,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        canonical.encode("utf-8")
    ).hexdigest()


def create_pending_approval(
    preview: OrderPreview,
    user_id: str,
    thread_id: str,
    now: datetime | None = None,
) -> dict:
    """
    Create a new approval record for one user and conversation.

    The original backend-generated preview is preserved as a snapshot.
    """

    if not isinstance(user_id, str) or not user_id.strip():
        raise ApprovalError("A valid user ID is required.")

    if not isinstance(thread_id, str) or not thread_id.strip():
        raise ApprovalError("A valid conversation ID is required.")

    current = _current_time(now)

    if preview.is_expired(current):
        raise ApprovalExpiredError(
            "The order preview has already expired."
        )

    snapshot = _preview_to_dict(preview)

    return {
        "user_id": user_id,
        "thread_id": thread_id,
        "preview_snapshot": snapshot,
        "preview_sha256": _snapshot_digest(snapshot),
        "status": "pending_primary_approval",
        "primary_approved_at": None,
        "additional_approved_at": None,
        "rejected_at": None,
        "placed_at": None,
        "order_id": None,
        "created_at": current.isoformat(),
    }


def _validate_record(
    record: dict,
    user_id: str,
    thread_id: str,
    now: datetime | None = None,
) -> OrderPreview:
    """Verify ownership, integrity and expiry before every transition."""

    if not isinstance(record, dict):
        raise ApprovalError("Invalid approval record.")

    if record.get("user_id") != user_id:
        raise ApprovalError(
            "This approval belongs to a different user."
        )

    if record.get("thread_id") != thread_id:
        raise ApprovalError(
            "This approval belongs to a different conversation."
        )

    snapshot = record.get("preview_snapshot")

    if not isinstance(snapshot, dict):
        raise ApprovalError("Missing order preview snapshot.")

    expected_digest = _snapshot_digest(snapshot)

    if record.get("preview_sha256") != expected_digest:
        raise ApprovalError(
            "Order preview integrity check failed."
        )

    # Re-validate the stored preview before allowing any transition.
    preview = parse_order_preview(snapshot)

    if preview.is_expired(_current_time(now)):
        raise ApprovalExpiredError(
            "The order confirmation has expired. "
            "Generate a new order preview."
        )

    return preview


def record_primary_approval(
    record: dict,
    user_id: str,
    thread_id: str,
    approved: bool,
    now: datetime | None = None,
) -> dict:
    """
    Record the user's first explicit approval.

    Normal orders become ready for placement.
    High-value orders require a separate additional approval.
    """

    if not isinstance(approved, bool):
        raise ApprovalError("Approval must be an explicit boolean.")

    preview = _validate_record(
        record,
        user_id,
        thread_id,
        now,
    )

    if record.get("status") != "pending_primary_approval":
        raise ApprovalError(
            "The order is not awaiting primary approval."
        )

    updated = copy.deepcopy(record)
    current = _current_time(now)

    if not approved:
        updated["status"] = "rejected"
        updated["rejected_at"] = current.isoformat()
        return updated

    updated["primary_approved_at"] = current.isoformat()

    if preview.requires_additional_confirmation:
        updated["status"] = "awaiting_additional_approval"
    else:
        updated["status"] = "ready_to_place"

    return updated


def record_additional_approval(
    record: dict,
    user_id: str,
    thread_id: str,
    approved: bool,
    now: datetime | None = None,
) -> dict:
    """Record the separate second approval for a high-value order."""

    if not isinstance(approved, bool):
        raise ApprovalError("Approval must be an explicit boolean.")

    preview = _validate_record(
        record,
        user_id,
        thread_id,
        now,
    )

    if record.get("status") != "awaiting_additional_approval":
        raise ApprovalError(
            "The order is not awaiting additional approval."
        )

    if not preview.requires_additional_confirmation:
        raise ApprovalError(
            "Additional approval is not required for this order."
        )

    updated = copy.deepcopy(record)
    current = _current_time(now)

    if not approved:
        updated["status"] = "rejected"
        updated["rejected_at"] = current.isoformat()
        return updated

    updated["additional_approved_at"] = current.isoformat()
    updated["status"] = "ready_to_place"

    return updated


def get_placement_arguments(
    record: dict,
    user_id: str,
    thread_id: str,
    now: datetime | None = None,
) -> dict:
    """
    Return MCP placement arguments only after all required approvals.

    This function does not place the order.
    """

    preview = _validate_record(
        record,
        user_id,
        thread_id,
        now,
    )

    if record.get("status") != "ready_to_place":
        raise ApprovalError(
            "Order placement is blocked until all approvals "
            "are completed."
        )

    if preview.requires_additional_confirmation:
        if not record.get("primary_approved_at"):
            raise ApprovalError("Primary approval is missing.")

        if not record.get("additional_approved_at"):
            raise ApprovalError("Additional approval is missing.")

    return {
        "confirmation_id": preview.confirmation_id,
        "user_confirmed": True,
        "additional_confirmation": (
            preview.requires_additional_confirmation
        ),
    }


def mark_order_placed(
    record: dict,
    user_id: str,
    thread_id: str,
    order_id: str,
    now: datetime | None = None,
) -> dict:
    """Mark placement only after the backend confirms success."""

    _validate_record(
        record,
        user_id,
        thread_id,
        now,
    )

    if record.get("status") != "ready_to_place":
        raise ApprovalError(
            "Order cannot be marked as placed without approval."
        )

    if not isinstance(order_id, str) or not order_id.strip():
        raise ApprovalError("A valid backend order ID is required.")

    updated = copy.deepcopy(record)
    updated["status"] = "placed"
    updated["order_id"] = order_id
    updated["placed_at"] = _current_time(now).isoformat()

    return updated