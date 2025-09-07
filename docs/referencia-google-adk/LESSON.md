# Building a Multi-Agent System with Notion and ElevenLabs Integration

This lesson guide walks through building a multi-agent system using Google's Agent Development Kit (ADK). The system will feature:

- An `ElevenLabsAgent` exposed as an A2A service, using `MCPToolset` to interact with an ElevenLabs MCP server for text-to-speech conversion.
- A `NotionAgent` exposed as an A2A service, using `MCPToolset` to interact with the Notion MCP server for information retrieval.
- A `HostAgent`, also an A2A service, that orchestrates the ElevenLabs and Notion agents by making A2A calls to them (using its own ADK tools defined in `host_agent/tools.py`).
- A Streamlit UI interacting directly with the `HostAgent`'s ADK Runner.

## System Architecture

Our system consists of several key components. Child agents (`ElevenLabsAgent`, `NotionAgent`) use `MCPToolset` to connect to MCP servers. The `HostAgent` uses a generic delegation tool to make A2A calls to the child agents' A2A servers. The UI directly drives the `HostAgent`.

```mermaid
graph TD
    subgraph User_Interface
        UI["Streamlit UI"]
    end

    subgraph Host_Agent_System
        HostAgent["Host Agent - ADK / A2A Server"]
        HostAgentTools["host_agent/tools.py (Defines generic delegation tool)"]
        HostAgentExecutor["host_agent/executor.py (Local CLI)"]
        HostAgent --> HostAgentTools
        HostAgent --> HostAgentExecutor
    end

    subgraph Child_A2A_Agent_Services
        subgraph ElevenLabs_Agent
            ElevenLabsAgent["ElevenLabs Agent (Uses MCPToolset) - ADK / A2A Server"]
            ElevenLabsA2AServer["elevenlabs_agent/__main__.py"]
            ElevenLabsExecutor["elevenlabs_agent/agent_executor.py (Local CLI)"]
            ElevenLabsAgent --> ElevenLabsA2AServer
            ElevenLabsAgent --> ElevenLabsExecutor
        end
        subgraph Notion_Retrieval_Agent
            NotionAgent["Notion Agent (Uses MCPToolset) - ADK / A2A Server"]
            NotionA2AServer["notion_agent/server.py"]
            NotionExecutor["notion_agent/adk_executor.py (Local CLI)"]
            NotionAgent --> NotionA2AServer
            NotionAgent --> NotionExecutor
        end
    end

    subgraph MCP_Servers
        ElevenLabsMCP["ElevenLabs MCP Server (Remote/Placeholder)"]
        NotionMCP["Notion MCP Server (Remote)"]
    end

    subgraph Backend_APIs
        ElevenLabsAPI["ElevenLabs Cloud API"]
        NotionAPI["Notion Cloud API"]
    end

    UI -- "Python Call (ADK Runner on HostAgent)" --> HostAgent;

    HostAgentTools -- "Makes A2A Calls to" --> ElevenLabsA2AServer;
    HostAgentTools -- "Makes A2A Calls to" --> NotionA2AServer;

    ElevenLabsAgent -- "MCP Calls via MCPToolset" --> ElevenLabsMCP;
    NotionAgent -- "MCP Calls via MCPToolset" --> NotionMCP;

    ElevenLabsMCP -- "Proxies To" --> ElevenLabsAPI;
    NotionMCP -- "Proxies To" --> NotionAPI;
```

**Key Communication Protocols:**

- **Streamlit UI to Host Agent**: Direct Python calls to the `HostAgent`'s ADK Runner.
- **Host Agent to Child Agents**: Google A2A Protocol. The `HostAgent` uses A2A client tools.
- **Child Agents to MCP Servers**: Model Context Protocol (MCP) calls, facilitated by `MCPToolset`.

## Architectural Decision: A2A Services vs. In-Process Composition

**Critical Design Choice**: This lesson implements an **A2A Service-Based Architecture**. However, ADK also supports an **In-Process Composition Architecture** using `sub_agents`. This is a fundamental architectural decision that significantly impacts system design, and it's important to understand both approaches.

