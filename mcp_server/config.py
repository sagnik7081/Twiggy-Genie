"""Configuration for the Twiggy Genie MCP server and agent."""

import os
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")

# Render provides RENDER_EXTERNAL_URL automatically for deployed web services.
# In production the API and MCP endpoint share the same public service URL.
RENDER_EXTERNAL_URL = os.getenv("RENDER_EXTERNAL_URL", "").strip().rstrip("/")

BACKEND_API_URL = os.getenv(
    "BACKEND_API_URL",
    RENDER_EXTERNAL_URL or "http://127.0.0.1:8000",
).strip().rstrip("/")

# MCP_HOST/MCP_PORT are retained for the optional standalone local MCP process.
MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "8001"))

_default_mcp_url = (
    f"{RENDER_EXTERNAL_URL}/mcp/"
    if RENDER_EXTERNAL_URL
    else f"http://{MCP_HOST}:{MCP_PORT}/mcp"
)
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", _default_mcp_url).strip()
