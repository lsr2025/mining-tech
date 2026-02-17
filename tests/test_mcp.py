"""Tests for the MCP client and server communication."""

import sys

import pytest

from agents.mcp.client import MCPClient, MCPError
from agents.mcp.server import MCPServerStdio, MCPServerSse


class TestMCPServerConfig:
    def test_stdio_config(self):
        cfg = MCPServerStdio(command="python", args=["-m", "mcp_server"])
        assert cfg.type == "stdio"
        assert cfg.command == "python"
        assert cfg.args == ["-m", "mcp_server"]

    def test_stdio_config_defaults(self):
        cfg = MCPServerStdio(command="node")
        assert cfg.args == []
        assert cfg.env is None

    def test_sse_config(self):
        cfg = MCPServerSse(url="http://localhost:8080/sse")
        assert cfg.type == "sse"
        assert cfg.url == "http://localhost:8080/sse"
        assert cfg.headers == {}


class TestMCPClientStdio:
    """Integration tests that spawn the bundled mcp_server as a subprocess."""

    @pytest.fixture()
    def client(self):
        cfg = MCPServerStdio(
            command=sys.executable,
            args=["-m", "mcp_server"],
        )
        c = MCPClient(cfg)
        c.connect()
        yield c
        c.disconnect()

    def test_connect_and_list_tools(self, client: MCPClient):
        tools = client.list_tools()
        assert isinstance(tools, list)
        assert len(tools) >= 2
        names = {t["name"] for t in tools}
        assert "get_weather" in names
        assert "calculate" in names

    def test_call_get_weather(self, client: MCPClient):
        result = client.call_tool("get_weather", {"city": "London"})
        assert "London" in result
        assert "22°C" in result

    def test_call_calculate(self, client: MCPClient):
        result = client.call_tool("calculate", {"expression": "3 * 7"})
        assert result.strip() == "21"

    def test_call_calculate_error(self, client: MCPClient):
        with pytest.raises(MCPError, match="returned an error"):
            client.call_tool("calculate", {"expression": "import os"})

    def test_call_unknown_tool(self, client: MCPClient):
        with pytest.raises(MCPError, match="returned an error"):
            client.call_tool("nonexistent_tool", {})


class TestMCPClientSse:
    def test_sse_not_implemented(self):
        cfg = MCPServerSse(url="http://localhost:8080/sse")
        client = MCPClient(cfg)
        with pytest.raises(NotImplementedError, match="SSE"):
            client.connect()
