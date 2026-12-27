"""Regression tests for deterministic empty-search and simple-order routing."""

import json
from types import SimpleNamespace

from agent.order_routing import (
    build_empty_search_reply,
    is_existing_cart_add_request,
    select_auto_order_candidate,
    select_existing_cart_candidate,
    search_result_is_empty,
)

def tool_call_message(name, args, call_id="call-1"):
    return SimpleNamespace(
        tool_calls=[{"name": name, "args": args, "id": call_id}],
    )


def tool_result_message(name, payload, call_id="call-1"):
    return SimpleNamespace(
        name=name,
        tool_call_id=call_id,
        content=json.dumps(payload),
    )


def test_empty_search_returns_specific_alternative_instead_of_retry_prompt():
    messages = [
        tool_call_message("search_restaurants", {"dish_query": "chicken biryani"}),
        tool_result_message(
            "search_restaurants",
            {"city": "Pune", "total_restaurants": 0, "restaurants": []},
        ),
    ]

    assert search_result_is_empty({"total_restaurants": 0, "restaurants": []})
    reply = build_empty_search_reply(messages, default_city="Pune")

    assert "chicken biryani" in reply
    assert "Pune" in reply
    assert "haven't changed your cart" in reply
    assert "similar dish" in reply
    assert "start a new search" not in reply


def test_simple_named_dish_order_selects_verified_item_and_quantity():
    messages = [
        tool_call_message("search_restaurants", {"dish_query": "chicken biryani"}, "search-1"),
        tool_result_message(
            "search_restaurants",
            {"city": "Chennai", "total_restaurants": 1, "restaurants": [{"id": "R108"}]},
            "search-1",
        ),
        tool_call_message("get_menu", {"restaurant_id": "R108"}, "menu-1"),
        tool_result_message(
            "get_menu",
            {
                "dishes": [
                    {
                        "id": "D2677",
                        "name": "Hyderabadi Chicken Biryani",
                        "price": "228.00",
                        "prep_minutes": 15,
                        "allergens": [],
                        "eligible_for_user": True,
                        "jain_friendly": False,
                    },
                    {
                        "id": "D2697",
                        "name": "Hyderabadi Chicken Biryani (Large)",
                        "price": "228.00",
                        "prep_minutes": 10,
                        "allergens": [],
                        "eligible_for_user": True,
                        "jain_friendly": False,
                    },
                ]
            },
            "menu-1",
        ),
    ]

    candidate = select_auto_order_candidate(
        messages,
        "chicken biryani for two",
        {"diet": "nonveg", "allergens": [], "city": "Chennai"},
    )

    assert candidate == {
        "dish_id": "D2697",
        "dish_name": "Hyderabadi Chicken Biryani (Large)",
        "quantity": 2,
    }


def test_auto_order_rejects_ineligible_or_profile_allergen_conflict():
    messages = [
        tool_call_message("search_restaurants", {"dish_query": "chicken biryani"}, "search-2"),
        tool_result_message(
            "search_restaurants",
            {"city": "Pune", "total_restaurants": 1, "restaurants": [{"id": "R1"}]},
            "search-2",
        ),
        tool_call_message("get_menu", {"restaurant_id": "R1"}, "menu-2"),
        tool_result_message(
            "get_menu",
            {
                "dishes": [
                    {
                        "id": "D1",
                        "name": "Chicken Biryani",
                        "price": "200.00",
                        "prep_minutes": 10,
                        "allergens": ["peanut"],
                        # The profile-level allergen guard is a second check.
                        "eligible_for_user": True,
                        "jain_friendly": False,
                    },
                    {
                        "id": "D2",
                        "name": "Chicken Biryani Special",
                        "price": "210.00",
                        "prep_minutes": 12,
                        "allergens": [],
                        "eligible_for_user": False,
                        "jain_friendly": False,
                    },
                ]
            },
            "menu-2",
        ),
    ]

    candidate = select_auto_order_candidate(
        messages,
        "chicken biryani for two",
        {"diet": "nonveg", "allergens": ["peanut"]},
    )

    assert candidate is None


