"""Authenticated cart endpoints."""
from fastapi import APIRouter, status

from app.api.dependencies import CurrentUser, DbSession
from app.schemas.cart import (
    AddCartItemRequest,
    CartResponse,
    UpdateCartItemRequest,
)
from app.services.cart import (
    add_item,
    build_cart_response,
    remove_item,
    update_item_quantity,
)

router = APIRouter()


@router.get("", response_model=CartResponse, summary="View My Cart")
def view_cart(user: CurrentUser, db: DbSession) -> CartResponse:
    """Return the authenticated user's cart, never another user's cart."""
    return build_cart_response(db, user)


@router.post(
    "/items",
    response_model=CartResponse,
    status_code=status.HTTP_200_OK,
    summary="Add Item to Cart",
)
def add_cart_item(
    payload: AddCartItemRequest,
    user: CurrentUser,
    db: DbSession,
) -> CartResponse:
    """Add the requested quantity; repeated POSTs increment the cart line."""
    return add_item(db, user, payload.dish_id, payload.quantity)


@router.patch(
    "/items/{dish_id}",
    response_model=CartResponse,
    summary="Set Cart Item Quantity",
)
def set_cart_item_quantity(
    dish_id: str,
    payload: UpdateCartItemRequest,
    user: CurrentUser,
    db: DbSession,
) -> CartResponse:
    """Set a cart line to an exact quantity (not an increment)."""
    return update_item_quantity(db, user, dish_id, payload.quantity)


@router.delete(
    "/items/{dish_id}",
    response_model=CartResponse,
    summary="Remove Item from Cart",
)
def delete_cart_item(
    dish_id: str,
    user: CurrentUser,
    db: DbSession,
) -> CartResponse:
    """Remove a dish from the authenticated user's cart."""
    return remove_item(db, user, dish_id)
