import asyncio
from types import SimpleNamespace

from agent import tools as agent_tools


def test_add_to_cart_mcp_error_skips_preview(monkeypatch):
    called_tools = []

    async def fake_list_remote_tools(access_token):
        return [
            SimpleNamespace(name=name)
            for name in agent_tools.EXPECTED_MCP_TOOLS
        ]

    async def fake_call_remote_tool(
        access_token,
        tool_name,
        arguments,
    ):
        called_tools.append(tool_name)

        if tool_name == "add_to_cart":
            return SimpleNamespace(
                is_error=True,
                content=[
                    SimpleNamespace(
                        text="Invalid dish ID: dish_001"
                    )
                ],
                structured_content=None,
            )

        raise AssertionError(
            f"Unexpected MCP tool call: {tool_name}"
        )

    monkeypatch.setattr(
        agent_tools,
        "list_remote_tools",
        fake_list_remote_tools,
    )

    monkeypatch.setattr(
        agent_tools,
        "call_remote_tool",
        fake_call_remote_tool,
    )

    async def run_test():
        tools = await agent_tools.build_genie_tools(
            access_token="test-token"
        )

        add_tool = next(
            tool for tool in tools
            if tool.name == "add_to_cart"
        )

        return await add_tool.ainvoke({
            "dish_id": "dish_001",
            "quantity": 1,
        })

    result = asyncio.run(run_test())

    assert result["status"] == "cart_update_failed"
    assert result["cart_updated"] is False
    assert result["preview"] is None
    assert result["approval"] is None
    assert result["order_placed"] is False

    assert called_tools == ["add_to_cart"]
    assert "preview_order" not in called_tools