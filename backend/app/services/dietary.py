"""Centralized profile-to-dish dietary checks used by catalog and cart services."""
from __future__ import annotations

from app.db.models import Dish, User


def dish_ineligibility_reasons(dish: Dish, user: User) -> list[str]:
    """Return stable machine-readable reasons why a dish is unsuitable."""
    reasons: list[str] = []

    if user.diet == "veg" and dish.veg_type != "veg":
        reasons.append("diet_mismatch")
    elif user.diet == "jain":
        if dish.veg_type != "veg" or not dish.jain_friendly:
            reasons.append("not_jain_friendly")
    elif user.diet == "eggetarian" and dish.veg_type == "nonveg":
        reasons.append("diet_mismatch")

    user_allergens = {str(item).strip().lower() for item in (user.allergens or [])}
    dish_allergens = {str(item).strip().lower() for item in (dish.allergens or [])}
    if user_allergens.intersection(dish_allergens):
        reasons.append("allergen_mismatch")

    return reasons


def dish_is_eligible(dish: Dish, user: User) -> bool:
    return not dish_ineligibility_reasons(dish, user)
