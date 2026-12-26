"""Idempotently create tables and seed the competition restaurant/dish catalog.

Run from the backend directory:
    python -m app.db.seed
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from .base import Base
from . import models  # noqa: F401 - register all models with Base.metadata
from .models import Dish, Restaurant
from .session import SessionLocal, engine, REPO_ROOT

DATA_DIR = REPO_ROOT / "data"


def _load_json(filename: str) -> list[dict[str, Any]]:
    path = DATA_DIR / filename
    if not path.is_file():
        raise FileNotFoundError(
            f"Dataset file not found: {path}. Expected the competition files in the repository data/ directory."
        )
    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)
    if not isinstance(data, list):
        raise ValueError(f"{filename} must contain a JSON array.")
    return data


def validate_dataset(restaurants: list[dict[str, Any]], dishes: list[dict[str, Any]]) -> None:
    required_restaurant_fields = {
        "id", "name", "city", "cuisine", "description", "lat", "lng",
        "rating", "open_hours", "is_open", "price_band",
    }
    required_dish_fields = {
        "id", "restaurant_id", "name", "veg_type", "jain_friendly",
        "spice_level", "allergens", "price", "prep_minutes", "rating",
    }

    for index, row in enumerate(restaurants):
        missing = required_restaurant_fields - row.keys()
        if missing:
            raise ValueError(f"restaurants.json row {index} is missing fields: {sorted(missing)}")
    for index, row in enumerate(dishes):
        missing = required_dish_fields - row.keys()
        if missing:
            raise ValueError(f"dishes.json row {index} is missing fields: {sorted(missing)}")

    restaurant_ids = [row["id"] for row in restaurants]
    dish_ids = [row["id"] for row in dishes]
    if len(restaurant_ids) != len(set(restaurant_ids)):
        raise ValueError("restaurants.json contains duplicate restaurant IDs.")
    if len(dish_ids) != len(set(dish_ids)):
        raise ValueError("dishes.json contains duplicate dish IDs.")

    known_restaurant_ids = set(restaurant_ids)
    orphaned = [row["id"] for row in dishes if row["restaurant_id"] not in known_restaurant_ids]
    if orphaned:
        raise ValueError(f"Found dishes referencing unknown restaurants: {orphaned[:10]}")

    for dish in dishes:
        if dish["veg_type"] not in {"veg", "egg", "nonveg"}:
            raise ValueError(f"Dish {dish['id']} has unsupported veg_type: {dish['veg_type']}")
        # v1 contains zero-spice dishes, so the database accepts a 0..5 range.
        if not 0 <= int(dish["spice_level"]) <= 5:
            raise ValueError(f"Dish {dish['id']} has invalid spice_level: {dish['spice_level']}")
        if not isinstance(dish["allergens"], list):
            raise ValueError(f"Dish {dish['id']} allergens must be a JSON array.")


def _upsert_catalog(session, model, rows: list[dict[str, Any]], update_fields: list[str]) -> None:
    if not rows:
        return
    statement = pg_insert(model).values(rows)
    update_values = {field: getattr(statement.excluded, field) for field in update_fields}
    statement = statement.on_conflict_do_update(
        index_elements=[model.id],
        set_=update_values,
    )
    session.execute(statement)


def seed_catalog() -> tuple[int, int]:
    restaurants = _load_json("restaurants.json")
    dishes = _load_json("dishes.json")
    validate_dataset(restaurants, dishes)

    Base.metadata.create_all(bind=engine)

    restaurant_fields = [
        "name", "city", "cuisine", "description", "lat", "lng", "rating",
        "open_hours", "is_open", "price_band",
    ]
    dish_fields = [
        "restaurant_id", "name", "veg_type", "jain_friendly", "spice_level",
        "allergens", "price", "prep_minutes", "rating",
    ]

    with SessionLocal.begin() as session:
        _upsert_catalog(session, Restaurant, restaurants, restaurant_fields)
        _upsert_catalog(session, Dish, dishes, dish_fields)
        restaurant_count = session.scalar(select(func.count()).select_from(Restaurant))
        dish_count = session.scalar(select(func.count()).select_from(Dish))

    return int(restaurant_count or 0), int(dish_count or 0)


if __name__ == "__main__":
    restaurant_count, dish_count = seed_catalog()
    print("Twiggy catalog seeding completed.")
    print(f"Restaurants in database: {restaurant_count}")
    print(f"Dishes in database: {dish_count}")
    print("Seed operation is idempotent: running it again updates the catalog by source ID.")
