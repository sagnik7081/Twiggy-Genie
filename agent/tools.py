
"""LangChain adapters for the Twiggy Genie MCP tools."""

from typing import Optional
import re
from uuid import UUID, uuid4

import httpx2

from langchain_core.tools import StructuredTool

from agent.mcp_client import call_remote_tool, list_remote_tools
from mcp_server.config import BACKEND_API_URL

import logging

logger = logging.getLogger(__name__)

# Keep model-facing discovery payloads below Groq's comparatively small
# input-tokens-per-minute allowance while retaining decision-critical facts.
MAX_RESTAURANTS_FOR_MODEL = 6
MAX_ELIGIBLE_DISHES_PER_MENU = 8

# Generic categories are not individual dish names.
GENERIC_DISH_CATEGORIES = {
    "dessert",
    "desserts",
    "sweet",
    "sweets",
    "dinner",
    "lunch",
    "breakfast",
    "brunch",
    "snack",
    "snacks",
    "meal",
    "meals",
    "food",
}


def normalize_dish_query(value: Optional[str]) -> Optional[str]:
    """Prevent broad food categories from being used as dish names."""

    if value is None:
        return None

    normalized = " ".join(value.casefold().split())

    # Remove common introductory and dietary words.
    prefixes = (
        "a ",
        "an ",
        "some ",
        "vegetarian ",
        "vegan ",
        "non-vegetarian ",
    )

    changed = True
    while changed:
        changed = False
        for prefix in prefixes:
            if normalized.startswith(prefix):
                normalized = normalized[len(prefix):].strip()
                changed = True
                break

    if normalized in GENERIC_DISH_CATEGORIES:
        return None

    return value.strip() or None



# All nine tools must remain available on the MCP server.
EXPECTED_MCP_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "set_cart_item_quantity",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}

# Seven tools are exposed directly to the LLM; preview and placement stay protected.
MODEL_FACING_TOOLS = EXPECTED_MCP_TOOLS - {
    "place_order",
    "preview_order",
}


def _extract_result(result):
    """Convert an MCP result into a LangChain-friendly value."""

    if getattr(result, "is_error", False):
        messages = [
            block.text
            for block in (result.content or [])
            if hasattr(block, "text")
        ]

        error_message = "\n".join(messages) or "Unknown MCP tool error."

        logger.warning("MCP tool returned an error: %s", error_message)

        return {
            "status": "error",
            "operation_completed": False,
            "error": error_message,
        }

    structured_content = getattr(
        result,
        "structured_content",
        None,
    )

    if structured_content is not None:
        return structured_content

    messages = [
        block.text
        for block in (result.content or [])
        if hasattr(block, "text")
    ]

    return "\n".join(messages)


def _compact_search_result(search_result):
    """Return a bounded list of restaurant objects with explicit field names."""

    if not isinstance(search_result, dict):
        return search_result

    restaurants = search_result.get("restaurants")
    if not isinstance(restaurants, list):
        return search_result

    fields = (
        "id",
        "name",
        "cuisine",
        "rating",
        "is_open",
        "estimated_delivery_minutes",
        "matching_dishes_count",
        "lowest_matching_dish_price",
        "distance_km",
    )
    selected = [
        restaurant for restaurant in restaurants
        if isinstance(restaurant, dict)
    ][:MAX_RESTAURANTS_FOR_MODEL]

    return {
        "city": search_result.get("city"),
        "total_restaurants": search_result.get("total", len(restaurants)),
        "restaurants_truncated": len(restaurants) > len(selected),
        "restaurants": [
            {field: restaurant.get(field) for field in fields}
            for restaurant in selected
        ],
    }


def _dish_matches_query(dish: dict, dish_query: Optional[str]) -> bool:
    """Match a requested dish name without fuzzy-inventing unrelated matches."""

    if not dish_query:
        return False

    query_tokens = re.findall(r"[a-z0-9]+", dish_query.casefold())
    name_tokens = re.findall(r"[a-z0-9]+", str(dish.get("name") or "").casefold())
    return bool(query_tokens) and all(token in name_tokens for token in query_tokens)


