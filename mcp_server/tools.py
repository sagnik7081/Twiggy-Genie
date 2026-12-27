"""Nine authenticated food-commerce tools for Twiggy Genie."""

import re
from typing import Any
from uuid import UUID

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from mcp_server.backend_client import (
    BackendAPIError,
    backend_request,
    current_bearer_token,
)


async def _call_backend(
    method: str,
    path: str,
    *,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
) -> Any:
    """Call FastAPI using the authenticated MCP caller's token."""

    token = current_bearer_token()

    try:
        return await backend_request(
            method=method,
            path=path,
            token=token,
            params=params,
            json_body=json_body,
        )
    except BackendAPIError as exc:
        raise ToolError(
            f"Twiggy backend error ({exc.status_code}): {exc.detail}"
        ) from exc


def _validate_id(value: str, pattern: str, label: str) -> str:
    """Validate catalog or UUID identifiers before building API paths."""

    if not re.fullmatch(pattern, value):
        raise ToolError(f"Invalid {label}: {value}")

    return value


def register_tools(server: MCPServer) -> None:
    """Register all nine Twiggy Genie MCP tools."""

    # 1. Search restaurants
    @server.tool()
    async def search_restaurants(
        query: str | None = None,
        dish_query: str | None = None,
        cuisine: str | None = None,
        min_rating: float = 0.0,
        max_dish_price: float | None = None,
        max_eta_minutes: int | None = None,
        veg_only: bool = False,
        limit: int = 20,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Find open restaurants in the authenticated user's profile city.

        The query argument matches restaurant names or cuisine names only.
        The dish_query argument searches actual menu dish names.

        Diet and allergen restrictions are automatically applied from
        the authenticated user's profile.

        Price and delivery-time filters apply to compatible dishes.
        """

        if not 0 <= min_rating <= 5:
            raise ToolError("min_rating must be between 0 and 5.")

        if max_dish_price is not None and max_dish_price < 0:
            raise ToolError("max_dish_price cannot be negative.")

        if max_eta_minutes is not None and not 1 <= max_eta_minutes <= 240:
            raise ToolError("max_eta_minutes must be between 1 and 240.")

        if not 1 <= limit <= 100 or offset < 0:
            raise ToolError("Invalid pagination values.")

        params = {
            "query": query,
            "dish_query": dish_query,
            "cuisine": cuisine,
            "min_rating": min_rating,
            "max_dish_price": max_dish_price,
            "max_eta_minutes": max_eta_minutes,
            "veg_only": veg_only,
            "limit": limit,
            "offset": offset,
        }

        params = {
            key: value
            for key, value in params.items()
            if value is not None
        }

        return await _call_backend(
            "GET",
            "/api/restaurants",
            params=params,
        )

    # 2. Get menu
    @server.tool()
    async def get_menu(restaurant_id: str) -> dict[str, Any]:
        """Get a restaurant's menu with dietary and allergen eligibility."""

        restaurant_id = _validate_id(
            restaurant_id,
            r"R\d{3}",
            "restaurant ID",
        )

        return await _call_backend(
            "GET",
            f"/api/restaurants/{restaurant_id}/menu",
        )

    # 3. Add to cart
    @server.tool()
    async def add_to_cart(
        dish_id: str,
        quantity: int = 1,
    ) -> dict[str, Any]:
        """Add a dish to the authenticated user's cart.

        The backend enforces restaurant, availability, dietary,
        allergen, and quantity restrictions.
        """

        dish_id = _validate_id(
            dish_id,
            r"D\d{4}",
            "dish ID",
        )

        if not 1 <= quantity <= 99:
            raise ToolError("Quantity must be between 1 and 99.")

        return await _call_backend(
            "POST",
            "/api/cart/items",
            json_body={
                "dish_id": dish_id,
                "quantity": quantity,
            },
        )

    # 4. View cart
    @server.tool()
    async def view_cart() -> dict[str, Any]:
        """View the authenticated user's current shopping cart."""

        return await _call_backend(
            "GET",
            "/api/cart",
        )

    # 5. Set exact cart-item quantity
    @server.tool()
    async def set_cart_item_quantity(
        dish_id: str,
        quantity: int,
    ) -> dict[str, Any]:
        """Set an existing cart line to an exact quantity.

        Unlike add_to_cart, this replaces the current quantity rather than
        incrementing it. The authenticated backend revalidates the item and
        profile, then increments the cart version.
        """

        dish_id = _validate_id(
            dish_id,
            r"D\d{4}",
            "dish ID",
        )

        if isinstance(quantity, bool) or not isinstance(quantity, int) or not 1 <= quantity <= 99:
            raise ToolError("Quantity must be an integer between 1 and 99.")

        return await _call_backend(
            "PATCH",
            f"/api/cart/items/{dish_id}",
            json_body={"quantity": quantity},
        )

    # 6. Preview order
    @server.tool()
    async def preview_order() -> dict[str, Any]:
        """Validate the cart and generate an order preview.

        Returns the total, delivery estimate, confirmation ID,
        expiration time, and any additional approval requirement.
        This tool does not place an order.
        """

        return await _call_backend(
            "POST",
            "/api/orders/preview",
        )

    # 7. Place order
    @server.tool()
    async def place_order(
        approval_id: str,
        additional_confirmation: bool = False,
    ) -> dict[str, Any]:
        """Place an order using a persistent backend-verified approval.

        The approval must belong to the authenticated user and must
        have all required approval stages completed.

        Orders above ₹2,000 require a separately recorded additional
        approval in the backend.
        """

        try:
            UUID(approval_id)
        except ValueError as exc:
            raise ToolError("Invalid order approval ID.") from exc

        return await _call_backend(
            "POST",
            "/api/orders/place",
            json_body={
                "approval_id": approval_id,
                "additional_confirmation": additional_confirmation,
            },
        )

    # 8. Track order
    @server.tool()
    async def track_order(order_id: str) -> dict[str, Any]:
        """Track an order and retrieve its current delivery status."""

        try:
            UUID(order_id)
        except ValueError as exc:
            raise ToolError("Invalid order ID.") from exc

        return await _call_backend(
            "GET",
            f"/api/orders/{order_id}",
        )

    # 9. Cancel order
    @server.tool()
    async def cancel_order(order_id: str) -> dict[str, Any]:
        """Request cancellation of an order.

        The backend checks whether the order is still eligible for
        cancellation and returns the updated order status.
        """

        try:
            UUID(order_id)
        except ValueError as exc:
            raise ToolError("Invalid order ID.") from exc

        return await _call_backend(
            "POST",
            f"/api/orders/{order_id}/cancel",
        )