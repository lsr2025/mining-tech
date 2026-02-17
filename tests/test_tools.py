"""Tests for the tool system."""

from agents.tools.base import BaseTool
from agents.tools.think import ThinkTool


class TestThinkTool:
    def test_name(self):
        tool = ThinkTool()
        assert tool.name == "think"

    def test_description_is_nonempty(self):
        tool = ThinkTool()
        assert len(tool.description) > 0

    def test_parameters_schema(self):
        tool = ThinkTool()
        params = tool.parameters
        assert params["type"] == "object"
        assert "thought" in params["properties"]
        assert "thought" in params["required"]

    def test_run_returns_thought(self):
        tool = ThinkTool()
        result = tool.run(thought="Step 1: analyse the problem")
        assert result == "Step 1: analyse the problem"

    def test_run_empty_thought(self):
        tool = ThinkTool()
        result = tool.run()
        assert result == ""

    def test_to_schema(self):
        tool = ThinkTool()
        schema = tool.to_schema()
        assert schema["name"] == "think"
        assert "description" in schema
        assert "parameters" in schema


class DummyTool(BaseTool):
    @property
    def name(self):
        return "dummy"

    @property
    def description(self):
        return "A dummy tool for testing."

    @property
    def parameters(self):
        return {
            "type": "object",
            "properties": {"value": {"type": "string"}},
            "required": ["value"],
        }

    def run(self, **kwargs):
        return f"echo:{kwargs.get('value', '')}"


class TestBaseTool:
    def test_custom_tool(self):
        tool = DummyTool()
        assert tool.name == "dummy"
        assert tool.run(value="hello") == "echo:hello"

    def test_custom_tool_schema(self):
        tool = DummyTool()
        schema = tool.to_schema()
        assert schema["name"] == "dummy"
        assert schema["parameters"]["required"] == ["value"]