def _compact_menu_result(
    menu,
    dish_query: Optional[str] = None,
    is_jain_profile: bool = False,
):
    """Return a bounded, named shortlist while preserving exact safety fields.

    Broad discovery returns only eligible candidates. For a specific named-dish
    request, matching rows are retained even when ineligible so the model can
    explain the backend's actual rejection reason. Remaining slots are filled
    with eligible dishes only.
    """

    if not isinstance(menu, dict):
        return menu

    dishes = menu.get("dishes")
    if not isinstance(dishes, list):
        return menu

    valid_dishes = [dish for dish in dishes if isinstance(dish, dict)]
    requested_matches = [
        dish for dish in valid_dishes
        if _dish_matches_query(dish, dish_query)
    ]

    def eligible_for_profile(dish: dict) -> bool:
        if dish.get("eligible_for_user") is not True:
            return False
        if is_jain_profile and dish.get("jain_friendly") is not True:
            return False
        return True

    eligible = [dish for dish in valid_dishes if eligible_for_profile(dish)]

    selected = requested_matches[:MAX_ELIGIBLE_DISHES_PER_MENU]
    selected_ids = {str(dish.get("id")) for dish in selected}
    for dish in eligible:
        if len(selected) >= MAX_ELIGIBLE_DISHES_PER_MENU:
            break
        dish_id = str(dish.get("id"))
        if dish_id not in selected_ids:
            selected.append(dish)
            selected_ids.add(dish_id)

    dish_fields = (
        "id",
        "name",
        "price",
        "veg_type",
        "jain_friendly",
        "spice_level",
        "allergens",
        "eligible_for_user",
        "prep_minutes",
    )
    compact_dishes = []
    for dish in selected:
        item = {field: dish.get(field) for field in dish_fields}
        reasons = dish.get("ineligibility_reasons")
        if dish.get("eligible_for_user") is False or reasons:
            item["ineligibility_reasons"] = reasons or []
        compact_dishes.append(item)

    return {
        "total_dishes": menu.get("total_dishes", len(valid_dishes)),
        "eligible_dishes": menu.get("eligible_dishes"),
        "returned_dishes": len(compact_dishes),
        "dishes_truncated": len(valid_dishes) > len(compact_dishes),
        "dishes": compact_dishes,
    }