### Option 1: A2A Service-Based Architecture (Our Choice)

In this approach, each agent runs as an independent service, communicating via the Agent-to-Agent (A2A) protocol over HTTP.

```mermaid
graph TD
    subgraph "Process A (Port 8000)"
        HostAgent["Host Agent"]
    end

    subgraph "Process B (Port 8001)"
        ElevenLabsAgent["ElevenLabs Agent"]
    end

    subgraph "Process C (Port 8002)"
        NotionAgent["Notion Agent"]
    end

    HostAgent -- "HTTP A2A Calls" --> ElevenLabsAgent
    HostAgent -- "HTTP A2A Calls" --> NotionAgent
```

**Advantages:**

- **True Decoupling**: Each agent can be developed, deployed, and scaled independently
- **Process Isolation**: A crash in one agent doesn't affect others
- **Language Agnostic**: Agents can be written in different languages/frameworks
- **Distributed Deployment**: Agents can run on different machines/containers
- **Interoperability**: Any A2A-compliant system can interact with our agents
- **Microservices Benefits**: Independent scaling, monitoring, and maintenance

**Disadvantages:**

- **Operational Complexity**: Must manage multiple running processes and network ports
- **Performance Overhead**: Network latency and serialization costs for each inter-agent call
- **Service Discovery**: Need to manage agent URLs and availability
- **Error Handling**: More complex error scenarios (network failures, service unavailability)

### Option 2: In-Process Composition with `sub_agents` (Alternative)

ADK supports composing agents within a single process using the `sub_agents` parameter.

```mermaid
graph TD
    subgraph "Single Process"
        HostAgent["Host Agent"]
        ElevenLabsAgent["ElevenLabs Agent"]
        NotionAgent["Notion Agent"]

        HostAgent -- "In-Memory Function Calls" --> ElevenLabsAgent
        HostAgent -- "In-Memory Function Calls" --> NotionAgent
    end
```

**Example Implementation:**

```python
# Alternative in-process approach
def create_host_agent_with_sub_agents():
    # Create child agents
    elevenlabs_agent = create_elevenlabs_agent()
    notion_agent = create_notion_agent()

    # Create host agent with sub_agents
    host_agent = Agent(
        name="host_agent",
        model="gemini-2.0-flash",
        instruction="Coordinate between ElevenLabs and Notion agents...",
        sub_agents=[elevenlabs_agent, notion_agent]  # In-process composition
    )
    return host_agent
```

**Advantages:**

- **Simplicity**: Single process to run and manage
- **High Performance**: No network overhead, instantaneous communication
- **Atomic Deployment**: Deploy entire system as one unit
- **Easier Debugging**: All agents in same process, shared logging
- **No Service Discovery**: Agents directly accessible via object references

**Disadvantages:**

- **Tight Coupling**: Cannot update one agent without redeploying entire system
- **No Process Isolation**: Error in one agent can crash entire application
- **Monolithic Scaling**: Must scale entire application, not individual agents
- **Single Point of Failure**: Entire system goes down if any component fails
- **Limited Interoperability**: Agents not accessible to external systems

### Why We Chose A2A Service-Based Architecture

For this lesson, we deliberately chose the **A2A Service-Based Architecture** for several educational and practical reasons:

1. **Multi-Agent System Principles**: The A2A approach better demonstrates true multi-agent system concepts like distributed coordination, service discovery, and inter-agent protocols.

2. **Real-World Relevance**: Enterprise AI systems increasingly use microservices architectures. Learning A2A prepares you for building production-scale, distributed AI systems.

3. **Interoperability Focus**: A2A agents can be consumed by any A2A-compliant system, not just our specific application. This teaches valuable integration patterns.

4. **Scalability Lessons**: Understanding the trade-offs of distributed systems (latency vs. scalability, complexity vs. flexibility) is crucial for system architects.

5. **Protocol Mastery**: A2A is an emerging standard for agent communication. Learning it now positions you at the forefront of multi-agent development.

6. **Flexibility Demonstration**: Shows how to build systems where components can be swapped, updated, or scaled independently.

### When to Use Each Approach

