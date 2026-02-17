"""Agent – orchestrates local tools and MCP server tools to answer queries."""

from __future__ import annotations

import logging
from typing import Any

from agents.mcp.client import MCPClient
from agents.mcp.server import MCPServerStdio, MCPServerSse
from agents.tools.base import BaseTool

logger = logging.getLogger(__name__)


class Agent:
    """A simple agent that can use both local tools and tools from MCP servers.

    Parameters
    ----------
    name:
        Human-readable name for the agent.
    system:
        System prompt that sets the agent's persona / instructions.
    tools:
        List of local :class:`BaseTool` instances.
    mcp_servers:
        List of MCP server configurations.  Each entry can be:
        * An :class:`MCPServerStdio` or :class:`MCPServerSse` dataclass, **or**
        * A plain ``dict`` with a ``"type"`` key (``"stdio"`` or ``"sse"``).
          Dicts are automatically converted to the corresponding dataclass.

    Example::

        agent = Agent(
            name="MyAgent",
            system="You are a helpful assistant.",
            tools=[ThinkTool()],
            mcp_servers=[
                {"type": "stdio", "command": "python", "args": ["-m", "mcp_server"]},
            ],
        )
        response = agent.run("Hello!")
    """

    def __init__(
        self,
        name: str,
        system: str = "You are a helpful assistant.",
        tools: list[BaseTool] | None = None,
        mcp_servers: list[MCPServerStdio | MCPServerSse | dict[str, Any]] | None = None,
    ) -> None:
        self.name = name
        self.system = system
        self.tools: list[BaseTool] = list(tools) if tools else []
        self._mcp_clients: list[MCPClient] = []
        self._mcp_tools: dict[str, MCPClient] = {}  # tool_name -> client

        # Normalise & store server configs
        self._server_configs: list[MCPServerStdio | MCPServerSse] = []
        for cfg in mcp_servers or []:
            self._server_configs.append(_normalize_server_config(cfg))

    # ------------------------------------------------------------------
    # Lifecycle helpers
    # ------------------------------------------------------------------

    def connect(self) -> None:
        """Connect to all configured MCP servers and discover their tools."""
        for cfg in self._server_configs:
            client = MCPClient(cfg)
            init_result = client.connect()
            logger.info("MCP server initialized: %s", init_result)

            self._mcp_clients.append(client)

            for tool in client.list_tools():
                tool_name = tool["name"]
                if tool_name in self._mcp_tools:
                    logger.warning(
                        "Duplicate MCP tool name '%s' – last server wins", tool_name,
                    )
                self._mcp_tools[tool_name] = client

    def disconnect(self) -> None:
        """Disconnect from all MCP servers."""
        for client in self._mcp_clients:
            try:
                client.disconnect()
            except Exception:
                logger.exception("Error disconnecting MCP client")
        self._mcp_clients.clear()
        self._mcp_tools.clear()

    # ------------------------------------------------------------------
    # Tool resolution
    # ------------------------------------------------------------------

    def available_tools(self) -> list[dict[str, Any]]:
        """Return tool schemas for all local + MCP tools."""
        schemas: list[dict[str, Any]] = []

        # Local tools
        for tool in self.tools:
            schemas.append(tool.to_schema())

        # MCP tools (from connected servers)
        for client in self._mcp_clients:
            for tool in client.list_tools():
                schemas.append({
                    "name": tool["name"],
                    "description": tool.get("description", ""),
                    "parameters": tool.get("inputSchema", {}),
                })

        return schemas

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> str:
        """Call a tool by name, routing to local or MCP as appropriate."""
        # Check local tools first
        for tool in self.tools:
            if tool.name == name:
                return tool.run(**(arguments or {}))

        # Then check MCP tools
        if name in self._mcp_tools:
            return self._mcp_tools[name].call_tool(name, arguments)

        raise ValueError(f"Unknown tool: {name}")

    # ------------------------------------------------------------------
    # Run
    # ------------------------------------------------------------------

    def run(self, prompt: str) -> str:
        """Execute a single-turn agent run.

        Connects to MCP servers (if not already connected), builds a
        context with the system prompt and user message, and returns
        a response.  In this minimal implementation the agent does **not**
        call an LLM – it demonstrates the tool-wiring and returns a
        summary of available capabilities.  Subclass or extend this method
        to integrate with an LLM provider.
        """
        auto_connected = False
        if self._server_configs and not self._mcp_clients:
            self.connect()
            auto_connected = True

        try:
            tools = self.available_tools()
            tool_names = [t["name"] for t in tools]

            response_lines = [
                f"[{self.name}] Received prompt: {prompt}",
                f"[{self.name}] System: {self.system}",
                f"[{self.name}] Available tools ({len(tools)}): {', '.join(tool_names)}",
            ]
            return "\n".join(response_lines)
        finally:
            if auto_connected:
                self.disconnect()

    # ------------------------------------------------------------------
    # Context manager
    # ------------------------------------------------------------------

    def __enter__(self) -> Agent:
        self.connect()
        return self

    def __exit__(self, *exc: Any) -> None:
        self.disconnect()


def _normalize_server_config(
    cfg: MCPServerStdio | MCPServerSse | dict[str, Any],
) -> MCPServerStdio | MCPServerSse:
    """Convert a dict config to the appropriate dataclass."""
    if isinstance(cfg, (MCPServerStdio, MCPServerSse)):
        return cfg

    server_type = cfg.get("type", "stdio")
    if server_type == "stdio":
        return MCPServerStdio(
            command=cfg["command"],
            args=cfg.get("args", []),
            env=cfg.get("env"),
        )
    elif server_type == "sse":
        return MCPServerSse(
            url=cfg["url"],
            headers=cfg.get("headers", {}),
        )
    else:
        raise ValueError(f"Unknown MCP server type: {server_type!r}")
