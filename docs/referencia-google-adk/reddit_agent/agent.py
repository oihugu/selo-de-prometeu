import json

from google.adk.agents.llm_agent import Agent
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset
from mcp.client.stdio import StdioServerParameters

# Import the prompt for the Reddit agent
from .prompt import REDDIT_PROMPT


def create_reddit_agent() -> Agent:
    """Creates and configures the Reddit Agent."""
    return Agent(
        name="reddit_agent_mcp",
        model="gemini-2.0-flash", # Using gemini-2.0-flash as specified
        description="Specialized agent for retrieving and summarizing information from Reddit via MCPToolset.",
        instruction=REDDIT_PROMPT,
        tools=[
            MCPToolset(
                connection_params=StdioConnectionParams(
                    server_params=StdioServerParameters(
                        command="uvx",
                        args=[
                            "--from",
                            "git+https://github.com/adhikasp/mcp-reddit.git",
                            "mcp-reddit",
                        ],
                    ),
                    timeout=30,
                )
            )
        ]
    )

# Instantiate the agent
root_agent = create_reddit_agent()
