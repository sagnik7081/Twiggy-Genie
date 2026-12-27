"""Deterministic, safety-gated routing helpers for simple food orders."""

from __future__ import annotations

import json
import math
import re
from typing import Any


_TOKEN_RE = re.compile(r"[a-z0-9]+", re.IGNORECASE)
_SERVING_COUNT_RE = re.compile(
    r"\bfor\s+(one|1|two|2|three|3|four|4|five|5)\b",
    re.IGNORECASE,
)
_ORDER_CUE_RE = re.compile(
    r"^\s*(?:please\s+)?order\b|"
    r"\bplace\s+(?:an?\s+)?order\b|"
    r"\badd\s+.+?\s+to\s+(?:(?:my|the)\s+)?(?:(?:existing|current)\s+)?cart\b|"
    r"\b(?:i want|i'd like|i would like|can i have|could i have|"
    r"get me|please get(?: me)?|could you get me|can you get me)\b",
    re.IGNORECASE,
)

_EXISTING_CART_ADD_RE = re.compile(
    r"\b(?:add|put)\s+(?:(?:one|1)\s+more|another)\b.*?"
    r"\bto\s+(?:(?:my|the)\s+)?(?:(?:existing|current)\s+)?cart\b",
    re.IGNORECASE,
)

def is_existing_cart_add_request(user_text: str) -> bool:
    """Identify requests to add another item to the existing cart."""

    return bool(_EXISTING_CART_ADD_RE.search(user_text or ""))

# Words used only to express an order, not to constrain the requested dish.
_ORDER_FILLER_TOKENS = {
    "i", "want", "would", "like", "to", "can", "could", "please",
    "get", "me", "order", "place", "an", "a", "the", "some", "have",
    "add", "it", "my", "cart", "for",
}
_QUANTITY_TOKENS = {
    "one", "1", "two", "2", "three", "3", "four", "4", "five", "5",
}


def _tokens(value: Any) -> list[str]:
    return [token.casefold() for token in _TOKEN_RE.findall(str(value or ""))]


def parse_tool_payload(content: Any) -> dict | None:
    """Parse the JSON/dict representation used by LangChain ToolMessages."""

    if isinstance(content, dict):
        return content

    candidates: list[str] = []
    if isinstance(content, str):
        candidates.append(content)
    elif isinstance(content, list):
        for item in content:
            if isinstance(item, str):
                candidates.append(item)
            elif isinstance(item, dict) and isinstance(item.get("text"), str):
                candidates.append(item["text"])

    for candidate in candidates:
        try:
            parsed = json.loads(candidate)
        except (TypeError, ValueError):
            continue
        if isinstance(parsed, dict):
            return parsed
    return None


def find_tool_call_args(messages: list[Any], tool_name: str) -> dict:
    """Return the arguments from the latest matching assistant tool call."""

    for message in reversed(messages):
        for call in reversed(getattr(message, "tool_calls", []) or []):
            if call.get("name") == tool_name:
                arguments = call.get("args") or {}
                return arguments if isinstance(arguments, dict) else {}
    return {}


def find_tool_payloads(messages: list[Any], tool_name: str) -> list[dict]:
    """Return parsed payloads from completed ToolMessages of a given name."""

    payloads = []
    for message in messages:
        if getattr(message, "name", None) != tool_name:
            continue
        payload = parse_tool_payload(getattr(message, "content", None))
        if payload is not None:
            payloads.append(payload)
    return payloads


def _tool_call_args_by_id(messages: list[Any], tool_name: str) -> dict[str, dict]:
    """Map a tool-call ID to its original arguments for provenance checks."""

    calls = {}
    for message in messages:
        for call in getattr(message, "tool_calls", []) or []:
            if call.get("name") != tool_name:
                continue
            arguments = call.get("args") or {}
            if isinstance(arguments, dict) and call.get("id"):
                calls[str(call["id"])] = arguments
    return calls


