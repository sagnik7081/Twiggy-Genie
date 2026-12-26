"""Order preview creation and secure confirmation persistence.

This module deliberately does not place an order. The confirmation ID created
here is consumed later by the place-order service after explicit user approval.
"""
from __future__ import annotations

import hashlib
import json

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import os
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload, selectinload

from app.db.models import (
    Cart, CartItem, Dish, FoodOrder, OrderApproval, OrderConfirmation, OrderItem,
    OrderStatusHistory, Restaurant, User,
)
from app.schemas.orders import (
    OrderCancelResponse, OrderItemResponse, OrderListResponse, OrderPreviewItem, OrderPreviewResponse,
    OrderResponse, OrderStatusHistoryResponse, PlaceOrderRequest,
)


from app.services.delivery import delivery_eta_minutes, haversine_km
from app.services.dietary import dish_ineligibility_reasons


CONFIRMATION_TTL_MINUTES = 5
HIGH_VALUE_THRESHOLD = Decimal("2000.00")
DELIVERY_FEE = Decimal("0.00")
CENT = Decimal("0.01")


def _money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def _locked_user_cart(db: Session, user: User) -> Cart:
    """Lock only the authenticated user's cart row to serialize preview/mutations."""
    cart = db.scalar(
        select(Cart).where(Cart.user_id == user.id).with_for_update()
    )
    if cart is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No cart exists for this user. Add an item before previewing an order.",
        )
    return cart


def _delivery_location(db: Session, user: User) -> tuple[float, float, str]:
    """Resolve coordinates and an honest address label for registered/eval users."""
    if user.delivery_lat is not None and user.delivery_lng is not None:
        lat, lng = float(user.delivery_lat), float(user.delivery_lng)
    else:
        lat, lng = db.execute(
            select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(
                Restaurant.city == user.city
            )
        ).one()
        if lat is None or lng is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"No delivery coordinates are available for city: {user.city}",
            )
        lat, lng = float(lat), float(lng)

    address = (user.delivery_address or "").strip()
    if not address:
        # Evaluation tokens contain a city, not a street address. Do not fabricate one.
        address = f"City-centre delivery estimate for {user.city} (no street address supplied)"
    return lat, lng, address


