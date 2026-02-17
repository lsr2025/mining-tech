"""MCP client – manages the lifecycle of an MCP server subprocess and
provides methods for tool discovery and invocation via JSON-RPC 2.0.
"""

from __future__ import annotations

import json
import logging
import subprocess
import threading
from typing import Any

from agents.mcp.server import MCPServerSse, MCPServerStdio

logger = logging.getLogger(__name__)

_JSONRPC_VERSION = "2.0"
_MCP_PROTOCOL_VERSION = "2024-11-05"


class MCPError(Exception):
    """Raised when an MCP JSON-RPC call returns an error."""


class MCPClient:
    """Client that connects to a single MCP server and exposes its tools.

    Currently supports the **stdio** transport (spawns a subprocess).
    SSE transport raises ``NotImplementedError`` – it can be added later.

    Usage::

        client = MCPClient(MCPServerStdio(command="python", args=["-m", "mcp_server"]))
        client.connect()
        tools = client.list_tools()
        result = client.call_tool("my_tool", {"arg": "value"})
        client.disconnect()
    """

    def __init__(self, server: MCPServerStdio | MCPServerSse) -> None:
        self._server = server
        self._process: subprocess.Popen[bytes] | None = None
        self._request_id: int = 0
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def connect(self) -> dict[str, Any]:
        """Start the server process and perform the MCP ``initialize`` handshake.

        Returns the server's ``initialize`` result (capabilities, etc.).
        """
        if isinstance(self._server, MCPServerSse):
            raise NotImplementedError("SSE transport is not yet supported")

        env = None
        if self._server.env:
            import os
            env = {**os.environ, **self._server.env}

        self._process = subprocess.Popen(
            [self._server.command, *self._server.args],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
        )

        # Perform the initialize handshake
        init_result = self._send_request("initialize", {
            "protocolVersion": _MCP_PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "mining-tech-agent", "version": "0.1.0"},
        })

        # Send the initialized notification (no response expected)
        self._send_notification("notifications/initialized", {})

        logger.info(
            "Connected to MCP server: %s %s",
            self._server.command,
            " ".join(self._server.args),
        )
        return init_result

    def disconnect(self) -> None:
        """Terminate the server subprocess."""
        if self._process is not None:
            try:
                self._process.stdin.close()  # type: ignore[union-attr]
            except OSError:
                pass
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
                self._process.wait(timeout=5)
            self._process = None
            logger.info("Disconnected from MCP server")

    # ------------------------------------------------------------------
    # Tool operations
    # ------------------------------------------------------------------

    def list_tools(self) -> list[dict[str, Any]]:
        """Return the list of tools exposed by the server.

        Each tool is a dict with ``name``, ``description``, and
        ``inputSchema`` keys.
        """
        result = self._send_request("tools/list", {})
        return result.get("tools", [])

    def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> str:
        """Invoke a tool on the server and return the text result.

        Raises :class:`MCPError` if the server signals ``isError``.
        """
        result = self._send_request("tools/call", {
            "name": name,
            "arguments": arguments or {},
        })

        if result.get("isError"):
            content_text = _extract_text(result.get("content", []))
            raise MCPError(f"Tool '{name}' returned an error: {content_text}")

        return _extract_text(result.get("content", []))

    # ------------------------------------------------------------------
    # JSON-RPC transport (stdio)
    # ------------------------------------------------------------------

    def _next_id(self) -> int:
        with self._lock:
            self._request_id += 1
            return self._request_id

    def _send_request(self, method: str, params: dict[str, Any]) -> dict[str, Any]:
        """Send a JSON-RPC request and return the result."""
        msg = {
            "jsonrpc": _JSONRPC_VERSION,
            "id": self._next_id(),
            "method": method,
            "params": params,
        }
        self._write_message(msg)
        response = self._read_message()

        if "error" in response:
            err = response["error"]
            raise MCPError(f"RPC error {err.get('code')}: {err.get('message')}")

        return response.get("result", {})

    def _send_notification(self, method: str, params: dict[str, Any]) -> None:
        """Send a JSON-RPC notification (no id, no response)."""
        msg = {
            "jsonrpc": _JSONRPC_VERSION,
            "method": method,
            "params": params,
        }
        self._write_message(msg)

    def _write_message(self, msg: dict[str, Any]) -> None:
        """Encode and write a JSON-RPC message to the subprocess stdin."""
        assert self._process and self._process.stdin
        body = json.dumps(msg).encode("utf-8")
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        self._process.stdin.write(header + body)
        self._process.stdin.flush()

    def _read_message(self) -> dict[str, Any]:
        """Read a single JSON-RPC message from the subprocess stdout.

        Skips notifications (messages without an ``id``) since we only
        expect request-response pairs here.
        """
        assert self._process and self._process.stdout

        while True:
            # Read headers until blank line
            content_length = self._read_headers()
            body = self._process.stdout.read(content_length)
            if not body:
                raise MCPError("Server closed the connection unexpectedly")
            msg = json.loads(body.decode("utf-8"))

            # Skip unsolicited notifications from the server
            if "id" not in msg:
                logger.debug("Skipping server notification: %s", msg.get("method"))
                continue

            return msg

    def _read_headers(self) -> int:
        """Read HTTP-style headers and return the Content-Length value."""
        assert self._process and self._process.stdout
        content_length = 0
        while True:
            line = self._process.stdout.readline()
            if not line:
                raise MCPError("Server closed the connection unexpectedly")
            line_str = line.decode("ascii").strip()
            if not line_str:
                # Blank line signals end of headers
                break
            if line_str.lower().startswith("content-length:"):
                content_length = int(line_str.split(":", 1)[1].strip())
        if content_length <= 0:
            raise MCPError("Invalid or missing Content-Length header from server")
        return content_length


def _extract_text(content: list[dict[str, Any]]) -> str:
    """Extract text from MCP content blocks."""
    parts: list[str] = []
    for block in content:
        if block.get("type") == "text":
            parts.append(block.get("text", ""))
    return "\n".join(parts)