**Choose A2A Service-Based Architecture when:**

- Building enterprise-scale systems requiring independent scaling
- Need agents accessible to multiple applications
- Want to use different technologies/languages for different agents
- Require high availability and fault isolation
- Building for a distributed, microservices environment

**Choose In-Process Composition when:**

- Building a single-purpose application with tightly integrated agents
- Performance is critical and network latency is unacceptable
- Operational simplicity is more important than scalability
- All agents will always be deployed together
- Building a prototype or proof-of-concept

### Learning Path

This lesson focuses on the A2A approach to teach distributed system principles. However, we encourage you to experiment with the in-process approach as well:

1. **Complete this lesson** to understand A2A service-based architecture
2. **Experiment with `sub_agents`** by refactoring the host agent to use in-process composition
3. **Compare the approaches** in terms of performance, complexity, and maintainability
4. **Choose the right approach** for your specific use case and requirements

Understanding both patterns makes you a more versatile AI system architect, capable of choosing the right tool for each situation.

## Prerequisites

1. Python 3.13+
2. **API Keys Required**:
   - **ElevenLabs API Key**: For text-to-speech functionality
   - **Notion API Key**: For Notion workspace access
   - **Anthropic API Key**: For Claude 3.5 Sonnet model (required due to ADK 1.2.1 schema validation issues)
3. Familiarity with Python, Streamlit, FastAPI, Docker/NPX.
4. `uv` package manager installed (`pip install uv`).

**⚠️ Important**: This lesson requires ADK 1.2.1+ for Notion MCP compatibility, but introduces breaking changes requiring custom patches and Claude 3.5 Sonnet for ElevenLabs agent.

## Milestone 1: Foundational Agents as A2A Services

In this milestone, we will build, test, and expose the `ElevenLabsAgent` and the `NotionAgent` as standalone A2A services. These agents will use `MCPToolset` to connect to their respective MCP servers.

### Task 1.1: Project Setup

1.  Create the project directory (`adk-a2a-notion-elevenlabs`) and set up a Python virtual environment.
2.  Initialize `pyproject.toml` with core dependencies: `google-adk`, `a2a-sdk`, `fastapi`, `uvicorn`, `streamlit`, `python-dotenv`, and `httpx`. Include dev dependencies like `black`, `isort`, `mypy`, `pytest`.
3.  Create `.gitignore` (for `.env`, `__pycache__`, `.venv`) and `.env` for API keys (`NOTION_API_KEY`, `ELEVENLABS_API_KEY`) and A2A service URLs.
4.  Install dependencies: `uv pip install -e ".[dev]"`.
5.  Create the basic project structure:
    ```bash
    mkdir -p elevenlabs_agent notion_agent host_agent ui
    touch elevenlabs_agent/__init__.py elevenlabs_agent/agent.py elevenlabs_agent/prompt.py elevenlabs_agent/__main__.py elevenlabs_agent/agent_executor.py
    touch notion_agent/__init__.py notion_agent/agent.py notion_agent/prompt.py notion_agent/__main__.py notion_agent/agent_executor.py # Assuming consistent naming
    touch host_agent/__init__.py host_agent/agent.py host_agent/prompt.py host_agent/__main__.py host_agent/tools.py host_agent/agent_executor.py # Assuming consistent naming
    touch ui/__init__.py ui/app.py
    touch config.py
    ```
    - `elevenlabs_agent/`: For ElevenLabs ADK agent, prompt, A2A server (`__main__.py`), and local executor (`agent_executor.py`).
    - `notion_agent/`: For Notion ADK agent, prompt, A2A server, and local executor.
    - `host_agent/`: For the orchestrating Host ADK agent, prompt, tools, A2A server, and local executor.
    - `ui/`: For the Streamlit UI.
    - `config.py`: For centralized configuration (API keys, URLs from `.env`, MCP refs, ADK model).

### Task 1.2: ElevenLabs Agent as a Standalone A2A Service

This task focuses on creating the `ElevenLabsAgent`, making it interact with an ElevenLabs MCP server (launched by ADK via `StdioServerParameters`), and exposing it as an A2A service.