def preview_order(db: Session, user: User) -> OrderPreviewResponse:
    """Validate the live cart and issue a short-lived, single-use confirmation ID."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=CONFIRMATION_TTL_MINUTES)

    try:
        cart = _locked_user_cart(db, user)
        if not cart.restaurant_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Your cart is empty. Add an item before previewing an order.",
            )

        # Lock cart lines too, and load dishes for authoritative revalidation.
        cart_items = db.scalars(
            select(CartItem)
            .where(CartItem.cart_id == cart.id)
            .order_by(CartItem.dish_id)
            .with_for_update()
        ).all()
        if not cart_items:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Your cart is empty. Add an item before previewing an order.",
            )
        # Fetch dishes separately: combining joined eager loading with FOR UPDATE
        # can cause PostgreSQL to reject locks on the nullable side of an outer join.
        dish_ids = [item.dish_id for item in cart_items]
        dishes_by_id = {
            dish.id: dish
            for dish in db.scalars(select(Dish).where(Dish.id.in_(dish_ids))).all()
        }

        restaurant = db.get(Restaurant, cart.restaurant_id)
        if restaurant is None:
            raise HTTPException(status_code=404, detail="Cart restaurant was not found")
        if restaurant.city != user.city:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="The cart restaurant is not in the user's delivery city",
            )
        if not restaurant.is_open:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This restaurant is closed and cannot accept orders",
            )

        # Revalidate all lines against the current profile and catalog. Refresh
        # price/name snapshots before generating a confirmation for the user.
        subtotal = Decimal("0.00")
        item_count = 0
        max_prep_minutes = 0
        price_or_name_changed = False
        response_items: list[OrderPreviewItem] = []
        snapshot_items: list[dict[str, Any]] = []

        for item in cart_items:
            dish = dishes_by_id.get(item.dish_id)
            if dish is None or dish.restaurant_id != restaurant.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Cart item {item.dish_id} no longer belongs to the selected restaurant",
                )

            reasons = dish_ineligibility_reasons(dish, user)
            if reasons:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail={
                        "message": "The cart contains a dish that no longer satisfies the user's dietary profile",
                        "dish_id": dish.id,
                        "ineligibility_reasons": reasons,
                    },
                )

            current_price = _money(Decimal(dish.price))
            if Decimal(item.unit_price) != current_price or item.dish_name_snapshot != dish.name:
                item.unit_price = current_price
                item.dish_name_snapshot = dish.name
                price_or_name_changed = True

            unit_price = _money(Decimal(item.unit_price))
            line_total = _money(unit_price * item.quantity)
            subtotal += line_total
            item_count += item.quantity
            max_prep_minutes = max(max_prep_minutes, int(dish.prep_minutes))

            item_response = OrderPreviewItem(
                dish_id=dish.id,
                name=dish.name,
                veg_type=dish.veg_type,
                allergens=list(dish.allergens or []),
                quantity=item.quantity,
                unit_price=unit_price,
                line_total=line_total,
            )
            response_items.append(item_response)
            snapshot_items.append(
                {
                    "dish_id": dish.id,
                    "name": dish.name,
                    "veg_type": dish.veg_type,
                    "allergens": list(dish.allergens or []),
                    "quantity": item.quantity,
                    "unit_price": str(unit_price),
                    "line_total": str(line_total),
                }
            )

        if price_or_name_changed:
            # A repriced cart is a new cart version. The confirmation is bound
            # to this post-repricing version, not the stale one.
            cart.version += 1
            db.flush()

        subtotal = _money(subtotal)
        delivery_fee = _money(DELIVERY_FEE)
        total_amount = _money(subtotal + delivery_fee)

        user_lat, user_lng, delivery_address = _delivery_location(db, user)
        distance_km = haversine_km(
            float(restaurant.lat), float(restaurant.lng), user_lat, user_lng
        )
        # Multiple dishes are prepared for one order; use the longest item prep
        # time as a conservative parallel-preparation estimate.
        eta_minutes = delivery_eta_minutes(max_prep_minutes, distance_km)

        requires_additional_confirmation = total_amount > HIGH_VALUE_THRESHOLD
        additional_message = (
            "This order exceeds ₹2,000. Genie must ask the user for an additional explicit confirmation before placing it."
            if requires_additional_confirmation
            else None
        )

        cart_snapshot: dict[str, Any] = {
            "cart_id": str(cart.id),
            "cart_version": cart.version,
            "restaurant_id": restaurant.id,
            "restaurant_name": restaurant.name,
            "items": snapshot_items,
            "item_count": item_count,
            "subtotal": str(subtotal),
            "delivery_fee": str(delivery_fee),
            "total_amount": str(total_amount),
            "currency": "INR",
            "distance_km": round(distance_km, 2),
            "estimated_delivery_minutes": eta_minutes,
            "delivery_address": delivery_address,
            "delivery_lat": user_lat,
            "delivery_lng": user_lng,
            "requires_additional_confirmation": requires_additional_confirmation,
            "high_value_threshold": str(HIGH_VALUE_THRESHOLD),
            "prepared_at": now.isoformat(),
        }

        # A new preview supersedes any earlier unused preview for this cart.
        db.execute(
            update(OrderConfirmation)
            .where(
                OrderConfirmation.user_id == user.id,
                OrderConfirmation.cart_id == cart.id,
                OrderConfirmation.used_at.is_(None),
                OrderConfirmation.expires_at > now,
            )
            .values(expires_at=now)
        )

        confirmation = OrderConfirmation(
            user_id=user.id,
            cart_id=cart.id,
            cart_version=cart.version,
            cart_snapshot=cart_snapshot,
            total_amount=total_amount,
            expires_at=expires_at,
            used_at=None,
        )
        db.add(confirmation)
        db.commit()
        db.refresh(confirmation)

        return OrderPreviewResponse(
            confirmation_id=confirmation.id,
            cart_id=cart.id,
            cart_version=cart.version,
            restaurant_id=restaurant.id,
            restaurant_name=restaurant.name,
            items=response_items,
            item_count=item_count,
            subtotal=subtotal,
            delivery_fee=delivery_fee,
            total_amount=total_amount,
            currency="INR",
            distance_km=round(distance_km, 2),
            estimated_delivery_minutes=eta_minutes,
            delivery_address=delivery_address,
            confirmation_expires_at=expires_at,
            requires_additional_confirmation=requires_additional_confirmation,
            additional_confirmation_message=additional_message,
        )
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


# ---------------------------------------------------------------------------
# M2.4: placement, tracking simulator and cancellation
# ---------------------------------------------------------------------------

# A tracking request advances every stage whose simulation interval has elapsed.
# Set ORDER_SIMULATOR_STEP_SECONDS=2 in the local .env for a faster walkthrough.
ORDER_SIMULATOR_STEP_SECONDS = max(1, int(os.getenv("ORDER_SIMULATOR_STEP_SECONDS", "10")))
ORDER_STATUS_TRANSITIONS: dict[str, str] = {
    "PLACED": "ACCEPTED",
    "ACCEPTED": "PREPARING",
    "PREPARING": "OUT_FOR_DELIVERY",
    "OUT_FOR_DELIVERY": "DELIVERED",
}
ORDER_STATUS_NOTES: dict[str, str] = {
    "PLACED": "Order placed; awaiting restaurant acceptance.",
    "ACCEPTED": "Restaurant accepted the order.",
    "PREPARING": "The restaurant is preparing your food.",
    "OUT_FOR_DELIVERY": "Your order is out for delivery.",
    "DELIVERED": "Your order has been delivered.",
    "CANCELLED": "The order was cancelled by the customer.",
}


def _load_order(db: Session, user: User, order_id: UUID) -> FoodOrder | None:
    return db.scalar(
        select(FoodOrder)
        .where(FoodOrder.id == order_id, FoodOrder.user_id == user.id)
        .options(
            joinedload(FoodOrder.restaurant),
            selectinload(FoodOrder.items),
            selectinload(FoodOrder.status_history),
        )
    )


def _order_response(order: FoodOrder) -> OrderResponse:
    items = [
        OrderItemResponse(
            dish_id=item.dish_id,
            name=item.dish_name_snapshot,
            veg_type=item.veg_type_snapshot,
            allergens=list(item.allergens_snapshot or []),
            quantity=item.quantity,
            unit_price=Decimal(item.unit_price),
            line_total=_money(Decimal(item.unit_price) * item.quantity),
        )
        for item in sorted(order.items, key=lambda row: row.dish_id)
    ]
    history = [
        OrderStatusHistoryResponse(
            status=event.status,
            note=event.note,
            created_at=event.created_at,
        )
        for event in sorted(order.status_history, key=lambda row: row.created_at)
    ]
    return OrderResponse(
        order_id=order.id,
        confirmation_id=order.confirmation_id,
        status=order.status,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant.name,
        items=items,
        item_count=sum(item.quantity for item in order.items),
        subtotal=Decimal(order.subtotal),
        delivery_fee=Decimal(order.delivery_fee),
        total_amount=Decimal(order.total_amount),
        currency="INR",
        estimated_delivery_minutes=order.estimated_delivery_minutes,
        delivery_address=order.delivery_address_snapshot,
        created_at=order.created_at,
        updated_at=order.updated_at,
        status_history=history,
    )


def list_orders(
    db: Session,
    user: User,
    limit: int = 20,
    offset: int = 0,
) -> OrderListResponse:
    """
    Return paginated order history for the authenticated user.

    Orders are sorted newest first. Each result includes its items
    and status history. This function does not advance the simulator.
    """

    total = db.scalar(
        select(func.count())
        .select_from(FoodOrder)
        .where(FoodOrder.user_id == user.id)
    ) or 0

    orders = db.scalars(
        select(FoodOrder)
        .where(FoodOrder.user_id == user.id)
        .options(
            joinedload(FoodOrder.restaurant),
            selectinload(FoodOrder.items),
            selectinload(FoodOrder.status_history),
        )
        .order_by(
            FoodOrder.created_at.desc(),
            FoodOrder.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    ).all()

    return OrderListResponse(
        orders=[_order_response(order) for order in orders],
        total=total,
        limit=limit,
        offset=offset,
    )


def _locked_cart_for_user(db: Session, user: User) -> Cart:
    """Lock the cart first, matching preview/cart mutation lock ordering."""
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id).with_for_update())
    if cart is None:
        raise HTTPException(status_code=409, detail="No cart exists for this user")
    return cart


def _validate_preview_snapshot(
    db: Session,
    user: User,
    cart: Cart,
    confirmation: OrderConfirmation,
) -> tuple[Restaurant, list[tuple[CartItem, Dish]], dict[str, Any]]:
    """Rebuild critical cart facts from PostgreSQL and compare to the preview."""
    snapshot = confirmation.cart_snapshot or {}
    if cart.id != confirmation.cart_id:
        raise HTTPException(status_code=409, detail="Confirmation does not belong to the current cart")
    if cart.version != confirmation.cart_version or snapshot.get("cart_version") != cart.version:
        raise HTTPException(
            status_code=409,
            detail="The cart changed after preview. Generate a new order preview.",
        )
    if not cart.restaurant_id or cart.restaurant_id != snapshot.get("restaurant_id"):
        raise HTTPException(status_code=409, detail="The cart no longer matches the order preview")

    cart_items = db.scalars(
        select(CartItem)
        .where(CartItem.cart_id == cart.id)
        .order_by(CartItem.dish_id)
        .with_for_update()
    ).all()
    if not cart_items:
        raise HTTPException(status_code=409, detail="The cart is empty")

    dish_ids = [item.dish_id for item in cart_items]
    dishes = db.scalars(
        select(Dish).where(Dish.id.in_(dish_ids)).order_by(Dish.id).with_for_update()
    ).all()
    dishes_by_id = {dish.id: dish for dish in dishes}

    restaurant = db.scalar(
        select(Restaurant).where(Restaurant.id == cart.restaurant_id).with_for_update()
    )
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Cart restaurant was not found")
    if restaurant.city != user.city:
        raise HTTPException(status_code=409, detail="Restaurant is outside the user's delivery city")
    if not restaurant.is_open:
        raise HTTPException(status_code=409, detail="This restaurant is closed and cannot accept orders")
    if snapshot.get("restaurant_name") != restaurant.name:
        raise HTTPException(status_code=409, detail="Restaurant details changed after preview; preview again")

    preview_items = snapshot.get("items")
    if not isinstance(preview_items, list):
        raise HTTPException(status_code=409, detail="Confirmation snapshot is invalid")

    rebuilt_items: list[dict[str, Any]] = []
    validated_lines: list[tuple[CartItem, Dish]] = []
    subtotal = Decimal("0.00")
    for item in cart_items:
        dish = dishes_by_id.get(item.dish_id)
        if dish is None or dish.restaurant_id != restaurant.id:
            raise HTTPException(status_code=409, detail=f"Dish {item.dish_id} is no longer available")
        reasons = dish_ineligibility_reasons(dish, user)
        if reasons:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": "The order contains a dish that no longer satisfies the user's dietary profile",
                    "dish_id": dish.id,
                    "ineligibility_reasons": reasons,
                },
            )

        current_price = _money(Decimal(dish.price))
        saved_price = _money(Decimal(item.unit_price))
        if current_price != saved_price or item.dish_name_snapshot != dish.name:
            raise HTTPException(
                status_code=409,
                detail=f"Dish {dish.id} details or price changed after preview. Generate a new preview.",
            )
        line_total = _money(current_price * item.quantity)
        subtotal += line_total
        rebuilt_items.append(
            {
                "dish_id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "allergens": list(dish.allergens or []),
                "quantity": item.quantity,
                "unit_price": str(current_price),
                "line_total": str(line_total),
            }
        )
        validated_lines.append((item, dish))

    # Dict/list equality provides a second defence if a cart row was changed
    # outside the application without correctly incrementing carts.version.
    if rebuilt_items != preview_items:
        raise HTTPException(
            status_code=409,
            detail="The cart contents no longer match the confirmed preview. Preview again.",
        )

    subtotal = _money(subtotal)
    try:
        snap_subtotal = _money(Decimal(str(snapshot["subtotal"])))
        snap_delivery_fee = _money(Decimal(str(snapshot["delivery_fee"])))
        snap_total = _money(Decimal(str(snapshot["total_amount"])))
    except (KeyError, ValueError, TypeError):
        raise HTTPException(status_code=409, detail="Confirmation totals are invalid") from None

    if subtotal != snap_subtotal or snap_total != _money(snap_subtotal + snap_delivery_fee):
        raise HTTPException(status_code=409, detail="Confirmed totals no longer match the cart")
    if _money(Decimal(confirmation.total_amount)) != snap_total:
        raise HTTPException(status_code=409, detail="Confirmation amount does not match its snapshot")
    if int(snapshot.get("item_count", -1)) != sum(item.quantity for item in cart_items):
        raise HTTPException(status_code=409, detail="Confirmed item count does not match the cart")
    return restaurant, validated_lines, snapshot


def _approval_snapshot_digest(snapshot: dict[str, Any]) -> str:
    """Calculate the canonical SHA-256 digest of an approval preview."""

    canonical = json.dumps(
        snapshot,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )

    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _expected_approval_snapshot(
    confirmation: OrderConfirmation,
) -> dict[str, Any]:
    """Reconstruct the exact preview snapshot from the backend confirmation."""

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
            status_code=409,
            detail=f"Confirmation snapshot is missing fields: {sorted(missing)}",
        )

    total_amount = _money(Decimal(confirmation.total_amount))
    requires_extra = total_amount > HIGH_VALUE_THRESHOLD

    if source.get("requires_additional_confirmation") is not requires_extra:
        raise HTTPException(
            status_code=409,
            detail="Confirmation approval requirement is inconsistent.",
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
        "items": source["items"],
        "item_count": source["item_count"],
        "subtotal": str(source["subtotal"]),
        "delivery_fee": str(source["delivery_fee"]),
        "total_amount": str(total_amount),
        "currency": "INR",
        "distance_km": source["distance_km"],
        "estimated_delivery_minutes": source[
            "estimated_delivery_minutes"
        ],
        "delivery_address": source["delivery_address"],
        "confirmation_expires_at": confirmation.expires_at.isoformat(),
        "requires_additional_confirmation": requires_extra,
        "additional_confirmation_message": additional_message,
    }


def _validate_persistent_approval(
    approval: OrderApproval,
    confirmation: OrderConfirmation,
    payload: PlaceOrderRequest,
) -> None:
    """Require a valid, complete and untampered approval before placement."""

    if approval.status != "ready_to_place":
        raise HTTPException(
            status_code=409,
            detail={
                "code": "approval_required",
                "message": "The order has not received all required approvals.",
            },
        )

    if approval.order_id is not None or approval.placed_at is not None:
        raise HTTPException(
            status_code=409,
            detail="This approval has already been used for an order.",
        )

    if approval.primary_approved_at is None:
        raise HTTPException(
            status_code=409,
            detail="Primary user approval is missing.",
        )

    expected_snapshot = _expected_approval_snapshot(confirmation)
    stored_snapshot = approval.preview_snapshot or {}

    # Verify both the stored digest and the original backend preview.
    if _approval_snapshot_digest(stored_snapshot) != approval.preview_sha256:
        raise HTTPException(
            status_code=409,
            detail="Order approval integrity verification failed.",
        )

    if stored_snapshot != expected_snapshot:
        raise HTTPException(
            status_code=409,
            detail="Approved preview does not match the backend confirmation.",
        )

    requires_extra = expected_snapshot[
        "requires_additional_confirmation"
    ]

    if requires_extra:
        if approval.additional_approved_at is None:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "additional_approval_required",
                    "message": "Separate additional user approval is required.",
                    "total_amount": str(confirmation.total_amount),
                },
            )

        if approval.additional_approved_at < approval.primary_approved_at:
            raise HTTPException(
                status_code=409,
                detail="Additional approval timestamp is invalid.",
            )

        if not payload.additional_confirmation:
            raise HTTPException(
                status_code=409,
                detail="Additional confirmation must be true.",
            )

    elif payload.additional_confirmation:
        raise HTTPException(
            status_code=409,
            detail="Additional confirmation is not required for this order.",
        )


def place_order(
    db: Session,
    user: User,
    payload: PlaceOrderRequest,
) -> OrderResponse:
    """Atomically verify approval, consume preview and create one order."""

    now = datetime.now(timezone.utc)

    try:
        # Read the approval reference without locking.
        # We need its confirmation ID to preserve the existing
        # lock ordering: cart -> confirmation -> approval.
        approval_reference = db.scalar(
            select(OrderApproval).where(
                OrderApproval.id == payload.approval_id,
                OrderApproval.user_id == user.id,
            )
        )

        if approval_reference is None:
            raise HTTPException(
                status_code=404,
                detail="Order approval was not found for this user.",
            )

        # Lock authenticated user's cart first.
        cart = _locked_cart_for_user(db, user)

        # Lock the backend confirmation belonging to this user and cart.
        confirmation = db.scalar(
            select(OrderConfirmation)
            .where(
                OrderConfirmation.id == approval_reference.confirmation_id,
                OrderConfirmation.user_id == user.id,
                OrderConfirmation.cart_id == cart.id,
            )
            .with_for_update()
        )

        if confirmation is None:
            raise HTTPException(
                status_code=404,
                detail="Order confirmation was not found for this user.",
            )

        if confirmation.used_at is not None:
            raise HTTPException(
                status_code=409,
                detail="This order confirmation has already been used.",
            )

        if confirmation.expires_at <= now:
            raise HTTPException(
                status_code=409,
                detail="Order confirmation has expired. Preview the order again.",
            )

        # Lock and re-read the approval after locking the confirmation.
        approval = db.scalar(
            select(OrderApproval)
            .where(
                OrderApproval.id == payload.approval_id,
                OrderApproval.user_id == user.id,
                OrderApproval.confirmation_id == confirmation.id,
            )
            .with_for_update()
        )

        if approval is None:
            raise HTTPException(
                status_code=404,
                detail="Order approval was not found for this user.",
            )

        # This is the new mandatory backend security gate.
        _validate_persistent_approval(
            approval,
            confirmation,
            payload,
        )

        # Preserve all existing live cart, menu, price and dietary checks.
        restaurant, validated_lines, snapshot = _validate_preview_snapshot(
            db,
            user,
            cart,
            confirmation,
        )

        total_amount = _money(Decimal(confirmation.total_amount))

        required_snapshot_fields = (
            "delivery_address",
            "delivery_lat",
            "delivery_lng",
            "estimated_delivery_minutes",
            "subtotal",
            "delivery_fee",
            "total_amount",
        )

        if any(field not in snapshot for field in required_snapshot_fields):
            raise HTTPException(
                status_code=409,
                detail="Confirmation is missing required delivery or total details.",
            )

        # Create order inside the same transaction.
        order = FoodOrder(
            user_id=user.id,
            restaurant_id=restaurant.id,
            confirmation_id=confirmation.id,
            status="PLACED",
            subtotal=_money(Decimal(str(snapshot["subtotal"]))),
            delivery_fee=_money(Decimal(str(snapshot["delivery_fee"]))),
            total_amount=total_amount,
            estimated_delivery_minutes=int(
                snapshot["estimated_delivery_minutes"]
            ),
            delivery_address_snapshot=str(snapshot["delivery_address"]),
            delivery_lat_snapshot=float(snapshot["delivery_lat"]),
            delivery_lng_snapshot=float(snapshot["delivery_lng"]),
        )

        db.add(order)
        db.flush()

        for cart_item, dish in validated_lines:
            db.add(
                OrderItem(
                    order_id=order.id,
                    dish_id=dish.id,
                    dish_name_snapshot=dish.name,
                    veg_type_snapshot=dish.veg_type,
                    allergens_snapshot=list(dish.allergens or []),
                    quantity=cart_item.quantity,
                    unit_price=_money(Decimal(dish.price)),
                )
            )

        db.add(
            OrderStatusHistory(
                order_id=order.id,
                status="PLACED",
                note=ORDER_STATUS_NOTES["PLACED"],
                created_at=now,
            )
        )

        # Consume confirmation and approval atomically.
        confirmation.used_at = now

        approval.status = "placed"
        approval.placed_at = now
        approval.order_id = order.id

        # Consume cart in the same transaction.
        for cart_item, _dish in validated_lines:
            db.delete(cart_item)

        cart.restaurant_id = None
        cart.version += 1

        db.commit()

        loaded = _load_order(db, user, order.id)

        if loaded is None:
            raise HTTPException(
                status_code=500,
                detail="Order was placed but could not be reloaded.",
            )

        return _order_response(loaded)

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise


def _advance_simulated_status(db: Session, order: FoodOrder, now: datetime) -> bool:
    """Advance all lifecycle stages whose configured time interval has elapsed."""
    if order.status in {"DELIVERED", "CANCELLED"}:
        return False

    events = db.scalars(
        select(OrderStatusHistory)
        .where(OrderStatusHistory.order_id == order.id)
        .order_by(OrderStatusHistory.created_at)
        .with_for_update()
    ).all()
    if not events:
        # Defensive repair for old rows; normal placement always creates PLACED history.
        initial = OrderStatusHistory(
            order_id=order.id,
            status=order.status,
            note="Order lifecycle initialized by simulator.",
            created_at=order.created_at,
        )
        db.add(initial)
        db.flush()
        events = [initial]

    latest = events[-1]
    changed = False
    while order.status in ORDER_STATUS_TRANSITIONS:
        # DB timestamps are timezone-aware because the model uses timestamptz.
        elapsed = (now - latest.created_at).total_seconds()
        if elapsed < ORDER_SIMULATOR_STEP_SECONDS:
            break
        next_status = ORDER_STATUS_TRANSITIONS[order.status]
        transition_time = latest.created_at + timedelta(seconds=ORDER_SIMULATOR_STEP_SECONDS)
        event = OrderStatusHistory(
            order_id=order.id,
            status=next_status,
            note=ORDER_STATUS_NOTES[next_status],
            created_at=transition_time,
        )
        db.add(event)
        events.append(event)
        order.status = next_status
        latest = event
        changed = True
    return changed


def track_order(db: Session, user: User, order_id: UUID) -> OrderResponse:
    """Track only the authenticated user's order and advance its simulated lifecycle."""
    try:
        order = db.scalar(
            select(FoodOrder)
            .where(FoodOrder.id == order_id, FoodOrder.user_id == user.id)
            .with_for_update()
        )
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")
        _advance_simulated_status(db, order, datetime.now(timezone.utc))
        db.commit()
        loaded = _load_order(db, user, order_id)
        if loaded is None:
            raise HTTPException(status_code=404, detail="Order not found")
        return _order_response(loaded)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


