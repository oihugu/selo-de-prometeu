# Reddit ADK Agent

This document outlines the structure, setup, and usage of the Reddit ADK Agent, a component of the larger ADK A2A multi-agent system. This agent is specialized in fetching and summarizing information from Reddit.

## Overview

The Reddit Agent uses the `@mcap/reddit-mcp-server` (from `https://github.com/adhikasp/mcp-reddit`) to interact with Reddit. It can fetch threads from specified subreddits, summarize content, and prepare it for use in other contexts (like creating Notion pages, though it doesn't interact with Notion directly).

## Project Structure for Reddit Agent

The `reddit_agent` directory contains all the core components for this agent:

```
reddit_agent/
├── agent.py            # Agent definition, tools (Reddit MCP), and prompt
├── agent_executor.py   # Handles A2A session management and execution flow
├── prompt.py           # Contains the primary prompt for the Reddit agent
├── test_client.py      # Standalone test client for direct A2A interaction
└── __main__.py         # A2A service entry point (runs the agent as a service)
```

Additionally:

- `tests/test_reddit_agent.py`: Contains Pytest integration tests for the Reddit agent.
- `ui/reddit/app.py`: A Streamlit application to interact with the Reddit agent.

## Setup

The Reddit agent relies on the same Python environment as the main project. Ensure you have followed the main `README.md` for project setup and dependency installation.

The Reddit MCP server (`@mcap/reddit-mcp-server`) is fetched and run on-demand by the agent using `npx`. No separate installation of this MCP server is typically required if `npx` is available in your environment.

## Running the Reddit Agent

### Standalone A2A Service

To run the Reddit agent as a standalone A2A service (e.g., for testing with its `test_client.py`):

1.  **Start the Reddit agent service**:
    By default, it runs on port 8004.

    ```bash
    python -m reddit_agent --port 8004
    ```

2.  **In a separate terminal, run its test client**:

    ```bash
    python reddit_agent/test_client.py
    ```

    The test client will send pre-defined queries to the agent and display responses.

### Via Streamlit UI

To interact with the Reddit agent through its dedicated UI:

1.  **Ensure no other agent is occupying the ADK Runner in the UI (if applicable, this UI uses its own runner instance).**
2.  **Run the Streamlit application**:

    ```bash
    streamlit run ui/reddit/app.py --server.port 8081
    ```

    (Using port 8081 or another available port for the UI).

    The UI allows you to specify subreddits and provide custom instructions to the agent. It uses a pre-defined prompt template to fetch and summarize Reddit content.

## Automated Integration Testing

Integration tests for the Reddit agent are located in `tests/test_reddit_agent.py`. These tests use `pytest` to:

1.  Automatically start the Reddit agent's A2A service.
2.  Execute test scenarios (similar to `test_client.py`).
3.  Verify the agent's responses and behavior.

To run the Reddit agent tests:

```bash
pytest -v tests/test_reddit_agent.py
```

To run all project tests:

```bash
pytest -v
```

## How it Works

1.  **Agent Definition (`agent.py`)**: Defines the LLM model, core prompt (`REDDIT_PROMPT`), and tools. The key tool is `MCPToolset` configured to use `npx -y @mcap/reddit-mcp-server`.
2.  **Prompt (`prompt.py`)**: `REDDIT_PROMPT` guides the agent on how to handle requests, normalize subreddit inputs, summarize content, and structure output.
3.  **Agent Executor (`agent_executor.py`)**: Manages the A2A lifecycle, including session handling for the ADK runner.
4.  **UI (`ui/reddit/app.py`)**: Provides a user interface that takes subreddit lists and custom instructions. It formats these into a detailed prompt based on a template and sends it to an embedded ADK runner hosting the `reddit_agent`.
5.  **MCP Interaction**: The agent leverages the `@mcap/reddit-mcp-server` for actual Reddit API calls. The ADK agent sends function call requests to this MCP, which then executes them and returns results.

## Key Implementation Details

- **Subreddit Input**: The Streamlit UI (`ui/reddit/app.py`) takes comma-separated subreddit names and processes them (strips "r/", "/r/", whitespace) before incorporating them into the prompt for the agent.
- **Custom Prompt Template**: The UI uses a template like: "Fetch the hottest threads from {{list_of_selected_subreddits}}, summarise everything into a digestible format, and prepares it to be entered in a new Notion page under 'ADK Reddit News'".
- **MCP Configuration**: The agent uses `StdioServerParameters` to run the Reddit MCP server via `npx`. This avoids needing global installation of the MCP package.
- **Error Handling**: The agent and UI include basic error display, and integration tests cover some error scenarios.
