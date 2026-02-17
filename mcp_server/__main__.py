"""Minimal MCP server that exposes tools over stdio (JSON-RPC 2.0).

Run with::

    python -m mcp_server

The server reads JSON-RPC messages from stdin and writes responses to stdout,
using HTTP-style ``Content-Length`` framing as specified by the MCP protocol.
"""

from __future__ import annotations

import json
import sys
from typing import Any

_JSONRPC_VERSION = "2.0"
_SERVER_INFO = {"name": "mining-tech-mcp-server", "version": "0.1.0"}
_PROTOCOL_VERSION = "2024-11-05"

# ---------------------------------------------------------------------------
# Tool definitions
# ---------------------------------------------------------------------------

TOOLS: list[dict[str, Any]] = [
    {
        "name": "get_weather",
        "description": "Get the current weather for a given city.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "Name of the city to look up weather for.",
                },
            },
            "required": ["city"],
        },
    },
    {
        "name": "calculate",
        "description": "Evaluate a simple arithmetic expression.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Arithmetic expression to evaluate (e.g. '2 + 2').",
                },
            },
            "required": ["expression"],
        },
    },
]


def _handle_tool_call(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Dispatch a tool call and return an MCP tool result."""
    if name == "get_weather":
        city = arguments.get("city", "Unknown")
        return {
            "content": [{"type": "text", "text": f"Weather in {city}: 22°C, partly cloudy."}],
        }

    if name == "calculate":
        expr = arguments.get("expression", "0")
        try:
            # Only allow safe arithmetic
            result = eval(expr, {"__builtins__": {}}, {})  # noqa: S307
        except Exception as exc:
            return {
                "content": [{"type": "text", "text": f"Error: {exc}"}],
                "isError": True,
            }
        return {
            "content": [{"type": "text", "text": str(result)}],
        }

    return {
        "content": [{"type": "text", "text": f"Unknown tool: {name}"}],
        "isError": True,
    }


# ---------------------------------------------------------------------------
# JSON-RPC transport helpers
# ---------------------------------------------------------------------------

def _write_message(msg: dict[str, Any]) -> None:
    body = json.dumps(msg).encode("utf-8")
    header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
    sys.stdout.buffer.write(header + body)
    sys.stdout.buffer.flush()


def _read_message() -> dict[str, Any]:
    content_length = 0
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            raise SystemExit(0)
        line_str = line.decode("ascii").strip()
        if not line_str:
            break
        if line_str.lower().startswith("content-length:"):
            content_length = int(line_str.split(":", 1)[1].strip())

    if content_length <= 0:
        raise ValueError("Invalid Content-Length")

    body = sys.stdin.buffer.read(content_length)
    return json.loads(body.decode("utf-8"))


def _ok_response(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": _JSONRPC_VERSION, "id": req_id, "result": result}


def _error_response(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {
        "jsonrpc": _JSONRPC_VERSION,
        "id": req_id,
        "error": {"code": code, "message": message},
    }


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def main() -> None:
    while True:
        try:
            msg = _read_message()
        except SystemExit:
            break

        method = msg.get("method", "")
        params = msg.get("params", {})
        req_id = msg.get("id")

        # Notifications (no id) – just acknowledge
        if req_id is None:
            continue

        if method == "initialize":
            _write_message(_ok_response(req_id, {
                "protocolVersion": _PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": _SERVER_INFO,
            }))

        elif method == "tools/list":
            _write_message(_ok_response(req_id, {"tools": TOOLS}))

        elif method == "tools/call":
            tool_name = params.get("name", "")
            arguments = params.get("arguments", {})
            result = _handle_tool_call(tool_name, arguments)
            _write_message(_ok_response(req_id, result))

        else:
            _write_message(_error_response(
                req_id, -32601, f"Method not found: {method}",
            ))


if __name__ == "__main__":
    main()
