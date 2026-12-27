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

class _FakeApprovalResponse:
    is_success = True
    status_code = 200
    text = ""

    def json(self):
        return {
            "approval_id": "approval-test-id",
            "status": "pending_primary_approval",
        }


class _FakeApprovalClient:
    def __init__(self, *args, **kwargs):
        self.posts = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, path, json):
        self.posts.append((path, json))
        return _FakeApprovalResponse()


def test_set_cart_item_quantity_refreshes_preview_and_registers_approval(monkeypatch):
    called_tools = []

    async def fake_list_remote_tools(access_token):
        return [SimpleNamespace(name=name) for name in agent_tools.EXPECTED_MCP_TOOLS]

    async def fake_call_remote_tool(access_token, tool_name, arguments):
        called_tools.append((tool_name, arguments))
        if tool_name == "set_cart_item_quantity":
            assert arguments == {"dish_id": "D2125", "quantity": 1}
            return SimpleNamespace(
                is_error=False,
                content=[],
                structured_content={
                    "items": [{"dish_id": "D2125", "name": "Idli Sambar (Combo)", "quantity": 1}],
                    "item_count": 1,
                    "subtotal": "272.00",
                },
            )
        if tool_name == "preview_order":
            return SimpleNamespace(
                is_error=False,
                content=[],
                structured_content={
                    "confirmation_id": "confirmation-test-id",
                    "total_amount": "302.00",
                },
            )
        raise AssertionError(f"Unexpected MCP call: {tool_name}")

    fake_client = _FakeApprovalClient()
    monkeypatch.setattr(agent_tools, "list_remote_tools", fake_list_remote_tools)
    monkeypatch.setattr(agent_tools, "call_remote_tool", fake_call_remote_tool)
    monkeypatch.setattr(agent_tools.httpx2, "AsyncClient", lambda *a, **kw: fake_client)

    async def run_test():
        tools = await agent_tools.build_genie_tools(access_token="test-token")
        setter = next(tool for tool in tools if tool.name == "set_cart_item_quantity")
        return await setter.ainvoke({"dish_id": "D2125", "quantity": 1})

    result = asyncio.run(run_test())

    assert result["status"] == "cart_updated_preview_ready"
    assert result["cart"]["items"][0]["quantity"] == 1
    assert result["preview"]["confirmation_id"] == "confirmation-test-id"
    assert result["approval"]["status"] == "pending_primary_approval"
    assert result["order_placed"] is False
    assert [name for name, _ in called_tools] == ["set_cart_item_quantity", "preview_order"]
    assert fake_client.posts[0][0] == "/api/orders/approvals"
    assert fake_client.posts[0][1]["confirmation_id"] == "confirmation-test-id"


def test_set_cart_item_quantity_mcp_error_does_not_generate_preview(monkeypatch):
    called_tools = []

    async def fake_list_remote_tools(access_token):
        return [SimpleNamespace(name=name) for name in agent_tools.EXPECTED_MCP_TOOLS]

    async def fake_call_remote_tool(access_token, tool_name, arguments):
        called_tools.append(tool_name)
        return SimpleNamespace(
            is_error=True,
            content=[SimpleNamespace(text="Dish is not present in this cart")],
            structured_content=None,
        )

    monkeypatch.setattr(agent_tools, "list_remote_tools", fake_list_remote_tools)
    monkeypatch.setattr(agent_tools, "call_remote_tool", fake_call_remote_tool)

    async def run_test():
        tools = await agent_tools.build_genie_tools(access_token="test-token")
        setter = next(tool for tool in tools if tool.name == "set_cart_item_quantity")
        return await setter.ainvoke({"dish_id": "D2125", "quantity": 1})

    result = asyncio.run(run_test())

    assert result["status"] == "cart_update_failed"
    assert result["cart_updated"] is False
    assert result["preview"] is None
    assert result["approval"] is None
    assert result["order_placed"] is False
    assert called_tools == ["set_cart_item_quantity"]
