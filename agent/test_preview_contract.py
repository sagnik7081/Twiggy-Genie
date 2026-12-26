"""Inspect the order preview returned through the Genie agent."""

import asyncio
from uuid import uuid4

import httpx2

from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver

from agent.graph import build_genie_graph
from agent.mcp_client import call_remote_tool
from mcp_server.config import BACKEND_API_URL


async def main():
    """Prepare a test cart and inspect its preview response."""

    print("Creating evaluation user...")

    async with httpx2.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{BACKEND_API_URL}/api/eval/token",
            json={
                "diet": "veg",
                "allergens": [],
                "city": "Bengaluru",
                "budget": 500,
            },
        )

        response.raise_for_status()
        access_token = response.json()["token"]

    print("Evaluation user created.")

    # Prepare a cart using a dish already tested through MCP.
    print("Preparing a test cart...")

    add_result = await call_remote_tool(
        access_token=access_token,
        tool_name="add_to_cart",
        arguments={
            "dish_id": "D2125",
            "quantity": 1,
        },
    )

    if add_result.is_error:
        raise RuntimeError(
            f"Could not prepare test cart: {add_result.content}"
        )

    print("Test cart prepared.")

    # Build a graph with an in-memory checkpoint.
    checkpointer = InMemorySaver()

    graph = await build_genie_graph(
        access_token=access_token,
        checkpointer=checkpointer,
    )

    config = {
        "configurable": {
            "thread_id": f"preview-test-{uuid4()}"
        },
        "recursion_limit": 10,
    }

    print("Requesting an order preview through Genie...")

    result = await graph.ainvoke(
        {
            "messages": [
                HumanMessage(
                    content=(
                        "Preview my current cart using preview_order. "
                        "Show the exact order details and confirmation "
                        "requirements. Do not place the order."
                    )
                )
            ]
        },
        config=config,
    )

    # Find the actual preview tool response in graph history.
    preview_messages = [
        message
        for message in result["messages"]
        if isinstance(message, ToolMessage)
        and message.name == "preview_order"
    ]

    if not preview_messages:
        raise AssertionError(
            "Genie did not execute preview_order."
        )

    preview_message = preview_messages[-1]

    print("\n========== PREVIEW TOOL RESPONSE ==========")

    print("\nTool name:")
    print(preview_message.name)

    print("\nContent type:")
    print(type(preview_message.content).__name__)

    print("\nContent:")
    print(preview_message.content)

    print("\nArtifact:")
    print(getattr(preview_message, "artifact", None))

    print("\n===========================================")

    if not preview_message.content:
        raise AssertionError(
            "Preview tool returned empty content."
        )

    print("\nPreview tool execution: VERIFIED")
    print("Preview response captured: VERIFIED")
    print("Order placement: NOT PERFORMED")
    print("SUCCESS: Preview response inspection completed.")


if __name__ == "__main__":
    asyncio.run(main())