**⚠️ CRITICAL: ADK 1.2.1 Compatibility Requirements**

This implementation requires specific workarounds due to breaking changes introduced in ADK 1.2.1:

1. **MCP Timeout Issue**: ADK 1.2.1 hardcoded a 5-second timeout for MCP connections, but ElevenLabs MCP server needs more time to download dependencies.

   - **Solution**: Use custom patch `utils/custom_adk_patches.py` with 180-second timeout
   - **Reference**: [GitHub Issue #1086](https://github.com/google/adk-python/issues/1086#issuecomment-2941865816)

2. **Schema Validation Issue**: Gemini/Vertex AI models became strict about function schema validation, rejecting ElevenLabs MCP server's malformed schemas.
   - **Solution**: Use Claude 3.5 Sonnet instead of Gemini models
   - **Model**: `anthropic/claude-3-5-sonnet-20241022`

**Implementation Steps:**

1.  **`utils/custom_adk_patches.py`**: Create custom ADK patches to extend MCP timeout from 5 seconds to 180 seconds for `StdioServerParameters` connections.
2.  **`config.py`**: Ensure it loads API keys, service URLs from `.env`, and defines `ELEVENLABS_MCP_REFERENCE` and `ADK_MODEL`.
3.  **`elevenlabs_agent/prompt.py`**: Stores the detailed instruction prompt for the ElevenLabs agent.
4.  **`elevenlabs_agent/agent.py`**: Defines `create_elevenlabs_agent()`. This function returns an `LlmAgent` configured with:
    - **Model**: `LiteLlm(model="anthropic/claude-3-5-sonnet-20241022")` (NOT Gemini due to schema validation)
    - **Tools**: Custom `MCPToolset` from patches (NOT standard MCPToolset due to timeout)
    - **MCP Server**: `StdioServerParameters` to run ElevenLabs MCP server via `uvx elevenlabs-mcp`
5.  **`elevenlabs_agent/__main__.py`**: Exposes the `ElevenLabsAgent` as an A2A service using the A2A SDK's `A2AStarletteApplication`.
6.  **`elevenlabs_agent/agent_executor.py`**: A CLI script for local testing with proper ADK executor pattern.
7.  **Testing Task 1.2**:
    - **Ensure API Keys**: Set `ELEVENLABS_API_KEY` and `ANTHROPIC_API_KEY` in `.env`
    - **Local Executor**: Run `python -m elevenlabs_agent.agent_executor` to test agent-MCP interaction.
    - **A2A Server**: Run `python -m elevenlabs_agent` and test via A2A protocol.

**Key Learnings:**

- ADK version upgrades can introduce breaking changes requiring custom patches
- Model choice affects schema validation tolerance (Claude > Gemini for malformed schemas)
- MCP server startup time varies significantly based on dependency requirements

### Task 1.3: Notion Agent Setup (High-Level)

The `NotionAgent` will also use `MCPToolset` with `StdioServerParameters` for its MCP server (e.g., `npx @notionhq/notion-mcp-server`), with `NOTION_API_KEY` passed by ADK.

### Task 1.4: Notion Agent as a Standalone A2A Service

Builds the `NotionAgent` and exposes it as an A2A service, mirroring the structure of the ElevenLabs agent.

1.  **`notion_agent/prompt.py`**: (Create this for consistency) Stores the Notion agent's instruction prompt.
2.  **`notion_agent/agent.py`**: Defines `create_notion_agent()` returning an `LlmAgent` with its prompt and an `MCPToolset` configured for the Notion MCP server.
3.  **`notion_agent/__main__.py`**: (Rename from `server.py` for consistency) Exposes `NotionAgent` via FastAPI, similar to the ElevenLabs A2A server. It handles text-based results from the agent.
4.  **`notion_agent/agent_executor.py`**: (Rename from `adk_executor.py` for consistency) CLI for local testing of the Notion agent.
5.  **Testing Task 1.4**:
    - **Local Executor**: Run `python -m notion_agent.agent_executor` (with `NOTION_API_KEY` in `.env`). Test Notion search.
    - **A2A Server**: Run `python -m notion_agent`. Test with cURL.

### Testing Milestone 1 (Combined)

- Run both A2A services: `python -m elevenlabs_agent` and `python -m notion_agent`.
- Test each service with cURL. Ensure `.env` URLs are correct.

## Milestone 2: Host Agent and UI Integration

### Task 2.1: Host Agent Implementation (A2A Server & A2A Client to Child Agents)

The Host Agent orchestrates child agents using a generic delegation tool that makes A2A calls. This approach, which we'll call the **Dynamic Delegation Pattern**, is a significant refinement of the initial plan.

**Architectural Insight**: We initially designed the host agent with specific tools for each child agent (e.g., `call_notion_agent`, `call_elevenlabs_agent`). However, this proved to be a bottleneck, limiting the host agent's ability to leverage the full power of its sub-agents. By switching to a single, generic `delegate_task_sync(agent_name, task_description)` tool, we empower the host agent's LLM to act as a true orchestrator. It can now formulate rich, detailed instructions for any child agent, unlocking their full capabilities without being constrained by a limited set of bespoke tools.

1.  **`host_agent/tools.py`**: Defines a single, generic `delegate_task_sync` function. This tool takes an `agent_name` and a detailed `task_description`, allowing it to delegate any task to any registered child agent.
2.  **`host_agent/remote_connections.py`**: Implements the underlying A2A client connections following the **Remote Connections Pattern**. This remains unchanged and handles the low-level A2A protocol communication.
3.  **`host_agent/prompt.py`**: The prompt is rewritten to instruct the Host Agent on how to use the `delegate_task_sync` tool. It includes an "Agent Roster" describing the capabilities of each child agent and provides examples of how to formulate effective `task_description` prompts for complex, multi-step workflows.
4.  **`host_agent/agent.py`**: Defines `create_host_agent()` returning an `Agent` configured with the new `delegate_task_sync` tool and the new orchestration prompt.
5.  **`host_agent/agent_executor.py`**: (Rename for consistency) CLI for local testing. Ensures child A2A services are running during tests.
6.  **`host_agent/__main__.py`**: (Rename for consistency) Exposes the `HostAgent` as an A2A service, similar in structure to child agent A2A servers. This is useful if other systems need to interact with the orchestrator via A2A.

**Critical Technical Challenge: Event Loop Management**

A key implementation challenge is that **ADK requires synchronous tools**, but **A2A communication is fully asynchronous**. The solution requires intelligent event loop handling:

- **Problem**: Using `asyncio.run()` in ADK tools fails with "RuntimeError: cannot be called from a running event loop"
- **Root Cause**: ADK's execution context often has a running event loop, preventing new `asyncio.run()` calls
- **Solution**: Implement sync wrapper functions that detect existing event loops and use `ThreadPoolExecutor` as a fallback

**Implementation Pattern**:

```python
def run_async_with_fallback(coro, timeout: float = 30.0):
    try:
        asyncio.get_running_loop()  # Check for existing loop
        # Use ThreadPoolExecutor when loop exists
        with ThreadPoolExecutor() as executor:
            future = executor.submit(asyncio.run, coro)
            return future.result(timeout=timeout)
    except RuntimeError:
        # No loop running, use asyncio.run()
        return asyncio.run(coro)
```

This pattern enables ADK tools to seamlessly make A2A calls regardless of the event loop context, ensuring reliable coordinator-to-child-agent communication.

### Debugging Case Study: The `HostAgent` Amnesia Bug

During development, we encountered a critical bug where the `HostAgent` appeared to have amnesia. It would process a complex request perfectly in one turn, but in the very next turn, it would have no memory of the previous interaction. This provides a vital teaching moment on the importance of session management in stateful, conversational agents.

**The Symptom**: The agent failed to maintain context between turns. For example:

1.  **User**: `My favorite color is blue.`
2.  **Agent**: `Okay, I'll remember that.`
3.  **User**: `What is my favorite color?`
4.  **Agent**: `I'm sorry, I don't have that information. I have no memory of our previous conversation.`

**The Investigation**:
The investigation revealed a subtle but profound bug in how the A2A conversation context was being linked to the ADK's internal memory (the `ADKSession`).

1.  We first confirmed the UI was correctly sending the `context_id` back to the server on each request. The UI was working perfectly.
2.  We then examined the `host_agent/agent_executor.py` and found the root cause.

**The Root Cause: Incorrect Session ID Mapping**

The bug was in this single line of code in the `HostADKAgentExecutor`:

```python
# The original, flawed code
# This created a new session for every message, because every message has a new task_id.
session_id = context.task_id or str(uuid.uuid4())
```

We were using the A2A **`task_id`** as the ADK **`session_id`**. The A2A protocol assigns a new, unique `task_id` to every single message. By linking the agent's memory to this ephemeral ID, we were effectively telling it to start a new life with a fresh, empty brain every time the user sent a message.

**The Fix: `context_id` is the Key to Memory**

The correct approach is to use the A2A **`context_id`** as the anchor for the agent's memory. The `context_id` is designed to persist across an entire conversation.

```python
# The corrected, stateful code
# This correctly links the agent's memory to the ongoing conversation.
session_id = context.context_id or context.task_id or str(uuid.uuid4())

# We then added logic to retrieve the session if it exists, or create it if not.
adk_session = await self.session_service.get_session(..., session_id=session_id)
if not adk_session:
    logger.info(f"No existing session found for {session_id}, creating a new one.")
    adk_session = await self.session_service.create_session(..., session_id=session_id)
else:
    logger.info(f"Retrieved existing ADK session: {session_id} for {self.agent.name}")
```

**The Core Lesson**:
This case study highlights a fundamental concept in building A2A-based agents:

- **`task_id`** is for tracking a **single job or message**.
- **`context_id`** is for tracking a **continuous conversation**.
- For an agent to have conversational memory, its internal session (`ADKSession`) **must** be mapped to the conversational `context_id`.

This fix transformed the agent from a stateless processor into a true, stateful conversational partner.

### How the Host Agent "Thinks": The Reason-Act (ReAct) Loop

A common question when observing the `HostAgent` is: "How does it know to try multiple steps or to ask itself for more information before asking the user?" This isn't a traditional programming loop (`for`, `while`), but an execution cycle often called a **Reason-Act (ReAct) Loop**. Understanding this is key to understanding modern tool-using agents.

When you use `adk run`, the ADK's internal engine facilitates this loop, but it's the **LLM itself that makes the decisions**.

**Analogy: The Smart Chef and the Efficient Waiter**

- **The LLM (`gemini-2.0-flash`)** is the **Smart Chef**. It knows how to cook but relies on a cookbook.
- **The ADK Engine (`adk run`)** is the **Efficient Waiter**. It shuttles orders and results between the Chef and the customer (you).
- **Your Prompt (`prompt.py`)** is the **Cookbook** the Chef must follow.
- **Your Tools (`tools.py`)** are the **Kitchen Appliances** the Chef can use (e.g., `delegate_task_sync`).

**The Step-by-Step Reasoning Process:**

1.  **The Waiter brings the order:** The ADK engine takes your request (e.g., "Count the sermons...") and sends it to the LLM.

2.  **The Chef reads the order and the cookbook:** The LLM analyzes your request against the instructions in its prompt (`HOST_PROMPT`).

3.  **The Chef Decides What to Do Next:** Based on its instructions, the LLM decides its next output. Crucially, this output can be one of two types:

    - **A) A Command to Use an Appliance (Tool Call):** The LLM generates a structured command, like `delegate_task_sync(...)`.
    - **B) A Message for the Customer (Text Response):** The LLM generates plain text to be shown to the user.