def search_result_is_empty(payload: dict | None) -> bool:
    """Recognize an empty search without mistaking a truncated list for zero."""

    if not isinstance(payload, dict):
        return False

    restaurants = payload.get("restaurants")
    total = payload.get("total_restaurants", payload.get("total"))
    try:
        if total is not None:
            return int(total) == 0
    except (TypeError, ValueError):
        pass

    return isinstance(restaurants, list) and not restaurants


def build_empty_search_reply(
    messages: list[Any],
    default_city: str | None = None,
) -> str:
    """Compose a clear no-results response from the actual search result."""

    search_args = find_tool_call_args(messages, "search_restaurants")
    search_payloads = find_tool_payloads(messages, "search_restaurants")
    payload = search_payloads[-1] if search_payloads else {}

    dish_query = str(search_args.get("dish_query") or "").strip()
    cuisine = str(search_args.get("cuisine") or "").strip()
    query = str(search_args.get("query") or "").strip()
    city = str(payload.get("city") or default_city or "your area").strip()

    if dish_query:
        request_label = f"restaurants matching {dish_query}"
    elif cuisine:
        request_label = f"{cuisine} restaurants"
    elif query:
        request_label = f"restaurants matching {query}"
    else:
        request_label = "restaurants for your request"

    return (
        f"I couldn't find any {request_label} in {city} under your current "
        "profile and availability filters. I haven't changed your cart. "
        "Would you like me to check a similar dish instead?"
    )


def _is_simple_order_request(user_text: str, dish_query: str) -> bool:
    """Allow automatic selection only for a named dish with no extra constraints."""

    if not user_text or not dish_query:
        return False

    user_tokens = _tokens(user_text)
    query_tokens = _tokens(dish_query)
    if not query_tokens or not set(query_tokens).issubset(set(user_tokens)):
        return False

    has_serving_count = bool(_SERVING_COUNT_RE.search(user_text))
    has_explicit_order_cue = bool(_ORDER_CUE_RE.search(user_text))
    if not (has_serving_count or has_explicit_order_cue):
        return False

    allowed = set(_ORDER_FILLER_TOKENS)
    if has_serving_count:
        allowed.update(_QUANTITY_TOKENS)

    query_token_set = set(query_tokens)
    extra_tokens = {
        token for token in user_tokens
        if token not in query_token_set and token not in allowed
    }
    return not extra_tokens


def _extract_quantity(user_text: str) -> int:
    match = _SERVING_COUNT_RE.search(user_text or "")
    if not match:
        return 1

    quantity = match.group(1).casefold()
    return {
        "one": 1,
        "1": 1,
        "two": 2,
        "2": 2,
        "three": 3,
        "3": 3,
        "four": 4,
        "4": 4,
        "five": 5,
        "5": 5,
    }[quantity]


def _number_or_infinity(value: Any) -> float:
    try:
        number = float(value)
        return number if math.isfinite(number) else math.inf
    except (TypeError, ValueError):
        return math.inf


