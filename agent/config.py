"""Configuration for the Twiggy Genie AI agent."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from mcp_server.config import MCP_SERVER_URL as DEFAULT_MCP_SERVER_URL


# Project root directory
ROOT_DIR = Path(__file__).resolve().parents[1]

# Load environment variables from the project root
load_dotenv(ROOT_DIR / ".env")


@dataclass(frozen=True)
class AgentSettings:
    """Settings required to initialize the Genie agent."""

    groq_api_key: str
    groq_model: str
    mcp_server_url: str


def get_agent_settings() -> AgentSettings:
    """Load and validate the agent configuration."""

    api_key = os.getenv("GROQ_API_KEY", "").strip()

    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is missing. Add your Groq API key "
            "to the project root .env file."
        )

    model = os.getenv(
        "GROQ_MODEL",
        "llama-3.3-70b-versatile",
    ).strip()

    mcp_url = os.getenv(
        "MCP_SERVER_URL",
        DEFAULT_MCP_SERVER_URL,
    ).strip().rstrip("/")

    if not model:
        raise RuntimeError("GROQ_MODEL cannot be empty.")

    if not mcp_url:
        raise RuntimeError("MCP_SERVER_URL cannot be empty.")

    return AgentSettings(
        groq_api_key=api_key,
        groq_model=model,
        mcp_server_url=mcp_url,
    )