4.  **The Waiter Acts on the Chef's Decision:** The ADK engine inspects the LLM's output and acts accordingly:
    - **If it's a Tool Call:** The engine **does not show this to you**. It recognizes it as an internal instruction. It runs the tool, gets the result (e.g., "Success!" or "Error: Need Database ID"), and immediately takes that result **back to the LLM (the Chef)** for the next reasoning step. This is the "loop" where the agent appears to "reprompt itself."
    - **If it's a Text Response:** The engine sees plain text and understands it's for the user. It delivers this message to your console. This is when the agent prompts the user.

This cycle—Reason (LLM decides), Act (engine executes tool or delivers text), Observe (engine feeds result back to LLM)—continues until the LLM decides its final output should be a plain text message for the user, which concludes the task. This architecture is what allows the agent to break down complex problems, recover from errors, and gather information step-by-step without requiring a new prompt from you at every stage.

### Task 2.2: Streamlit UI Integration with Host Agent

The Streamlit UI directly uses the `HostAgent`'s ADK Runner, not its A2A service.

1.  **`ui/app.py`**: Implements the Streamlit chat interface.
    - Initializes `create_host_agent()` and an ADK `Runner`.
    - Manages session state for conversation history and ADK session ID.
    - When user submits input:
      - Calls `host_agent_runner.run_async()`.
      - Iterates through events: displays tool calls/results (including audio from ElevenLabs tool or text from Notion tool) and final agent utterances.
      - Uses `st.audio` to play TTS output if an audio URL is available in tool results.
