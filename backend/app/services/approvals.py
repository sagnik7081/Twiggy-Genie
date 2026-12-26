"""Persistent order approval services for Twiggy Genie."""

from __future__ import annotations

import hashlib
import json

from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    Conversation,
    OrderApproval,
    OrderConfirmation,
    User,
)
from app.schemas.orders import OrderApprovalResponse


HIGH_VALUE_THRESHOLD = Decimal("2000.00")


def _preview_snapshot(
    confirmation: OrderConfirmation,
) -> dict:
    """Build the exact user-visible preview from the trusted backend record."""

    source = confirmation.cart_snapshot or {}

    required_fields = {
        "restaurant_id",
        "restaurant_name",
        "items",
        "item_count",
        "subtotal",
        "delivery_fee",
        "total_amount",
        "distance_km",
        "estimated_delivery_minutes",
        "delivery_address",
    }

    missing = required_fields - source.keys()

    if missing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order confirmation is missing fields: {sorted(missing)}",
        )

    if not isinstance(source["items"], list) or not source["items"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order confirmation contains invalid items.",
        )

    total = Decimal(confirmation.total_amount)
    requires_extra = total > HIGH_VALUE_THRESHOLD

    if source.get("requires_additional_confirmation") != requires_extra:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order confirmation has an inconsistent approval requirement.",
        )

    additional_message = (
        "This order exceeds ₹2,000. A separate explicit confirmation "
        "is required before placement."
        if requires_extra
        else None
    )

    return {
        "confirmation_id": str(confirmation.id),
        "cart_id": str(confirmation.cart_id),
        "cart_version": confirmation.cart_version,
        "restaurant_id": source["restaurant_id"],
        "restaurant_name": source["restaurant_name"],
        "items": deepcopy(source["items"]),
        "item_count": source["item_count"],
        "subtotal": str(source["subtotal"]),
        "delivery_fee": str(source["delivery_fee"]),
        "total_amount": str(total),
        "currency": "INR",
        "distance_km": source["distance_km"],
        "estimated_delivery_minutes": source[
            "estimated_delivery_minutes"
        ],
        "delivery_address": source["delivery_address"],
        "confirmation_expires_at": (
            confirmation.expires_at.isoformat()
        ),
        "requires_additional_confirmation": requires_extra,
        "additional_confirmation_message": additional_message,
    }


def _snapshot_digest(snapshot: dict) -> str:
    """Calculate the SHA-256 digest of a canonical preview snapshot."""

    canonical = json.dumps(
        snapshot,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _lock_confirmation(
    db: Session,
    user: User,
    confirmation_id: UUID,
) -> OrderConfirmation:
    """Lock a confirmation belonging to the authenticated user."""

    confirmation = db.scalar(
        select(OrderConfirmation)
        .where(
            OrderConfirmation.id == confirmation_id,
            OrderConfirmation.user_id == user.id,
        )
        .with_for_update()
    )

    if confirmation is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order confirmation was not found.",
        )

    now = datetime.now(timezone.utc)

    if confirmation.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This order confirmation has already been used.",
        )

    if confirmation.expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Order confirmation has expired. Preview again.",
        )

    return confirmation


def _approval_response(
    approval: OrderApproval,
) -> OrderApprovalResponse:
    """Convert a database approval record into its API response."""

    preview = approval.preview_snapshot

    return OrderApprovalResponse(
        approval_id=approval.id,
        confirmation_id=approval.confirmation_id,
        conversation_id=approval.conversation_id,
        status=approval.status,
        preview_snapshot=deepcopy(preview),
        requires_additional_confirmation=(
            preview["requires_additional_confirmation"]
        ),
        expires_at=datetime.fromisoformat(
            preview["confirmation_expires_at"]
        ),
        primary_approved_at=approval.primary_approved_at,
        additional_approved_at=approval.additional_approved_at,
        rejected_at=approval.rejected_at,
        placed_at=approval.placed_at,
        order_id=approval.order_id,
    )


def _validate_approval(
    approval: OrderApproval,
    confirmation: OrderConfirmation,
) -> None:
    """Check snapshot integrity and ensure it still matches the backend."""

    stored_snapshot = approval.preview_snapshot

    if not isinstance(stored_snapshot, dict):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approval preview snapshot is invalid.",
        )

    if _snapshot_digest(stored_snapshot) != approval.preview_sha256:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approval preview integrity verification failed.",
        )

    current_snapshot = _preview_snapshot(confirmation)

    if stored_snapshot != current_snapshot:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Approval no longer matches the backend order preview.",
        )


