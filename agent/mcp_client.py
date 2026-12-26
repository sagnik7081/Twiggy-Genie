"""Authenticated MCP client for the Twiggy Genie agent."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from agent.config import get_agent_settings


@asynccontextmanager
async def authenticated_mcp_session(
    access_token: str,
) -> AsyncIterator[ClientSession]:
    """
    Open an authenticated MCP session for one user.

    The JWT is passed per session and is never stored globally.
    """

    if not access_token or not access_token.strip():
        raise ValueError("A valid user access token is required.")

    settings = get_agent_settings()

    timeout = httpx2.Timeout(
        30.0,
        read=300.0,
    )

    headers = {
        "Authorization": f"Bearer {access_token.strip()}"
    }

    async with httpx2.AsyncClient(
        headers=headers,
        timeout=timeout,
    ) as http_client:

        async with streamable_http_client(
            url=settings.mcp_server_url,
            http_client=http_client,
        ) as (read_stream, write_stream):

            async with ClientSession(
                read_stream,
                write_stream,
            ) as session:

                await session.initialize()

                yield session


async def list_remote_tools(access_token: str):
    """Discover the tools exposed by the authenticated MCP server."""

    async with authenticated_mcp_session(access_token) as session:
        result = await session.list_tools()
        return result.tools


async def call_remote_tool(
    access_token: str,
    tool_name: str,
    arguments: dict,
):
    """Execute an MCP tool using the current user's JWT."""

    async with authenticated_mcp_session(access_token) as session:
        return await session.call_tool(
            name=tool_name,
            arguments=arguments,
        )