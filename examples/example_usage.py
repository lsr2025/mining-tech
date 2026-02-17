"""Example usage of the Agent framework with MCP server integration.

Run from the repository root::

    python examples/example_usage.py
"""

from agents.agent import Agent
from agents.tools.think import ThinkTool

# Create an agent with both local tools and MCP server tools
agent = Agent(
    name="MyAgent",
    system="You are a helpful assistant.",
    tools=[ThinkTool()],  # Local tools
    mcp_servers=[
        {
            "type": "stdio",
            "command": "python",
            "args": ["-m", "mcp_server"],
        },
    ],
)

# Run the agent
response = agent.run("What should I consider when buying a new laptop?")
print(response)
