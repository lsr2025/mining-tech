"""Base tool interface for the agent framework."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseTool(ABC):
    """Abstract base class that all tools must implement."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique name identifying this tool."""

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable description of what the tool does."""

    @property
    def parameters(self) -> dict[str, Any]:
        """JSON Schema describing the tool's input parameters.

        Override this to declare parameters. Defaults to no parameters.
        """
        return {"type": "object", "properties": {}}

    @abstractmethod
    def run(self, **kwargs: Any) -> str:
        """Execute the tool with the given keyword arguments and return a string result."""

    def to_schema(self) -> dict[str, Any]:
        """Return a dict suitable for tool-use function declarations."""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
        }
