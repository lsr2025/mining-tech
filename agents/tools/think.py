"""Think tool – allows the agent to reason through a problem step by step."""

from __future__ import annotations

from typing import Any

from agents.tools.base import BaseTool


class ThinkTool(BaseTool):
    """A scratchpad tool that lets the agent articulate intermediate reasoning.

    The agent can call this tool to "think out loud".  The content is recorded
    but has no side-effects – it simply returns the thought back so the agent
    can continue its chain of reasoning.
    """

    @property
    def name(self) -> str:
        return "think"

    @property
    def description(self) -> str:
        return (
            "Use this tool to think through a problem step by step. "
            "Write your reasoning as the 'thought' argument. "
            "The thought will be returned as-is with no side-effects."
        )

    @property
    def parameters(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "thought": {
                    "type": "string",
                    "description": "Your step-by-step reasoning or internal monologue.",
                },
            },
            "required": ["thought"],
        }

    def run(self, **kwargs: Any) -> str:
        thought = kwargs.get("thought", "")
        return thought
