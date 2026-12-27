from agent.graph import _has_clear_order_intent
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
