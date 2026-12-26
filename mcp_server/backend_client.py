"""HTTP client for communicating with the Twiggy Genie backend."""

import json
from typing import Any

import httpx

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.mcpserver.exceptions import ToolError

from mcp_server.config import BACKEND_API_URL


class BackendAPIError(Exception):
    """Raised when the Twiggy FastAPI backend returns an error."""

    def __init__(self, status_code: int, detail: Any):
        self.status_code = status_code
        self.detail = detail
        super().__init__(str(detail))


def current_bearer_token() -> str:
    """Get the verified bearer token for the current MCP request."""

    access_token = get_access_token()

    if access_token is None:
        raise ToolError(
            "Authentication required. Please connect using a valid Twiggy token."
        )

    return access_token.token


async def backend_request(
    method: str,
    path: str,
    token: str,
    params: dict[str, Any] | None = None,
    json_body: dict[str, Any] | None = None,
) -> Any:
    """Send an authenticated request to the Twiggy FastAPI backend."""

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }

    try:
        async with httpx.AsyncClient(
            base_url=BACKEND_API_URL,
            timeout=20.0,
        ) as client:

            response = await client.request(
                method=method,
                url=path,
                headers=headers,
                params=params,
                json=json_body,
            )

    except httpx.RequestError as exc:
        raise BackendAPIError(
            503,
            "Unable to connect to the Twiggy backend.",
        ) from exc

    try:
        response_data = response.json() if response.content else {}
    except ValueError:
        response_data = response.text

    if not response.is_success:
        detail = (
            response_data.get("detail", response_data)
            if isinstance(response_data, dict)
            else response_data
        )

        raise BackendAPIError(response.status_code, detail)

    return response_data