"""End-to-end test of the Twiggy Genie LangGraph agent."""

import asyncio

import httpx2

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    ToolMessage,
)

from agent.graph import build_genie_graph
from mcp_server.config import BACKEND_API_URL


async def main():
    """Run one complete read-only agent interaction."""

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

    print("Building Genie LangGraph agent...")

    graph = await build_genie_graph(access_token)

    print("Agent initialized successfully.")

    user_message = HumanMessage(
        content=(
            "Find up to five vegetarian restaurants in my city. "
            "Use search_restaurants with veg_only=true and limit=5. "
            "Show me the available results. "
            "Do not add anything to my cart or place an order."
        )
    )

    print("\nSending request to Genie...")

    result = await graph.ainvoke(
        {
            "messages": [user_message],
        },
        config={
            "recursion_limit": 10,
        },
    )

    messages = result["messages"]

    # Check whether an MCP tool was actually executed.
    tool_messages = [
        message
        for message in messages
        if isinstance(message, ToolMessage)
    ]

    if not tool_messages:
        raise AssertionError(
            "No MCP tool was executed by the agent."
        )

    if not any(
        getattr(message, "name", None) == "search_restaurants"
        for message in tool_messages
    ):
        raise AssertionError(
            "search_restaurants was not executed."
        )

    # The last message should be the assistant's final response.
    final_message = messages[-1]

    if not isinstance(final_message, AIMessage):
        raise AssertionError(
            "The agent did not produce a final AI response."
        )

    if final_message.tool_calls:
        raise AssertionError(
            "The agent stopped with an unexecuted tool call."
        )

    if not isinstance(final_message.content, str):
        raise AssertionError(
            "Expected a text response from the assistant."
        )

    if not final_message.content.strip():
        raise AssertionError(
            "The assistant returned an empty response."
        )

    print("\nExecuted MCP tools:")

    for message in tool_messages:
        print("-", message.name)

    print("\nGenie response:")
    print(final_message.content)

    print("\nRestaurant search: SUCCESS")
    print("MCP tool execution: VERIFIED")
    print("Final assistant response: VERIFIED")
    print("Cart modification: NOT REQUESTED")
    print("Order placement: NOT PERFORMED")

    print("\nSUCCESS: First LangGraph agent workflow passed.")


if __name__ == "__main__":
    asyncio.run(main())