2.  Run Streamlit UI: `streamlit run ui/app.py`. Child A2A services must be running.

### Task 2.3: Testing Milestone 2 (Full flow: UI -> HostAgent -> Child Agents)

1.  Set API keys in `.env`.
2.  Start Child A2A Services: `python -m elevenlabs_agent` and `python -m notion_agent`.
3.  (Optional) Start Host Agent A2A Server: `python -m host_agent`.
4.  Start Streamlit UI: `streamlit run ui/app.py`.
5.  Test end-to-end flow with queries like "Search Notion for 'Q3 project plan' and read it out."

## Milestone 3: Decoupled UI with Host Agent as a Service

This milestone represents a significant architectural evolution. We will transition from an embedded UI to a fully decoupled system where the UI communicates with the `HostAgent` via the A2A protocol. This demonstrates a more robust, scalable, and production-ready architecture.

**Architectural Goal**: Move from a tightly-coupled UI to a flexible, service-oriented architecture, and in doing so, understand the real-world communication patterns of the A2A SDK.

**The Communication Pattern: A2A Polling**

A critical lesson in this milestone is understanding how the `a2a-sdk` handles client-server communication for tasks. Unlike many modern web APIs that use real-time streaming (e.g., WebSockets or Server-Sent Events), the A2A protocol as implemented by the SDK uses a **polling mechanism**.

