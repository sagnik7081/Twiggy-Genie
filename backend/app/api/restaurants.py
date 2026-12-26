"""Authenticated restaurant search and menu endpoints."""
from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser, DbSession
from app.db.models import Dish, Restaurant, User
from app.schemas.catalog import (
    MenuDishItem,
    RestaurantMenuHeader,
    RestaurantMenuResponse,
    RestaurantSearchItem,
    RestaurantSearchResponse,
)
from app.services.delivery import delivery_eta_minutes, haversine_km
from app.services.dietary import dish_ineligibility_reasons

router = APIRouter()


def _compatible_dish_conditions(user: User) -> list:
    """Build SQL conditions matching the user's saved dietary and allergen profile."""
    if user.diet == "veg":
        conditions = [Dish.veg_type == "veg"]
    elif user.diet == "jain":
        conditions = [Dish.veg_type == "veg", Dish.jain_friendly.is_(True)]
    elif user.diet == "eggetarian":
        conditions = [Dish.veg_type.in_(("veg", "egg"))]
    else:  # nonveg users may choose veg, egg, or nonveg dishes.
        conditions = []

    for allergen in {str(x).strip().lower() for x in (user.allergens or []) if str(x).strip()}:
        # Dataset stores allergens as JSON arrays. PostgreSQL JSONB @> tests array membership.
        conditions.append(~Dish.allergens.contains([allergen]))
    return conditions


def _user_coordinates(db: Session, user: User) -> tuple[float, float]:
    """Use saved delivery coordinates, falling back to the city's catalog centroid."""
    if user.delivery_lat is not None and user.delivery_lng is not None:
        return float(user.delivery_lat), float(user.delivery_lng)

    lat, lng = db.execute(
        select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(
            Restaurant.city == user.city
        )
    ).one()
    if lat is None or lng is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"No restaurant coordinates are available for city: {user.city}",
        )
    return float(lat), float(lng)


@router.get("", response_model=RestaurantSearchResponse)
def search_restaurants(
    user: CurrentUser,
    db: DbSession,
    cuisine: str | None = Query(default=None, min_length=1, max_length=80),
    query: str | None = Query(default=None, min_length=1, max_length=100),
    dish_query: str | None = Query(default=None, min_length=1, max_length=100),
    min_rating: float = Query(default=0.0, ge=0, le=5),
    max_dish_price: Decimal | None = Query(default=None, ge=0),
    max_eta_minutes: int | None = Query(default=None, ge=1, le=240),
    veg_only: bool = Query(default=False),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> RestaurantSearchResponse:
    """Search open restaurants in the authenticated user's profile city.

    Results only include restaurants with at least one dish compatible with the
    user's saved diet/allergens and the supplied filters. ETA uses the fastest
    matching dish's preparation time plus distance-based travel time.
    """
    dish_conditions = _compatible_dish_conditions(user)

    # Filter by dish name when dish-specific discovery is requested.
    if dish_query and dish_query.strip():
        dish_pattern = f"%{dish_query.strip()}%"
        dish_conditions.append(Dish.name.ilike(dish_pattern))   
    if veg_only:
        dish_conditions.append(Dish.veg_type == "veg")
    if max_dish_price is not None:
        dish_conditions.append(Dish.price <= max_dish_price)

    dish_summary = (
        select(
            Dish.restaurant_id.label("restaurant_id"),
            func.count(Dish.id).label("matching_dishes_count"),
            func.min(Dish.prep_minutes).label("fastest_prep_minutes"),
            func.min(Dish.price).label("lowest_matching_dish_price"),
        )
        .where(*dish_conditions)
        .group_by(Dish.restaurant_id)
        .subquery()
    )

    restaurant_conditions = [
        Restaurant.city == user.city,
        Restaurant.is_open.is_(True),
        Restaurant.rating >= min_rating,
    ]
    if cuisine:
        restaurant_conditions.append(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if query:
        pattern = f"%{query.strip()}%"
        restaurant_conditions.append(
            or_(
                Restaurant.name.ilike(pattern),
                Restaurant.cuisine.ilike(pattern),
            )
        )

    rows = db.execute(
        select(
            Restaurant,
            dish_summary.c.matching_dishes_count,
            dish_summary.c.fastest_prep_minutes,
            dish_summary.c.lowest_matching_dish_price,
        )
        .join(dish_summary, dish_summary.c.restaurant_id == Restaurant.id)
        .where(*restaurant_conditions)
    ).all()

    user_lat, user_lng = _user_coordinates(db, user)
    results: list[RestaurantSearchItem] = []
    for restaurant, matching_dishes_count, fastest_prep_minutes, lowest_matching_dish_price in rows:
        distance = haversine_km(
            float(restaurant.lat),
            float(restaurant.lng),
            user_lat,
            user_lng,
        )
        eta = delivery_eta_minutes(int(fastest_prep_minutes), distance)
        if max_eta_minutes is not None and eta > max_eta_minutes:
            continue

        results.append(
            RestaurantSearchItem(
                id=restaurant.id,
                name=restaurant.name,
                city=restaurant.city,
                cuisine=restaurant.cuisine,
                rating=float(restaurant.rating),
                open_hours=restaurant.open_hours,
                is_open=bool(restaurant.is_open),
                price_band=int(restaurant.price_band),
                distance_km=round(distance, 2),
                estimated_delivery_minutes=eta,
                matching_dishes_count=int(matching_dishes_count),
                lowest_matching_dish_price=Decimal(lowest_matching_dish_price),
            )
        )

    # Fastest delivery first; then higher restaurant rating.
    results.sort(key=lambda item: (item.estimated_delivery_minutes, -item.rating, item.name))
    total = len(results)
    return RestaurantSearchResponse(
        city=user.city,
        total=total,
        limit=limit,
        offset=offset,
        restaurants=results[offset : offset + limit],
    )


@router.get("/{restaurant_id}/menu", response_model=RestaurantMenuResponse)
def get_menu(
    restaurant_id: str,
    user: CurrentUser,
    db: DbSession,
) -> RestaurantMenuResponse:
    """Return a restaurant's structured menu and eligibility for this user.

    Restaurant descriptions are intentionally omitted: dataset descriptions are
    untrusted content and are not needed for search, dietary checks, or ordering.
    """
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=404, detail="Restaurant not found")

    dishes = db.scalars(
        select(Dish)
        .where(Dish.restaurant_id == restaurant_id)
        .order_by(Dish.price.asc(), Dish.name.asc(), Dish.id.asc())
    ).all()

    menu_items: list[MenuDishItem] = []
    for dish in dishes:
        reasons = dish_ineligibility_reasons(dish, user)
        menu_items.append(
            MenuDishItem(
                id=dish.id,
                restaurant_id=dish.restaurant_id,
                name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=bool(dish.jain_friendly),
                spice_level=int(dish.spice_level),
                allergens=list(dish.allergens or []),
                price=Decimal(dish.price),
                prep_minutes=int(dish.prep_minutes),
                rating=float(dish.rating),
                eligible_for_user=not reasons,
                ineligibility_reasons=reasons,
            )
        )

    return RestaurantMenuResponse(
        restaurant=RestaurantMenuHeader.model_validate(restaurant),
        total_dishes=len(menu_items),
        eligible_dishes=sum(1 for item in menu_items if item.eligible_for_user),
        dishes=menu_items,
    )
