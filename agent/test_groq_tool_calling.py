"""Test Groq tool selection without executing MCP tools."""

import asyncio

import httpx2

from langchain_core.messages import HumanMessage, SystemMessage

from agent.llm import create_chat_model
from agent.tools import build_genie_tools
from mcp_server.config import BACKEND_API_URL


async def main():
    """Verify Groq can select and construct an MCP tool call."""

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

    print("Evaluation user created.")

    print("Building authenticated MCP tools...")

    tools = await build_genie_tools(access_token)

    print(f"LangChain tools available: {len(tools)}")

    print("Initializing Groq with tools...")

    llm = create_chat_model(tools)

    messages = [
        SystemMessage(
            content=(
                "You are Twiggy Genie, an intelligent food ordering "
                "assistant. You must use the available restaurant "
                "search tool when the user requests restaurant discovery. "
                "Never invent restaurant information."
            )
        ),
        HumanMessage(
            content=(
                "Find vegetarian restaurants in Bengaluru. "
                "Use search_restaurants with veg_only=true "
                "and limit=5. Call the tool now. "
                "Do not answer from memory."
            )
        ),
    ]

    print("Sending tool-selection request to Groq...")

    response = await llm.ainvoke(messages)

    tool_calls = response.tool_calls

    if not tool_calls:
        raise AssertionError(
            "Groq did not generate any tool calls."
        )

    print("\nGroq generated tool calls:")

    for call in tool_calls:
        print("Tool:", call["name"])
        print("Arguments:", call["args"])

    search_calls = [
        call
        for call in tool_calls
        if call["name"] == "search_restaurants"
    ]

    if not search_calls:
        raise AssertionError(
            "Groq did not select search_restaurants."
        )

    arguments = search_calls[0]["args"]

    if arguments.get("veg_only") is not True:
        raise AssertionError(
            "Expected veg_only=True in tool arguments."
        )

    if arguments.get("limit") != 5:
        raise AssertionError(
            "Expected limit=5 in tool arguments."
        )

    print("\nCorrect tool selected: search_restaurants")
    print("Vegetarian filter: VERIFIED")
    print("Result limit: VERIFIED")
    print("MCP tool execution: NOT PERFORMED")
    print("SUCCESS: Groq tool calling verified.")


if __name__ == "__main__":
    asyncio.run(main())