Here is how it works:

1.  **Client sends a task**: The client makes a single `POST` request to the `/tasks/send` endpoint.
2.  **Server responds immediately with a `taskId`**: The server acknowledges the request instantly and provides a unique ID for the task, but does not wait for it to complete.
3.  **Client polls for updates**: The client must then make a series of `GET` requests to the `/tasks/get` endpoint, using the `taskId` to ask "What is the status of this task?".
4.  **Server provides full task state**: On each poll, the server returns the entire `Task` object, which includes the current status (`working`, `completed`, etc.) and any artifacts or history generated so far.
5.  **Client stops when task is final**: The client continues polling until the task's status is `completed`, `failed`, or another terminal state.

```mermaid
sequenceDiagram
    participant UI as A2A Client (ui/a2a_app.py)
    participant HostSvc as Host Agent A2A Service

    UI->>+HostSvc: POST /tasks/send (with user prompt)
    HostSvc-->>-UI: 200 OK (with taskId)

    loop Polling for final result
        UI->>+HostSvc: GET /tasks/get?id={taskId}
        HostSvc-->>-UI: 200 OK (Task state: "working")

        UI->>+HostSvc: GET /tasks/get?id={taskId}
        HostSvc-->>-UI: 200 OK (Task state: "completed", with final result)
    end
```

This polling architecture is simpler to implement than streaming but comes with the trade-off of higher latency and less real-time feedback. Our new UI will need to manage this polling loop.

### Task 3.1: Verify Host Agent A2A Server and Polling Client

First, we will verify that our `HostAgent` service works correctly and that our existing polling client (`host_agent/test_client.py`) can successfully communicate with it.

