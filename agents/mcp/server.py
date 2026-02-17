"""MCP server configuration types."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class MCPServerStdio:
    """Configuration for an MCP server accessed over stdio.

    The agent spawns the server as a subprocess and communicates via
    JSON-RPC 2.0 messages on stdin/stdout.
    """

    command: str
    args: list[str] = field(default_factory=list)
    env: dict[str, str] | None = None

    @property
    def type(self) -> str:
        return "stdio"


@dataclass(frozen=True)
class MCPServerSse:
    """Configuration for an MCP server accessed over HTTP Server-Sent Events."""

    url: str
    headers: dict[str, str] = field(default_factory=dict)

    @property
    def type(self) -> str:
        return "sse"
