# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is an educational project demonstrating Agent-to-Agent (A2A) architecture using Google's Agent Development Kit (ADK). The system implements a decoupled multi-agent architecture with a host agent coordinating specialized child agents for text-to-speech, Notion integration, and Reddit content processing.

## Tech Stack

- **Python 3.13+** with Google ADK v1.4.1
- **A2A Communication**: a2a-sdk v0.2.5
- **Web Framework**: FastAPI, Streamlit
- **AI/ML**: LiteLLM for model management
- **Package Manager**: uv v0.7.13
- **Dependencies**: Managed via requirements.txt (single source of truth)

## Common Development Commands

### Starting Services

```bash
# Start all agent services
python scripts/start_agents.py

# Start only child agents (no host)
python scripts/start_agents.py --no-with-host

# Start individual agent services
python -m <agent_name> --port <port>
```

### User Interfaces

```bash
# Embedded UI (ADK Runner integration)
streamlit run ui/app.py --server.port 8501

# A2A UI (HTTP service communication)
streamlit run ui/a2a_app.py --server.port 8502
```

### Testing

```bash
# Run all integration tests
pytest -v

# Test specific agent
pytest -v tests/test_<agent_name>.py

# Test individual agent client
python <agent_name>/test_client.py
```

### Code Quality

```bash
# Format code
black .

# Sort imports
isort .

# Type checking
mypy .
```

### Deployment

```bash
# Simple deployment via ADK
./scripts/deploy_agent.sh <agent_name>

# Robust deployment with dependencies
./scripts/deploy_agent_gcloud.sh <agent_name>
```

## Architecture Overview

### Agent Structure

The system follows a **decoupled A2A architecture**:

- **Host Agent** (`host_agent/`) - Orchestrates child agents and manages workflows
- **Child Agents**:
  - **ElevenLabs Agent** (`elevenlabs_agent/`) - Text-to-speech conversion
  - **Notion Agent** (`notion_agent/`) - Workspace data retrieval
  - **Reddit Agent** (`reddit_agent/`) - Content fetching and summarization
- **User Interfaces** (`ui/`) - Dual UI patterns (embedded and service-based)

### Agent File Pattern

Each agent follows a consistent structure:

- `agent.py` - ADK agent definition
- `agent_executor.py` - Session management and execution
- `prompt.py` - Agent instructions and behavior
- `tools.py` - Custom tools (host agent only)
- `test_client.py` - Standalone test client
- `__main__.py` - A2A service entry point

### Communication Flow

1. Host agent receives user requests
2. Determines which child agents to invoke
3. Sends HTTP requests to child agent services
4. Aggregates responses and returns to user

## Key Configuration Files

- `/.env` - Main environment variables
- `/config.py` - Centralized configuration management
- `/requirements.txt` - Python dependencies (single source of truth)
- `/<agent_name>/.env` - Agent-specific environment files

## Testing Architecture

Integration tests automatically start/stop required services. Test files follow the pattern `tests/test_<agent_name>.py` and use pytest fixtures for service management.

## Deployment Architecture

Two-tier deployment system:

1. **Simple**: Direct ADK deployment via `deploy_agent.sh`
2. **Robust**: Google Cloud Run deployment with secret management via `deploy_agent_gcloud.sh`

## MCP Integration

The system uses Model Control Protocol (MCP) for external service integration. MCP configurations are managed per agent and enable seamless integration with external APIs and services.

## Important Notes

- All agent services run as independent HTTP servers
- Logs are written to `/logs/` directory
- Secrets are managed via Google Secret Manager for cloud deployment
- The system is designed for educational purposes to demonstrate A2A patterns
- Each agent can be developed and tested independently