1.  **Verify A2A Server**: Ensure `host_agent/__main__.py` can launch the `HostAgent` service without errors.
2.  **Use Reference Client**: Use `host_agent/test_client.py` as our reference implementation. It correctly demonstrates the send-then-poll pattern required by the A2A SDK.
3.  **Test for Final Result**: Run the client and confirm that it can successfully retrieve a final, completed result from the `HostAgent` service, even though it won't see the intermediate steps in real-time.

### Task 3.2: Create New A2A-Powered Streamlit UI (Polling Architecture)

✅ **COMPLETED**: The decoupled A2A UI has been successfully implemented and tested.

**Implementation Details**:

1.  **Created `ui/a2a_app.py`**: A complete Streamlit application that acts as a pure A2A client, replicating the user experience of `ui/app.py` but with decoupled communication.

2.  **Polling Logic Implementation**: The app perfectly replicates the logic from `test_client.py`:

    - **Step 1**: On user submit, sends request to `/tasks/send` to get a `taskId`
    - **Step 2**: Creates a polling loop that queries `/tasks/get` every 3 seconds with real-time progress indicators
    - **Step 3**: Displays "🔄 Polling for task completion..." message during processing
    - **Step 4**: When task completes, extracts and displays final result (text and audio artifacts)

3.  **Key Features Implemented**:

    - **Full UI Parity**: Same chat interface, audio playback, session management as embedded UI
    - **A2A Protocol Compliance**: Proper message formatting, task ID extraction, and status polling
    - **Error Handling**: Comprehensive connection error detection with helpful troubleshooting
    - **Session Isolation**: Independent session IDs for A2A communications (`a2a-session-{uuid}`)
    - **Progress Indicators**: Real-time feedback during the polling process
    - **Audio Integration**: Full support for ElevenLabs audio URL extraction and playback

4.  **Architectural Documentation**: Created comprehensive `ui/README.md` that:
    - Explains both architectures side-by-side
    - Provides clear usage instructions for running both UIs simultaneously
    - Documents key differences and trade-offs
    - Includes troubleshooting guides for both approaches

**Side-by-Side Comparison Results**:

The implementation now provides two fully functional UIs that perfectly demonstrate architectural trade-offs:

| Feature                | Embedded UI (`ui/app.py`) | A2A UI (`ui/a2a_app.py`)         |
| ---------------------- | ------------------------- | -------------------------------- |
| **Startup Time**       | Immediate (in-process)    | Requires service startup         |
| **Communication**      | Direct function calls     | HTTP + A2A protocol              |
| **Real-time Feedback** | Live ADK events           | Polling with progress indicators |
| **Latency**            | Low (no network)          | Higher (HTTP overhead)           |
| **Fault Tolerance**    | Shared process fate       | Service isolation                |
| **Scalability**        | Single process limit      | Multi-service scaling            |
| **Deployment**         | Monolithic                | Microservices-ready              |
| **Debugging**          | Direct event access       | Task status polling              |

**Usage Commands**:

```bash
# Embedded UI (requires child agents)
streamlit run ui/app.py --server.port 8501

# A2A UI (requires all services including Host Agent A2A)
python -m host_agent --port 8001
streamlit run ui/a2a_app.py --server.port 8502
```

**Lessons Learned**:

- **Protocol Understanding**: The A2A SDK uses polling, not streaming, for task communication
- **UI Architecture Flexibility**: The same user experience can be delivered through vastly different backend architectures
- **Error Handling Importance**: Network-based communication requires more robust error handling than in-process calls
- **Session Management**: Decoupled systems need careful session ID management for proper isolation
- **Performance Trade-offs**: Architectural flexibility comes with latency costs that must be considered

## Next Steps

1.  **Error Handling and Recovery**: Implement retries, fallbacks, detailed logging.
2.  **State Management**: Conversation history, caching, audio file management.
3.  **UI Enhancements**: Voice selection, progress indicators, audio controls, streaming.
4.  **Testing and Documentation**: Unit/integration tests, API docs, user guide.
5.  **Deployment**: Containerization, CI/CD, monitoring, scaling.