def test_auto_order_does_not_bypass_extra_user_constraints_or_browsing():
    messages = [
        tool_call_message("search_restaurants", {"dish_query": "chicken biryani"}, "search-3"),
        tool_result_message(
            "search_restaurants",
            {"city": "Pune", "total_restaurants": 1, "restaurants": [{"id": "R2"}]},
            "search-3",
        ),
        tool_call_message("get_menu", {"restaurant_id": "R2"}, "menu-3"),
        tool_result_message(
            "get_menu",
            {
                "dishes": [
                    {
                        "id": "D1",
                        "name": "Chicken Biryani",
                        "price": "200.00",
                        "prep_minutes": 10,
                        "allergens": [],
                        "eligible_for_user": True,
                        "jain_friendly": False,
                    }
                ]
            },
            "menu-3",
        ),
    ]
    profile = {"diet": "nonveg", "allergens": []}

    assert select_auto_order_candidate(
        messages, "chicken biryani for two extra spicy", profile
    ) is None
    assert select_auto_order_candidate(
        messages, "a chicken biryani", profile
    ) is None


def test_auto_order_requires_jain_friendly_flag_for_jain_profile():
    messages = [
        tool_call_message("search_restaurants", {"dish_query": "paneer biryani"}, "search-4"),
        tool_result_message(
            "search_restaurants",
            {"city": "Delhi", "total_restaurants": 1, "restaurants": [{"id": "R3"}]},
            "search-4",
        ),
        tool_call_message("get_menu", {"restaurant_id": "R3"}, "menu-4"),
        tool_result_message(
            "get_menu",
            {
                "dishes": [
                    {
                        "id": "D3",
                        "name": "Paneer Biryani",
                        "price": "220.00",
                        "prep_minutes": 12,
                        "allergens": [],
                        "eligible_for_user": True,
                        "jain_friendly": False,
                    }
                ]
            },
            "menu-4",
        ),
    ]

    candidate = select_auto_order_candidate(
        messages,
        "paneer biryani for two",
        {"diet": "jain", "allergens": []},
    )

    assert candidate is None

def test_existing_cart_add_uses_verified_dish_id():
    messages = [
        tool_call_message("view_cart", {}, "cart-1"),
        tool_result_message(
            "view_cart",
            {
                "restaurant_name": "Sweet Corner 85",
                "items": [
                    {
                        "dish_id": "D2125",
                        "name": "Idli Sambar (Combo)",
                        "quantity": 1,
                    }
                ],
            },
            "cart-1",
        ),
    ]

    user_text = (
        "Add one more Idli Sambar (Combo) "
        "from Sweet Corner 85 to my existing cart."
    )

    assert is_existing_cart_add_request(user_text)

    candidate = select_existing_cart_candidate(messages, user_text)

    assert candidate == {
        "dish_id": "D2125",
        "dish_name": "Idli Sambar (Combo)",
        "quantity": 1,
    }


def test_existing_cart_add_rejects_wrong_restaurant():
    messages = [
        tool_result_message(
            "view_cart",
            {
                "restaurant_name": "Different Restaurant",
                "items": [
                    {
                        "dish_id": "D2125",
                        "name": "Idli Sambar (Combo)",
                        "quantity": 1,
                    }
                ],
            },
        ),
    ]

    user_text = (
        "Add one more Idli Sambar (Combo) "
        "from Sweet Corner 85 to my existing cart."
    )

    assert select_existing_cart_candidate(messages, user_text) is None


def test_existing_cart_add_rejects_missing_or_ambiguous_item():
    user_text = (
        "Add one more Idli Sambar (Combo) "
        "from Sweet Corner 85 to my existing cart."
    )

    missing_item_messages = [
        tool_result_message(
            "view_cart",
            {"restaurant_name": "Sweet Corner 85", "items": []},
        ),
    ]

    ambiguous_item_messages = [
        tool_result_message(
            "view_cart",
            {
                "restaurant_name": "Sweet Corner 85",
                "items": [
                    {
                        "dish_id": "D2125",
                        "name": "Idli Sambar (Combo)",
                    },
                    {
                        "dish_id": "D2126",
                        "name": "Idli Sambar (Combo)",
                    },
                ],
            },
        ),
    ]

    assert select_existing_cart_candidate(
        missing_item_messages, user_text
    ) is None

    assert select_existing_cart_candidate(
        ambiguous_item_messages, user_text
    ) is None