async def build_genie_tools(
    access_token: str,
    conversation_id: str | None = None,
    user_profile: dict | None = None,
) -> list[StructuredTool]:
    """
    Build user-specific LangChain tools backed by authenticated MCP.

    Each tool closes over the current user's JWT.
    The token is not exposed as a model argument.
    """

    if not access_token or not access_token.strip():
        raise ValueError("A valid user access token is required.")

    # Ensure this agent session has a valid conversation ID.
    if conversation_id is None:
        conversation_id = str(uuid4())

    try:
        UUID(conversation_id)
    except ValueError as exc:
        raise ValueError(
            "conversation_id must be a valid UUID."
        ) from exc

    # Confirm that the remote MCP server exposes all nine tools.
    remote_tools = await list_remote_tools(access_token)

    remote_names = {
        remote_tool.name
        for remote_tool in remote_tools
    }

    if remote_names != EXPECTED_MCP_TOOLS:
        missing = EXPECTED_MCP_TOOLS - remote_names
        unexpected = remote_names - EXPECTED_MCP_TOOLS

        raise RuntimeError(
            f"MCP tool mismatch. Missing: {missing}; "
            f"Unexpected: {unexpected}"
        )

    async def invoke(name: str, arguments: dict):
        """Call an MCP tool using this user's authenticated session."""

        result = await call_remote_tool(
            access_token=access_token,
            tool_name=name,
            arguments=arguments,
        )

        return _extract_result(result)

    # ---------------------------------------------------------
    # Persistent order approval registration
    # ---------------------------------------------------------

    async def register_persistent_approval(preview: dict):
        """Register a backend-generated preview as pending approval."""

        confirmation_id = preview.get("confirmation_id")

        if not confirmation_id:
            raise RuntimeError(
                "Order preview is missing its confirmation ID."
            )

        async with httpx2.AsyncClient(
            base_url=BACKEND_API_URL,
            headers={
                "Authorization": f"Bearer {access_token}"
            },
            timeout=30.0,
        ) as client:

            response = await client.post(
                "/api/orders/approvals",
                json={
                    "confirmation_id": str(confirmation_id),
                    "conversation_id": conversation_id,
                },
            )

            if not response.is_success:
                raise RuntimeError(
                    "Failed to create persistent approval: "
                    f"HTTP {response.status_code}: {response.text}"
                )

            return response.json()

    # The dish query is retained per authenticated agent session. get_menu uses
    # it when the model omits its optional local compaction hint.
    last_dish_query: Optional[str] = None

    # ---------------------------------------------------------
    # 1. Search restaurants
    # ---------------------------------------------------------

    async def search_restaurants(
        query: Optional[str] = None,
        dish_query: Optional[str] = None,
        cuisine: Optional[str] = None,
        min_rating: Optional[float] = None,
        max_dish_price: Optional[float] = None,
        max_eta_minutes: Optional[int] = None,
        veg_only: Optional[bool] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
    ):
        """Find restaurants using location, cuisine, price and ETA filters."""

        nonlocal last_dish_query
        dish_query = normalize_dish_query(dish_query)
        last_dish_query = dish_query
        arguments = {
            key: value
            for key, value in {
                "query": query,
                "dish_query": dish_query,
                "cuisine": cuisine,
                "min_rating": min_rating,
                "max_dish_price": max_dish_price,
                "max_eta_minutes": max_eta_minutes,
                "veg_only": veg_only,
                "limit": limit,
                "offset": offset,
            }.items()
            if value is not None
        }

        result = await invoke("search_restaurants", arguments)
        return _compact_search_result(result)

    # ---------------------------------------------------------
    # 2. Get restaurant menu
    # ---------------------------------------------------------

    async def get_menu(
        restaurant_id: str,
        dish_query: Optional[str] = None,
    ):
        """Retrieve a bounded menu shortlist with dietary and allergen facts."""

        menu = await invoke(
            "get_menu",
            {"restaurant_id": restaurant_id},
        )
        is_jain_profile = str((user_profile or {}).get("diet") or "").casefold() == "jain"
        effective_dish_query = dish_query or last_dish_query
        return _compact_menu_result(
            menu,
            dish_query=effective_dish_query,
            is_jain_profile=is_jain_profile,
        )

    # ---------------------------------------------------------
    # 3. Add dish to cart
    # ---------------------------------------------------------

    async def add_to_cart(
        dish_id: str,
        quantity: int = 1,
    ):
        """
        Add a dish to the cart, then automatically generate
        an order preview and register pending approval.
        """

        # Step 1: Add the dish to the cart.
        cart_result = await invoke(
            "add_to_cart",
            {
                "dish_id": dish_id,
                "quantity": quantity,
            },
        )

        # Stop immediately if the backend rejected the cart update.
        if isinstance(cart_result, dict) and cart_result.get("status") == "error":
            error_message = str(
                cart_result.get("error") or "Unknown cart update error."
            )

            logger.warning(
                "Cart update failed; skipping order preview: %s",
                error_message,
            )

            return {
                "status": "cart_update_failed",
                "cart_updated": False,
                "error": error_message,
                "preview": None,
                "approval": None,
                "order_placed": False,
                "message": (
                    "The cart was not updated. Do not generate an order "
                    "preview. Explain the failure to the user."
                ),
            }

        # Step 2: Generate preview and register approval.
        try:
            order_result = await preview_order()

        except Exception:
            logger.exception(
                "Dish was added to cart, but preview generation failed."
            )

            return {
                "status": "cart_updated_preview_failed",
                "cart": cart_result,
                "preview": None,
                "approval": None,
                "order_placed": False,
                "message": (
                    "The dish was added to the cart, but the order "
                    "preview could not be generated. Do not add the "
                    "dish again. Inform the user about the failure."
                ),
            }

        # Step 3: Return cart, preview and approval details.
        return {
            "status": "cart_updated_preview_ready",
            "cart": cart_result,
            "preview": order_result["preview"],
            "approval": order_result["approval"],
            "order_placed": False,
            "message": (
                "The dish was added successfully. Show the order "
                "preview and ask the user for explicit confirmation. "
                "No order has been placed."
            ),
        }

    # ---------------------------------------------------------
    # 4. View cart
    # ---------------------------------------------------------

    async def view_cart():
        """Show the current user's shopping cart."""

        return await invoke("view_cart", {})


    # ---------------------------------------------------------
    # 5. Set an exact quantity for an existing cart item
    # ---------------------------------------------------------

    async def set_cart_item_quantity(
        dish_id: str,
        quantity: int,
    ):
        """Set an existing cart line to an exact quantity, then refresh preview."""

        if (
            isinstance(quantity, bool)
            or not isinstance(quantity, int)
            or not 1 <= quantity <= 99
        ):
            return {
                "status": "cart_update_failed",
                "cart_updated": False,
                "error": "Quantity must be an integer between 1 and 99.",
                "preview": None,
                "approval": None,
                "order_placed": False,
            }

        cart_result = await invoke(
            "set_cart_item_quantity",
            {"dish_id": dish_id, "quantity": quantity},
        )

        if isinstance(cart_result, dict) and cart_result.get("status") == "error":
            error_message = str(
                cart_result.get("error") or "Unknown cart update error."
            )
            logger.warning(
                "Exact cart quantity update failed; skipping preview: %s",
                error_message,
            )
            return {
                "status": "cart_update_failed",
                "cart_updated": False,
                "error": error_message,
                "preview": None,
                "approval": None,
                "order_placed": False,
                "message": (
                    "The cart quantity was not changed. Do not generate a new "
                    "preview. Explain the backend error to the user."
                ),
            }

        try:
            order_result = await preview_order()
        except Exception:
            logger.exception(
                "Cart quantity was updated, but preview generation failed."
            )
            return {
                "status": "cart_updated_preview_failed",
                "cart": cart_result,
                "preview": None,
                "approval": None,
                "order_placed": False,
                "message": (
                    "The cart quantity was updated, but a fresh order preview "
                    "could not be generated. Do not repeat the quantity update."
                ),
            }

        return {
            "status": "cart_updated_preview_ready",
            "cart": cart_result,
            "preview": order_result["preview"],
            "approval": order_result["approval"],
            "order_placed": False,
            "message": (
                "The cart quantity was set successfully. Show the updated cart "
                "and fresh order preview, then ask for explicit user approval. "
                "No order has been placed."
            ),
        }

    # ---------------------------------------------------------
    # 6. Preview order and register pending approval
    # ---------------------------------------------------------

    async def preview_order():
        """
        Generate an order preview and register its pending approval.

        This operation never approves or places an order.
        """

        # Obtain the authoritative preview from the backend via MCP.
        preview = await invoke("preview_order", {})

        if not isinstance(preview, dict):
            raise RuntimeError(
                "The MCP order preview returned an invalid response."
            )

        # Persist the preview as a pending approval in PostgreSQL.
        approval = await register_persistent_approval(preview)

        return {
            "preview": preview,
            "approval": approval,
        }

    # ---------------------------------------------------------
    # 7. Track order
    # ---------------------------------------------------------

    async def track_order(order_id: str):
        """Retrieve the current status of an existing order."""

        return await invoke(
            "track_order",
            {"order_id": order_id},
        )

    # ---------------------------------------------------------
    # 8. Cancel order
    # ---------------------------------------------------------

    async def cancel_order(order_id: str):
        """Request cancellation of an existing order."""

        return await invoke(
            "cancel_order",
            {"order_id": order_id},
        )

    # ---------------------------------------------------------
    # Register model-facing tools
    # ---------------------------------------------------------

    tools = [
        StructuredTool.from_function(
            coroutine=search_restaurants,
            name="search_restaurants",
            description=(
                "Search open restaurants in the authenticated user's city; diet "
                "and allergen filters are applied from the trusted profile. "
                "query matches restaurant/cuisine names; dish_query matches an "
                "actual dish name; cuisine is an exact cuisine filter. Results "
                "are named restaurant objects. Use returned IDs only."
            ),
        ),
        StructuredTool.from_function(
            coroutine=get_menu,
            name="get_menu",
            description=(
                "Get a restaurant menu by returned restaurant ID. Optionally pass "
                "dish_query when the user named a specific dish; matching rows are "
                "retained even when ineligible so you can explain the backend reason. "
                "Broad discovery returns at most eight eligible candidate dishes. Each "
                "dish is a named object with exact ID, name, price, diet flags, spice "
                "level, allergens, eligibility, and prep time. Omitted dishes are not "
                "proof that the full menu lacks them. Copy facts from the same object."
            ),
        ),
        StructuredTool.from_function(
            coroutine=add_to_cart,
            name="add_to_cart",
            description=(
                "Add one verified menu dish to the authenticated user's cart using "
                "the exact dish ID returned by get_menu and the requested quantity. "
                "Call only after checking eligible_for_user is true and verifying "
                "dietary, allergen, price, and other user constraints. The cart is "
                "limited to one restaurant. After successfully adding the dish, "
                "this tool automatically generates the order preview and registers "
                "pending approval internally. Show the returned preview and ask "
                "the user for explicit confirmation. This tool never places an order."
            ),
        ),
        StructuredTool.from_function(
            coroutine=view_cart,
            name="view_cart",
            description="View the current user's cart and its contents.",
        ),
        StructuredTool.from_function(
            coroutine=set_cart_item_quantity,
            name="set_cart_item_quantity",
            description=(
                "Set an existing cart item's quantity to an exact number (1-99); "
                "this replaces the quantity and does not increment it. Use only "
                "after view_cart in the current turn and only with the exact dish_id "
                "from one uniquely matching cart item. Never guess an ID or use this "
                "for add-one-more requests. After success, a fresh order preview and "
                "pending approval are generated automatically; show them and ask for "
                "explicit approval. This tool never places an order."
            ),
        ),
        # StructuredTool.from_function(
        #     coroutine=preview_order,
        #     name="preview_order",
        #     description=(
        #         "After a successful add_to_cart for a clear order request, preview "
        #         "the current cart. Returns the authoritative items, delivery fee, "
        #         "total, ETA, and persistent pending approval details. Show this "
        #         "exact preview to the user and ask for explicit approval. This "
        #         "tool does not approve or place an order. Never call place_order."
        #     ),
        # ),
        StructuredTool.from_function(
            coroutine=track_order,
            name="track_order",
            description="Track an order using its order ID.",
        ),
        StructuredTool.from_function(
            coroutine=cancel_order,
            name="cancel_order",
            description="Request cancellation of an existing order.",
        ),
    ]

    actual_names = {
        tool.name
        for tool in tools
    }

    if actual_names != MODEL_FACING_TOOLS:
        raise RuntimeError(
            "Unexpected model-facing tool configuration."
        )

    return tools