def select_auto_order_candidate(
    messages: list[Any],
    user_text: str,
    user_profile: dict | None = None,
) -> dict | None:
    """Find one exact, eligible menu match for a simple explicit order request.

    The helper intentionally declines orders with extra modifiers/constraints;
    those remain for the LLM to clarify or handle through its normal workflow.
    """

    search_args = find_tool_call_args(messages, "search_restaurants")
    dish_query = str(search_args.get("dish_query") or "").strip()
    if not _is_simple_order_request(user_text, dish_query):
        return None

    query_tokens = set(_tokens(dish_query))
    if not query_tokens:
        return None

    search_payloads = find_tool_payloads(messages, "search_restaurants")
    search_payload = search_payloads[-1] if search_payloads else {}
    restaurants = search_payload.get("restaurants")
    if not isinstance(restaurants, list):
        return None
    allowed_restaurant_ids = {
        str(restaurant.get("id"))
        for restaurant in restaurants
        if isinstance(restaurant, dict) and restaurant.get("id") is not None
    }
    if not allowed_restaurant_ids:
        return None

    menu_call_args = _tool_call_args_by_id(messages, "get_menu")

    profile = user_profile or {}
    diet = str(profile.get("diet") or "").casefold()
    blocked_allergens = {
        str(value).strip().casefold()
        for value in (profile.get("allergens") or profile.get("allergens_to_avoid") or [])
        if str(value).strip()
    }

    candidates: list[tuple[tuple[float, float, int, int], dict]] = []
    menu_index = 0
    for message in messages:
        if getattr(message, "name", None) != "get_menu":
            continue

        call_id = str(getattr(message, "tool_call_id", "") or "")
        call_args = menu_call_args.get(call_id, {})
        restaurant_id = str(call_args.get("restaurant_id") or "")
        if not restaurant_id or restaurant_id not in allowed_restaurant_ids:
            continue

        menu = parse_tool_payload(getattr(message, "content", None))
        if not isinstance(menu, dict):
            continue
        dishes = menu.get("dishes")
        if not isinstance(dishes, list):
            continue

        for dish_index, dish in enumerate(dishes):
            if not isinstance(dish, dict):
                continue
            if dish.get("eligible_for_user") is not True:
                continue
            if diet == "jain" and dish.get("jain_friendly") is not True:
                continue

            dish_allergens = {
                str(value).strip().casefold()
                for value in (dish.get("allergens") or [])
                if str(value).strip()
            }
            if blocked_allergens.intersection(dish_allergens):
                continue

            dish_tokens = set(_tokens(dish.get("name")))
            if not query_tokens.issubset(dish_tokens):
                continue

            dish_id = str(dish.get("id") or "").strip()
            if not dish_id:
                continue

            rank = (
                _number_or_infinity(dish.get("prep_minutes")),
                _number_or_infinity(dish.get("price")),
                menu_index,
                dish_index,
            )
            candidates.append((rank, dish))

        menu_index += 1

    if not candidates:
        return None

    _, selected = min(candidates, key=lambda item: item[0])
    return {
        "dish_id": str(selected["id"]),
        "dish_name": str(selected.get("name") or ""),
        "quantity": _extract_quantity(user_text),
    }

def _contains_token_sequence(text_tokens: list[str], target_tokens: list[str]) -> bool:
    """Check whether a complete token sequence occurs in another token list."""

    if not target_tokens or len(target_tokens) > len(text_tokens):
        return False

    return any(
        text_tokens[index:index + len(target_tokens)] == target_tokens
        for index in range(len(text_tokens) - len(target_tokens) + 1)
    )


def select_existing_cart_candidate(
    messages: list[Any],
    user_text: str,
) -> dict | None:
    """Select an existing cart item using its authoritative dish ID."""

    if not _EXISTING_CART_ADD_RE.search(user_text or ""):
        return None

    cart_payloads = find_tool_payloads(messages, "view_cart")
    if not cart_payloads:
        return None

    cart = cart_payloads[-1]
    items = cart.get("items")

    if not isinstance(items, list):
        return None

    # Verify an explicitly named restaurant against the current cart.
    restaurant_match = re.search(
        r"\bfrom\s+(.+?)\s+to\s+",
        user_text,
        re.IGNORECASE,
    )

    if restaurant_match:
        requested_restaurant = _tokens(restaurant_match.group(1))
        cart_restaurant = _tokens(cart.get("restaurant_name"))

        if not cart_restaurant or requested_restaurant != cart_restaurant:
            return None

    user_tokens = _tokens(user_text)
    matches = []

    for item in items:
        if not isinstance(item, dict):
            continue

        dish_name = str(item.get("name") or "").strip()
        dish_id = str(item.get("dish_id") or "").strip()
        dish_tokens = _tokens(dish_name)

        if not dish_id or not _contains_token_sequence(user_tokens, dish_tokens):
            continue

        matches.append({
            "dish_id": dish_id,
            "dish_name": dish_name,
            "quantity": 1,
        })

    # Never guess when no item or multiple items match.
    if len(matches) != 1:
        return None

    return matches[0]