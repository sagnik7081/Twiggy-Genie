"""Bearer-token authentication for the Twiggy Genie MCP server."""

import httpx

from mcp.server.auth.provider import AccessToken, TokenVerifier

from mcp_server.config import BACKEND_API_URL


class TwiggyTokenVerifier(TokenVerifier):
    """Validate MCP bearer tokens using the existing Twiggy backend."""

    async def verify_token(self, token: str) -> AccessToken | None:
        """Return authenticated user information or None for an invalid token."""
        if not token or not token.strip():
            return None

        try:
            # Allow extra time for a sleeping Neon compute to resume.
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    f"{BACKEND_API_URL}/api/auth/me",
                    headers={"Authorization": f"Bearer {token}"},
                )
        except httpx.RequestError as exc:
            raise RuntimeError(
                "Unable to contact the Twiggy backend for token verification."
            ) from exc

        if response.status_code in (401, 403):
            return None

        if response.status_code != 200:
            raise RuntimeError(
                f"Token verification failed with backend status "
                f"{response.status_code}."
            )

        try:
            profile = response.json()
            user_id = str(profile["id"])
        except (ValueError, KeyError, TypeError) as exc:
            raise RuntimeError(
                "The backend returned an invalid user profile."
            ) from exc

        return AccessToken(
            token=token,
            client_id="twiggy-genie",
            scopes=["twiggy:tools"],
            subject=user_id,
        )
