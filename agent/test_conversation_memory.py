"""Test multi-turn conversation memory in Twiggy Genie."""

import asyncio
from uuid import uuid4

import httpx2

from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver

from agent.graph import build_genie_graph
from mcp_server.config import BACKEND_API_URL


async def main():
    """Verify that Genie remembers information across messages."""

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

    # One shared checkpoint manager for this test.
    checkpointer = InMemorySaver()

    print("Initializing Genie with conversation memory...")

    graph = await build_genie_graph(
        access_token=access_token,
        checkpointer=checkpointer,
    )

    # Each conversation must have its own unique thread ID.
    config = {
        "configurable": {
            "thread_id": f"memory-test-{uuid4()}"
        },
        "recursion_limit": 10,
    }

    # -----------------------------------------------------
    # FIRST MESSAGE
    # -----------------------------------------------------

    print("\nFIRST MESSAGE")

    first_message = HumanMessage(
        content=(
            "For this conversation, remember that my "
            "preferred cuisine is South Indian and my city "
            "is Bengaluru. Do not call any tools. "
            "Just acknowledge this information."
        )
    )

    first_result = await graph.ainvoke(
        {
            "messages": [first_message]
        },
        config=config,
    )

    print(
        "Genie:",
        first_result["messages"][-1].content,
    )

    # -----------------------------------------------------
    # SECOND MESSAGE
    # -----------------------------------------------------

    print("\nSECOND MESSAGE")

    second_message = HumanMessage(
        content=(
            "What cuisine do I prefer and which city did "
            "I mention? Answer using our previous conversation. "
            "Do not call any tools."
        )
    )

    second_result = await graph.ainvoke(
        {
            "messages": [second_message]
        },
        config=config,
    )

    final_response = second_result["messages"][-1].content

    print("Genie:", final_response)

    # -----------------------------------------------------
    # VERIFY MEMORY
    # -----------------------------------------------------

    response_text = str(final_response).lower()

    if "south indian" not in response_text:
        raise AssertionError(
            "Genie did not remember the preferred cuisine."
        )

    if "bengaluru" not in response_text:
        raise AssertionError(
            "Genie did not remember the user's city."
        )

    print("\nConversation memory: VERIFIED")
    print("Preferred cuisine recall: VERIFIED")
    print("City recall: VERIFIED")
    print("SUCCESS: Multi-turn conversation memory passed.")


if __name__ == "__main__":
    asyncio.run(main())