"""Request and response schemas for Twiggy Genie cart operations."""
from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AddCartItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dish_id: str = Field(min_length=1, max_length=8)
    quantity: int = Field(default=1, ge=1, le=99)


class UpdateCartItemRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # PATCH sets the line quantity to this exact value; it does not increment it.
    quantity: int = Field(ge=1, le=99)


class CartItemResponse(BaseModel):
    dish_id: str
    name: str
    veg_type: str
    allergens: list[str]
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class CartResponse(BaseModel):
    cart_id: UUID
    restaurant_id: str | None
    restaurant_name: str | None
    version: int
    items: list[CartItemResponse]
    item_count: int
    subtotal: Decimal
    currency: str = "INR"
