from agent.graph import (
    _has_clear_order_intent,
    match_exact_cart_item,
    parse_quantity_update_request,
)
from agent.order_routing import _ORDER_CUE_RE


def test_add_one_more_item_to_existing_cart_is_explicit_order_intent():
    message = (
        "Add one more Idli Sambar (Combo) "
        "from Sweet Corner 85 to my existing cart."
    )

    assert _has_clear_order_intent(message, [])
    assert _ORDER_CUE_RE.search(message)


def test_standard_add_to_cart_request_is_explicit_order_intent():
    message = "Add Idli Sambar (Combo) to my cart."

    assert _has_clear_order_intent(message, [])
    assert _ORDER_CUE_RE.search(message)


def test_restaurant_discovery_does_not_establish_order_intent():
    message = "Find vegetarian restaurants in Bengaluru."

    assert not _has_clear_order_intent(message, [])



def test_exact_quantity_change_request_is_parsed():
    parsed = parse_quantity_update_request(
        "Change the quantity of Idli Sambar (Combo) to 1."
    )
    assert parsed == {"item_query": "Idli Sambar (Combo)", "quantity": 1}


def test_quantity_change_from_old_to_new_is_parsed():
    parsed = parse_quantity_update_request(
        "Reduce the quantity of Idli Sambar (Combo) from 2 to 1."
    )
    assert parsed == {"item_query": "Idli Sambar (Combo)", "quantity": 1}


def test_quantity_change_preserves_explicit_restaurant_qualifier():
    parsed = parse_quantity_update_request(
        "Change the quantity of Idli Sambar (Combo) from Sweet Corner 85 to 1."
    )
    assert parsed == {
        "item_query": "Idli Sambar (Combo)",
        "quantity": 1,
        "restaurant_query": "Sweet Corner 85",
    }


def test_quantity_change_supports_number_words():
    parsed = parse_quantity_update_request(
        "Set the quantity of Idli Sambar (Combo) to one."
    )
    assert parsed == {"item_query": "Idli Sambar (Combo)", "quantity": 1}

    short_form = parse_quantity_update_request(
        "Set Idli Sambar (Combo) to one."
    )
    assert short_form == {"item_query": "Idli Sambar (Combo)", "quantity": 1}


def test_quantity_update_requires_an_explicit_command_and_item():
    assert parse_quantity_update_request("What is the quantity of Idli Sambar?") is None
    assert parse_quantity_update_request("Make it one") is None


def test_quantity_update_matches_one_unique_cart_item_name():
    items = [
        {"dish_id": "D2125", "name": "Idli Sambar (Combo)", "quantity": 2},
        {"dish_id": "D2126", "name": "Masala Dosa", "quantity": 1},
    ]
    item, status = match_exact_cart_item(items, "Idli Sambar (Combo)")
    assert status == "matched"
    assert item["dish_id"] == "D2125"

    # A shorter exact token sequence is acceptable only when it is unique.
    item, status = match_exact_cart_item(items, "Idli Sambar")
    assert status == "matched"
    assert item["dish_id"] == "D2125"


def test_quantity_update_refuses_missing_or_ambiguous_cart_items():
    item, status = match_exact_cart_item(
        [{"dish_id": "D2125", "name": "Idli Sambar (Combo)"}],
        "Masala Dosa",
    )
    assert item is None and status == "not_found"

    item, status = match_exact_cart_item(
        [
            {"dish_id": "D2125", "name": "Idli Sambar (Combo)"},
            {"dish_id": "D2199", "name": "Idli Sambar (Combo)"},
        ],
        "Idli Sambar",
    )
    assert item is None and status == "ambiguous"


def test_quantity_change_is_explicit_order_side_effect_intent():
    message = "Change the quantity of Idli Sambar (Combo) to 1."
    assert _has_clear_order_intent(message, [])


def test_quantity_first_command_variants_are_parsed_without_swallowing_item_name():
    cases = {
        "Set quantity to 1 for Idli Sambar (Combo)": {
            "item_query": "Idli Sambar (Combo)", "quantity": 1
        },
        "Set the quantity to one for Idli Sambar (Combo)": {
            "item_query": "Idli Sambar (Combo)", "quantity": 1
        },
        "Change quantity for Idli Sambar (Combo) to 2": {
            "item_query": "Idli Sambar (Combo)", "quantity": 2
        },
    }
    for message, expected in cases.items():
        assert parse_quantity_update_request(message) == expected


def test_quantity_update_with_invalid_range_is_parsed_for_safe_rejection():
    # Parsing recognizes the request; the graph enforces the supported 1-99 range.
    assert parse_quantity_update_request(
        "Set Idli Sambar (Combo) quantity to 100"
    ) == {"item_query": "Idli Sambar (Combo)", "quantity": 100}
