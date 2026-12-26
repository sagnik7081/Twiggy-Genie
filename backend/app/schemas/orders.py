"""Request and response schemas for order preview and confirmation."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class OrderPreviewItem(BaseModel):
    dish_id: str
    name: str
    veg_type: str
    allergens: list[str]
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class OrderPreviewResponse(BaseModel):
    """Immutable, user-visible summary bound to a short-lived confirmation ID."""

    model_config = ConfigDict(from_attributes=True)

    confirmation_id: UUID
    cart_id: UUID
    cart_version: int
    restaurant_id: str
    restaurant_name: str
    items: list[OrderPreviewItem]
    item_count: int
    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal
    currency: str = "INR"
    distance_km: float
    estimated_delivery_minutes: int
    delivery_address: str
    confirmation_expires_at: datetime
    requires_additional_confirmation: bool
    additional_confirmation_message: str | None = None


class PlaceOrderRequest(BaseModel):
    """Place an order using a verified persistent approval."""

    model_config = ConfigDict(extra="forbid")

    approval_id: UUID

    additional_confirmation: bool = Field(
        default=False,
        description=(
            "Must be true when the order exceeds ₹2,000 "
            "and the user has provided separate additional approval."
        ),
    )


class OrderItemResponse(BaseModel):
    dish_id: str
    name: str
    veg_type: str
    allergens: list[str]
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class OrderStatusHistoryResponse(BaseModel):
    status: str
    note: str | None
    created_at: datetime


class OrderResponse(BaseModel):
    """Order detail returned by placement and tracking operations."""

    order_id: UUID
    confirmation_id: UUID
    status: str
    restaurant_id: str
    restaurant_name: str
    items: list[OrderItemResponse]
    item_count: int
    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal
    currency: str = "INR"
    estimated_delivery_minutes: int
    delivery_address: str
    created_at: datetime
    updated_at: datetime
    status_history: list[OrderStatusHistoryResponse]


class OrderCancelResponse(OrderResponse):
    """Response schema retained as a named type for the cancel endpoint."""


class OrderApprovalCreateRequest(BaseModel):
    """Request to create an approval record for a backend order preview."""

    model_config = ConfigDict(extra="forbid")

    confirmation_id: UUID
    conversation_id: UUID


class OrderApprovalDecisionRequest(BaseModel):
    """Record an explicit user approval or rejection."""

    model_config = ConfigDict(extra="forbid")

    approved: bool


class OrderApprovalResponse(BaseModel):
    """Persistent order approval details returned to the authenticated user."""

    approval_id: UUID
    confirmation_id: UUID
    conversation_id: UUID

    status: str
    preview_snapshot: dict[str, Any]
    requires_additional_confirmation: bool

    expires_at: datetime

    primary_approved_at: datetime | None = None
    additional_approved_at: datetime | None = None
    rejected_at: datetime | None = None
    placed_at: datetime | None = None

    order_id: UUID | None = None


class OrderListResponse(BaseModel):
    """Paginated order history for the authenticated user."""

    orders: list[OrderResponse]
    total: int
    limit: int
    offset: int