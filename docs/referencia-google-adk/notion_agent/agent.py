import json

from google.adk.agents.llm_agent import Agent
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset
from mcp.client.stdio import StdioServerParameters

from config import NOTION_API_KEY
from notion_agent.prompt import NOTION_PROMPT


def create_notion_agent() -> Agent:
    """Creates the Notion agent with proper timeout handling."""
    return Agent(
        name="notion_agent_mcp",
        model="gemini-2.0-flash",
        description="Specialized agent for retrieving information from Notion workspace via MCPToolset.",
        instruction=NOTION_PROMPT,
        tools=[
            MCPToolset(
                connection_params=StdioConnectionParams(
                    server_params=StdioServerParameters(
                        command="npx",
                        args=["-y", "@notionhq/notion-mcp-server"],
                        env={
                            "OPENAPI_MCP_HEADERS": json.dumps(
                                {
                                    "Authorization": f"Bearer {NOTION_API_KEY}",
                                    "Notion-Version": "2022-06-28",
                                }
                            )
                        },
                    ),
                    timeout=30,
                )
            )
        ],
    )


root_agent = create_notion_agent()