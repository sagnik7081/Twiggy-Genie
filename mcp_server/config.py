"""Configuration for the Twiggy Genie MCP server."""

import os
from pathlib import Path

from dotenv import load_dotenv


# Project root directory
ROOT_DIR = Path(__file__).resolve().parents[1]

# Load environment variables from the project root
load_dotenv(ROOT_DIR / ".env")

# FastAPI backend configuration
BACKEND_API_URL = os.getenv(
    "BACKEND_API_URL",
    "http://127.0.0.1:8000",
).rstrip("/")

# MCP server configuration
MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "8001"))

MCP_SERVER_URL = os.getenv(
    "MCP_SERVER_URL",
    f"http://{MCP_HOST}:{MCP_PORT}/mcp",
).rstrip("/")