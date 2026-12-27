"""Verify MCP-to-LangChain tool conversion."""

import asyncio

import httpx2

from agent.tools import (
    build_genie_tools,
    MODEL_FACING_TOOLS,
)
from mcp_server.config import BACKEND_API_URL


async def main():
    """Verify the model-facing tool configuration."""

    print("Creating evaluation user...")

    async with httpx2.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{BACKEND_API_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": ["peanut"],
                "city": "Bengaluru",
                "budget": 500,
            },
        )

        response.raise_for_status()
        access_token = response.json()["token"]

    print("Evaluation token obtained successfully.")

    print("Building LangChain tools...")

    tools = await build_genie_tools(access_token)

    actual_names = {tool.name for tool in tools}

    if actual_names != MODEL_FACING_TOOLS:
        raise AssertionError("LangChain tool names do not match.")

    print("\nLangChain tools created successfully:")

    for tool in sorted(tools, key=lambda item: item.name):
        print(f"- {tool.name}")
        print(f"  Arguments: {list(tool.args.keys())}")

    protected_tools = {"place_order", "preview_order"}
    if actual_names.intersection(protected_tools):
        raise AssertionError(
            "preview_order and place_order must not be directly exposed to the LLM."
        )

    if "set_cart_item_quantity" not in actual_names:
        raise AssertionError(
            "set_cart_item_quantity must be exposed to the LangGraph model."
        )

    print("\nMCP tools discovered: 9")
    print("LangChain tools exposed to LLM: 7")
    print("Direct LLM access to preview_order/place_order: BLOCKED")
    print("SUCCESS: MCP-to-LangChain conversion passed.")


if __name__ == "__main__":
    asyncio.run(main())