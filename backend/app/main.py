"""Twiggy Genie FastAPI application entry point.

The FastAPI app also mounts the authenticated MCP Streamable HTTP endpoint
at /mcp so the complete application can run as one Render web service.
"""

from __future__ import annotations

import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

# Make the repository root importable when Uvicorn starts from backend/.
PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from fastapi import FastAPI, status
from fastapi.staticfiles import StaticFiles
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy import text

from app.api.auth import router as auth_router
from app.api.cart import router as cart_router
from app.api.eval import router as eval_router
from app.api.genie import router as genie_router
from app.api.orders import router as orders_router
from app.api.restaurants import router as restaurants_router
from app.db.session import engine
from mcp_server.server import mcp as twiggy_mcp


def _csv_env(name: str) -> list[str]:
    """Read a comma-separated environment variable as trimmed values."""
    return [value.strip() for value in os.getenv(name, "").split(",") if value.strip()]


def _mcp_transport_security() -> TransportSecuritySettings:
    """Allow local development and the Render hostname without disabling checks."""
    allowed_hosts = [
        "localhost:*",
        "127.0.0.1:*",
        "[::1]:*",
    ]
    allowed_origins = [
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]

    render_hostname = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
    if render_hostname:
        allowed_hosts.extend([render_hostname, f"{render_hostname}:*"])
        allowed_origins.append(f"https://{render_hostname}")

    # Optional custom domains can be added in Render's environment settings.
    allowed_hosts.extend(_csv_env("MCP_ALLOWED_HOSTS"))
    allowed_origins.extend(_csv_env("MCP_ALLOWED_ORIGINS"))

    return TransportSecuritySettings(
        allowed_hosts=allowed_hosts,
        allowed_origins=allowed_origins,
    )


# streamable_http_app() creates the session manager. Because this app is mounted
# under FastAPI, the parent FastAPI lifespan must start that manager explicitly.
mcp_http_app = twiggy_mcp.streamable_http_app(
    streamable_http_path="/",
    transport_security=_mcp_transport_security(),
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Manage the MCP Streamable HTTP session manager for the app lifetime."""
    async with twiggy_mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API",
    description="Food commerce API and MCP-backed AI ordering platform.",
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(auth_router, prefix="/api/auth", tags=["Authentication"])
app.include_router(eval_router, prefix="/api/eval", tags=["Competition Evaluation"])
app.include_router(restaurants_router, prefix="/api/restaurants", tags=["Restaurants and Menus"])
app.include_router(cart_router, prefix="/api/cart", tags=["Cart"])
app.include_router(orders_router, prefix="/api/orders", tags=["Orders"])
app.include_router(genie_router, prefix="/api/genie", tags=["Genie Assistant"])


@app.get("/health", tags=["Health"], status_code=status.HTTP_200_OK)
def health_check() -> dict[str, str]:
    """Check both application availability and the PostgreSQL connection."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


# Mount MCP before the catch-all static frontend mount.
# The inner MCP route is mounted at "/", exposing the endpoint at /mcp/.
app.mount("/mcp", mcp_http_app, name="twiggy-mcp")

FRONTEND_DIR = PROJECT_ROOT / "frontend"
if FRONTEND_DIR.is_dir():
    app.mount(
        "/",
        StaticFiles(directory=str(FRONTEND_DIR), html=True),
        name="frontend",
    )
