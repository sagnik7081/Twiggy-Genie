"""Response schemas for restaurant search and menu endpoints."""
from __future__ import annotations

from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class RestaurantSearchItem(BaseModel):
    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    open_hours: str
    is_open: bool
    price_band: int
    distance_km: float
    estimated_delivery_minutes: int
    matching_dishes_count: int
    lowest_matching_dish_price: Decimal


class RestaurantSearchResponse(BaseModel):
    city: str
    total: int
    limit: int
    offset: int
    restaurants: list[RestaurantSearchItem]


class RestaurantMenuHeader(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    city: str
    cuisine: str
    rating: float
    open_hours: str
    is_open: bool
    price_band: int


class MenuDishItem(BaseModel):
    id: str
    restaurant_id: str
    name: str
    veg_type: str
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)
    allergens: list[str]
    price: Decimal
    prep_minutes: int
    rating: float
    eligible_for_user: bool
    ineligibility_reasons: list[str]


class RestaurantMenuResponse(BaseModel):
    restaurant: RestaurantMenuHeader
    total_dishes: int
    eligible_dishes: int
    dishes: list[MenuDishItem]
