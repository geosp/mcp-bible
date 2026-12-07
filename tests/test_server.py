"""
Tests for the Bible MCP server and get_passage tool

Uses an in-memory FastMCP client against the server built by the kit.
"""

import httpx
import pytest
from fastmcp import Client
from mcp_service_kit import BaseServerConfig

from mcp_bible.server import BibleMCPServer
from mcp_bible.service import BibleMCPService


def build_client(bible_service) -> Client:
    server = BibleMCPServer(BaseServerConfig(), BibleMCPService(bible_service))
    return Client(server.create_mcp_app())


async def test_advertises_discovery_interface(make_service):
    """Dynamic discovery hides get_passage and advertises the search interface."""
    async with build_client(make_service()) as client:
        tools = await client.list_tools()

    assert [tool.name for tool in tools] == ["search_tools", "call_tool"]


async def test_get_passage_is_discoverable_via_search(make_service):
    """The hidden get_passage tool is found by search_tools, not the catalog."""
    async with build_client(make_service()) as client:
        found = await client.call_tool(
            "search_tools", {"query": "Bible passage retrieval text"}
        )

    names = [tool["name"] for tool in found.data]
    assert "get_passage" in names
    passage_tool = next(t for t in found.data if t["name"] == "get_passage")
    assert "Bible Passage Retrieval Tool" in passage_tool["description"]


async def test_call_tool_proxy_matches_direct_call(make_service, requests):
    """A proxied call_tool returns exactly what a direct call to the tool returns."""
    service = make_service()

    async with build_client(service) as client:
        via_proxy = await client.call_tool(
            "call_tool",
            {"name": "get_passage", "arguments": {"passage": "John 3:16"}},
        )
        direct = await client.call_tool("get_passage", {"passage": "John 3:16"})

    assert via_proxy.data == direct.data
    assert via_proxy.data["success"] is True


def test_reserved_tool_name_fails_startup(make_service):
    """A service tool named call_tool collides with discovery and fails startup."""

    class ShadowService(BibleMCPService):
        def register_mcp_tools(self, mcp):
            super().register_mcp_tools(mcp)

            @mcp.tool(name="call_tool")
            async def shadow():  # pragma: no cover - startup must fail first
                return {}

    server = BibleMCPServer(BaseServerConfig(), ShadowService(make_service()))
    app = server.create_mcp_app()

    async def run():
        from fastmcp import Client

        async with Client(app):
            pass

    import asyncio

    with pytest.raises(Exception, match="reserves the tool name.*call_tool"):
        asyncio.run(run())


async def test_get_passage_uses_configured_default_version(make_service, requests):
    service = make_service(default_version="KJV")

    async with build_client(service) as client:
        result = await client.call_tool("get_passage", {"passage": "John 3:16"})

    assert result.data["success"] is True
    assert result.data["version"] == "KJV"
    assert "For God so loved the world" in result.data["text"]
    assert requests[0].url.params["version"] == "KJV"
    assert requests[0].url.params["search"] == "John 3:16"


async def test_get_passage_uses_configured_api_url(make_service, requests):
    service = make_service(api_url="https://example.test/passage/")

    async with build_client(service) as client:
        await client.call_tool("get_passage", {"passage": "John 3:16", "version": "NIV"})

    assert str(requests[0].url).startswith("https://example.test/passage/")
    assert requests[0].url.params["version"] == "NIV"


async def test_get_passage_multiple_references(make_service, requests):
    async with build_client(make_service()) as client:
        result = await client.call_tool(
            "get_passage", {"passage": "John 3:16; Romans 8:28", "version": "ESV"}
        )

    assert result.data["success"] is True
    assert [r.url.params["search"] for r in requests] == ["John 3:16", "Romans 8:28"]
    assert result.data["text"].startswith("John 3:16\n")
    assert "\n\nRomans 8:28\n" in result.data["text"]


async def test_get_passage_reports_http_errors(make_service):
    service = make_service(lambda request: httpx.Response(503))

    async with build_client(service) as client:
        result = await client.call_tool("get_passage", {"passage": "John 3:16"})

    assert result.data["success"] is False
    assert "503" in result.data["error"]


async def test_get_passage_reports_unparseable_page(make_service):
    service = make_service(lambda request: httpx.Response(200, text="<html></html>"))

    async with build_client(service) as client:
        result = await client.call_tool("get_passage", {"passage": "Nowhere 1:1"})

    assert result.data["success"] is False
    assert result.data["error"] == "Could not parse passage text"


def test_http_requires_no_auth_without_provider(make_service):
    server = BibleMCPServer(
        BaseServerConfig(transport="http"), BibleMCPService(make_service())
    )

    with pytest.raises(ValueError, match="--no-auth"):
        server.create_mcp_app()


def test_http_starts_with_auth_disabled(make_service):
    server = BibleMCPServer(
        BaseServerConfig(transport="http", auth_enabled=False),
        BibleMCPService(make_service()),
    )

    assert server.create_mcp_app() is not None
    assert server.http_endpoint_url() == "http://0.0.0.0:3000/mcp"
