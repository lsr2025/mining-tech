# mining-tech

Agent framework with MCP (Model Context Protocol) server integration.

## Quick start

```python
from agents.agent import Agent
from agents.tools.think import ThinkTool

agent = Agent(
    name="MyAgent",
    system="You are a helpful assistant.",
    tools=[ThinkTool()],
    mcp_servers=[
        {"type": "stdio", "command": "python", "args": ["-m", "mcp_server"]},
    ],
)

response = agent.run("What should I consider when buying a new laptop?")
```

## Running tests

```bash
pip install -e ".[dev]"
pytest
```