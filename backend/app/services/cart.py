"""Transactional cart operations and response construction."""
from __future__ import annotations

from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.db.models import Cart, CartItem, Dish, Restaurant, User
from app.schemas.cart import CartItemResponse, CartResponse
from app.services.dietary import dish_ineligibility_reasons


def _get_or_create_locked_cart(db: Session, user: User) -> Cart:
    """Get the authenticated user's cart while locking it for mutation."""
    cart = db.scalar(
        select(Cart).where(Cart.user_id == user.id).with_for_update()
    )
    if cart is None:
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.flush()
    return cart


def _load_cart(db: Session, user: User) -> Cart | None:
    """Load only this user's cart and the related data needed for its response."""
    return db.scalar(
        select(Cart)
        .where(Cart.user_id == user.id)
        .options(
            joinedload(Cart.restaurant),
            selectinload(Cart.items).joinedload(CartItem.dish),
        )
    )


def build_cart_response(db: Session, user: User) -> CartResponse:
    cart = _load_cart(db, user)
    if cart is None:
        # Normal registration/evaluation flow creates the cart. This fallback
        # keeps GET /api/cart useful for any older user rows as well.
        cart = Cart(user_id=user.id)
        db.add(cart)
        db.commit()
        cart = _load_cart(db, user)

    assert cart is not None
    response_items: list[CartItemResponse] = []
    subtotal = Decimal("0.00")
    item_count = 0

    for item in cart.items:
        dish = item.dish
        unit_price = Decimal(item.unit_price)
        line_total = unit_price * item.quantity
        subtotal += line_total
        item_count += item.quantity
        response_items.append(
            CartItemResponse(
                dish_id=item.dish_id,
                name=item.dish_name_snapshot,
                veg_type=dish.veg_type,
                allergens=list(dish.allergens or []),
                quantity=item.quantity,
                unit_price=unit_price,
                line_total=line_total,
            )
        )

    return CartResponse(
        cart_id=cart.id,
        restaurant_id=cart.restaurant_id,
        restaurant_name=cart.restaurant.name if cart.restaurant else None,
        version=cart.version,
        items=response_items,
        item_count=item_count,
        subtotal=subtotal,
    )


def add_item(db: Session, user: User, dish_id: str, quantity: int) -> CartResponse:
    """Add quantity to a cart line after enforcing server-side restrictions."""
    dish = db.get(Dish, dish_id)
    if dish is None:
        raise HTTPException(status_code=404, detail="Dish not found")

    restaurant = db.get(Restaurant, dish.restaurant_id)
    if restaurant is None:
        # A missing parent should be impossible with the FK, but fail closed.
        raise HTTPException(status_code=404, detail="Restaurant not found")
    if not restaurant.is_open:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This restaurant is closed and cannot accept orders",
        )

    reasons = dish_ineligibility_reasons(dish, user)
    if reasons:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "message": "This dish does not satisfy the user's dietary profile",
                "dish_id": dish.id,
                "ineligibility_reasons": reasons,
            },
        )

    cart = _get_or_create_locked_cart(db, user)
    if cart.restaurant_id is not None and cart.restaurant_id != restaurant.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "A cart can contain items from only one restaurant. "
                "Remove all existing items before choosing another restaurant."
            ),
        )

    existing_item = db.scalar(
        select(CartItem).where(
            CartItem.cart_id == cart.id,
            CartItem.dish_id == dish.id,
        ).with_for_update()
    )
    new_quantity = quantity + (existing_item.quantity if existing_item else 0)
    if new_quantity > 99:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A cart line cannot exceed quantity 99",
        )

    cart.restaurant_id = restaurant.id
    if existing_item:
        existing_item.quantity = new_quantity
        # Apply the current catalogue price to the whole line whenever the
        # customer adds more of this dish.
        existing_item.unit_price = dish.price
        existing_item.dish_name_snapshot = dish.name
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                dish_name_snapshot=dish.name,
                quantity=quantity,
                unit_price=dish.price,
            )
        )
    cart.version += 1

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return build_cart_response(db, user)


def update_item_quantity(
    db: Session, user: User, dish_id: str, quantity: int
) -> CartResponse:
    """Set an existing cart line to an exact quantity."""
    cart = _get_or_create_locked_cart(db, user)
    item = db.scalar(
        select(CartItem)
        .where(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id)
        .with_for_update()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Dish is not present in this cart")

    # Revalidate against the current profile and restaurant state even when
    # changing quantity. Profile or restaurant state may have changed since add.
    dish = db.get(Dish, dish_id)
    restaurant = db.get(Restaurant, dish.restaurant_id) if dish else None
    if dish is None or restaurant is None:
        raise HTTPException(status_code=404, detail="Dish or restaurant not found")
    if not restaurant.is_open:
        raise HTTPException(status_code=409, detail="This restaurant is closed")
    reasons = dish_ineligibility_reasons(dish, user)
    if reasons:
        raise HTTPException(
            status_code=422,
            detail={
                "message": "This dish does not satisfy the user's dietary profile",
                "dish_id": dish.id,
                "ineligibility_reasons": reasons,
            },
        )

    item.quantity = quantity
    item.unit_price = dish.price
    item.dish_name_snapshot = dish.name
    cart.version += 1
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return build_cart_response(db, user)


def remove_item(db: Session, user: User, dish_id: str) -> CartResponse:
    """Remove a dish from the authenticated user's cart."""
    cart = _get_or_create_locked_cart(db, user)
    item = db.scalar(
        select(CartItem)
        .where(CartItem.cart_id == cart.id, CartItem.dish_id == dish_id)
        .with_for_update()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Dish is not present in this cart")

    db.delete(item)
    cart.version += 1
    db.flush()
    remaining_items = db.scalar(
        select(CartItem.id).where(CartItem.cart_id == cart.id).limit(1)
    )
    if remaining_items is None:
        cart.restaurant_id = None

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    return build_cart_response(db, user)