def cancel_order(db: Session, user: User, order_id: UUID) -> OrderCancelResponse:
    """Cancel only before food preparation has started."""
    now = datetime.now(timezone.utc)
    try:
        order = db.scalar(
            select(FoodOrder)
            .where(FoodOrder.id == order_id, FoodOrder.user_id == user.id)
            .with_for_update()
        )
        if order is None:
            raise HTTPException(status_code=404, detail="Order not found")

        # Apply elapsed simulator transitions before deciding whether cancellation is allowed.
        _advance_simulated_status(db, order, now)
        if order.status not in {"PLACED", "ACCEPTED"}:
            # Persist any time-based simulator transitions even though cancellation
            # itself is refused. This keeps the returned conflict consistent with DB state.
            db.commit()
            raise HTTPException(
                status_code=409,
                detail=f"Order cannot be cancelled after it reaches {order.status}",
            )

        order.status = "CANCELLED"
        db.add(
            OrderStatusHistory(
                order_id=order.id,
                status="CANCELLED",
                note=ORDER_STATUS_NOTES["CANCELLED"],
                created_at=now,
            )
        )
        db.commit()
        loaded = _load_order(db, user, order_id)
        if loaded is None:
            raise HTTPException(status_code=404, detail="Order not found")
        return _order_response(loaded)
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
