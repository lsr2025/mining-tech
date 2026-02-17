"""Tests for the Agent class."""

import sys

import pytest

from agents.agent import Agent, _normalize_server_config
from agents.mcp.server import MCPServerStdio, MCPServerSse
from agents.tools.think import ThinkTool


class TestNormalizeServerConfig:
    def test_passthrough_stdio(self):
        cfg = MCPServerStdio(command="python", args=["-m", "mcp_server"])
        assert _normalize_server_config(cfg) is cfg

    def test_passthrough_sse(self):
        cfg = MCPServerSse(url="http://localhost:8080/sse")
        assert _normalize_server_config(cfg) is cfg

    def test_dict_stdio(self):
        cfg = _normalize_server_config({
            "type": "stdio",
            "command": "python",
            "args": ["-m", "mcp_server"],
        })
        assert isinstance(cfg, MCPServerStdio)
        assert cfg.command == "python"
        assert cfg.args == ["-m", "mcp_server"]

    def test_dict_sse(self):
        cfg = _normalize_server_config({
            "type": "sse",
            "url": "http://localhost:8080/sse",
        })
        assert isinstance(cfg, MCPServerSse)
        assert cfg.url == "http://localhost:8080/sse"

    def test_dict_defaults_to_stdio(self):
        cfg = _normalize_server_config({"command": "node"})
        assert isinstance(cfg, MCPServerStdio)

    def test_unknown_type_raises(self):
        with pytest.raises(ValueError, match="Unknown MCP server type"):
            _normalize_server_config({"type": "websocket", "url": "ws://localhost"})


class TestAgentLocalTools:
    def test_agent_with_no_tools(self):
        agent = Agent(name="Empty", system="test")
        assert agent.available_tools() == []

    def test_agent_with_local_tools(self):
        agent = Agent(name="Thinker", tools=[ThinkTool()])
        tools = agent.available_tools()
        assert len(tools) == 1
        assert tools[0]["name"] == "think"

    def test_call_local_tool(self):
        agent = Agent(name="Thinker", tools=[ThinkTool()])
        result = agent.call_tool("think", {"thought": "testing"})
        assert result == "testing"

    def test_call_unknown_tool_raises(self):
        agent = Agent(name="Empty")
        with pytest.raises(ValueError, match="Unknown tool"):
            agent.call_tool("nope")

    def test_run_local_only(self):
        agent = Agent(name="Thinker", system="Be helpful.", tools=[ThinkTool()])
        response = agent.run("Hello")
        assert "Thinker" in response
        assert "think" in response
        assert "Hello" in response


class TestAgentWithMCPServer:
    """Integration tests that spawn the bundled MCP server."""

    @pytest.fixture()
    def agent(self):
        a = Agent(
            name="MCPAgent",
            system="You are a helpful assistant.",
            tools=[ThinkTool()],
            mcp_servers=[
                {
                    "type": "stdio",
                    "command": sys.executable,
                    "args": ["-m", "mcp_server"],
                },
            ],
        )
        yield a
        a.disconnect()

    def test_run_with_mcp(self, agent: Agent):
        response = agent.run("Tell me about the weather")
        assert "MCPAgent" in response
        # Should list both local and MCP tools
        assert "think" in response
        assert "get_weather" in response
        assert "calculate" in response

    def test_context_manager(self):
        with Agent(
            name="CMAgent",
            tools=[ThinkTool()],
            mcp_servers=[
                MCPServerStdio(
                    command=sys.executable,
                    args=["-m", "mcp_server"],
                ),
            ],
        ) as agent:
            tools = agent.available_tools()
            names = {t["name"] for t in tools}
            assert "think" in names
            assert "get_weather" in names
            assert "calculate" in names

    def test_call_mcp_tool_via_agent(self, agent: Agent):
        agent.connect()
        result = agent.call_tool("get_weather", {"city": "Paris"})
        assert "Paris" in result

    def test_call_local_tool_via_agent(self, agent: Agent):
        agent.connect()
        result = agent.call_tool("think", {"thought": "ok"})
        assert result == "ok"