def create_order_approval(
    db: Session,
    user: User,
    confirmation_id: UUID,
    conversation_id: UUID,
) -> OrderApprovalResponse:
    """
    Create a persistent approval record from an existing backend preview.

    A conversation is created automatically if the supplied UUID does not
    already exist. Existing conversations must belong to this user.
    """

    try:
        confirmation = _lock_confirmation(
            db,
            user,
            confirmation_id,
        )

        conversation = db.scalar(
            select(Conversation)
            .where(Conversation.id == conversation_id)
            .with_for_update()
        )

        if conversation is not None and conversation.user_id != user.id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation was not found.",
            )

        if conversation is None:
            conversation = Conversation(
                id=conversation_id,
                user_id=user.id,
                title="Twiggy Genie order",
            )
            db.add(conversation)
            db.flush()

        snapshot = _preview_snapshot(confirmation)
        digest = _snapshot_digest(snapshot)

        # One confirmation can have only one approval record.
        existing = db.scalar(
            select(OrderApproval)
            .where(OrderApproval.confirmation_id == confirmation.id)
            .with_for_update()
        )

        if existing is not None:
            if (
                existing.user_id != user.id
                or existing.conversation_id != conversation_id
                or existing.preview_sha256 != digest
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="An approval record already exists for this confirmation.",
                )

            db.commit()
            return _approval_response(existing)

        approval = OrderApproval(
            user_id=user.id,
            conversation_id=conversation.id,
            confirmation_id=confirmation.id,
            preview_snapshot=snapshot,
            preview_sha256=digest,
            status="pending_primary_approval",
        )

        db.add(approval)
        db.commit()
        db.refresh(approval)

        return _approval_response(approval)

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


def _load_user_approval(
    db: Session,
    user: User,
    approval_id: UUID,
) -> tuple[OrderApproval, OrderConfirmation]:
    """Load and lock an approval and its corresponding backend confirmation."""

    # Read the approval first to identify its confirmation.
    initial = db.scalar(
        select(OrderApproval).where(
            OrderApproval.id == approval_id,
            OrderApproval.user_id == user.id,
        )
    )

    if initial is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order approval was not found.",
        )

    # Keep confirmation locking consistent with order placement.
    confirmation = _lock_confirmation(
        db,
        user,
        initial.confirmation_id,
    )

    approval = db.scalar(
        select(OrderApproval)
        .where(
            OrderApproval.id == approval_id,
            OrderApproval.user_id == user.id,
            OrderApproval.confirmation_id == confirmation.id,
        )
        .with_for_update()
    )

    if approval is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Order approval was not found.",
        )

    _validate_approval(approval, confirmation)

    return approval, confirmation


def record_primary_approval(
    db: Session,
    user: User,
    approval_id: UUID,
    approved: bool,
) -> OrderApprovalResponse:
    """Record the first explicit approval or rejection."""

    try:
        approval, _confirmation = _load_user_approval(
            db,
            user,
            approval_id,
        )

        if approval.status != "pending_primary_approval":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This order is not awaiting primary approval.",
            )

        now = datetime.now(timezone.utc)

        if not approved:
            approval.status = "rejected"
            approval.rejected_at = now
        else:
            approval.primary_approved_at = now

            if approval.preview_snapshot[
                "requires_additional_confirmation"
            ]:
                approval.status = "awaiting_additional_approval"
            else:
                approval.status = "ready_to_place"

        db.commit()
        db.refresh(approval)

        return _approval_response(approval)

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


def record_additional_approval(
    db: Session,
    user: User,
    approval_id: UUID,
    approved: bool,
) -> OrderApprovalResponse:
    """Record the separate approval required for a high-value order."""

    try:
        approval, _confirmation = _load_user_approval(
            db,
            user,
            approval_id,
        )

        if approval.status != "awaiting_additional_approval":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This order is not awaiting additional approval.",
            )

        if not approval.preview_snapshot[
            "requires_additional_confirmation"
        ]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Additional approval is not required for this order.",
            )

        if approval.primary_approved_at is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Primary approval is missing.",
            )

        now = datetime.now(timezone.utc)

        if not approved:
            approval.status = "rejected"
            approval.rejected_at = now
        else:
            approval.additional_approved_at = now
            approval.status = "ready_to_place"

        db.commit()
        db.refresh(approval)

        return _approval_response(approval)

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise