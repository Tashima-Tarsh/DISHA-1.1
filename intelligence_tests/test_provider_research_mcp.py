import asyncio
import pytest

mcp = pytest.importorskip("mcp", reason="provider MCP SDK not installed in project venv")
from gl_engine.provider_research_mcp import create_server


def test_provider_mcp_registers_bounded_tools():
    server = create_server()
    assert {tool.name for tool in asyncio.run(server.list_tools())} == {
        "cricket_provider_fixtures", "cricket_provider_competitions",
        "cricket_provider_fixture_detail", "cricket_provider_capabilities"}
    content = asyncio.run(server.call_tool("cricket_provider_capabilities", {}))
    assert "SportScore" in content[0].text


def test_provider_mcp_sportmonks_missing_token_is_explicit(monkeypatch):
    monkeypatch.delenv("SPORTMONKS_API_TOKEN", raising=False)
    content = asyncio.run(create_server().call_tool("cricket_provider_fixture_detail", {"fixture_id": 3}))
    assert "AUTHORIZATION_REQUIRED" in content[0].text
