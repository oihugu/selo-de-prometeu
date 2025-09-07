# Google ADK Multi-Agent System Cheat Sheet

This document provides a concise, visual summary of the anatomy of a multi-agent system built with Google's Agent Development Kit (ADK) and the Agent-to-Agent (A2A) protocol, based on the patterns used in this project.

## 1. The Anatomy of a Single ADK Agent

Every agent in our system shares a common file structure, but the files can be split into two logical groups based on how the agent is executed.

```mermaid
graph TD
    subgraph "ADK Agent Package"

        subgraph "ADK Discoverable Core"
            direction LR
            Init["__init__.py<br/><b>Discovery Key</b>"]
            Agent["agent.py<br/><b>The Brain</b>"]
        end

        subgraph "A2A Service Components"
            direction LR
            Main["__main__.py<br/><b>Service Entrypoint</b>"]
            Executor["agent_executor.py<br/><b>Request Handler</b>"]
            Main -- "Delegates to" --> Executor
        end

        ADK_CLI["ADK Toolkit (adk run/web)"] -- "Discovers via" --> Init
        A2A_Client["A2A HTTP Client"] -- "Sends Request to" --> Main
    end
```

- **ADK Discoverable Core (`__init__.py`, `agent.py`)**: This is the heart of the agent. `agent.py` defines the logic, and `__init__.py` makes it visible. This is the **only** part used when you run the agent directly with `adk run` or `adk web`.

- **A2A Service Components (`__main__.py`, `agent_executor.py`)**: These files wrap the agent's core and expose it as a network service. `__main__.py` is the entrypoint that starts the server, and `agent_executor.py` handles the incoming requests. This is the **only** part used when you run the agent as an A2A service.

---

## 2. Two Paths to Execution: ADK CLI vs. A2A Service

An agent can be executed in two fundamentally different ways, which use different files.

```mermaid
graph TD
    subgraph "Path B: Network Execution via A2A Service"
        direction LR
        Client["HTTP Client<br/>(UI or another agent)"] -- "A2A Request" --> MainPy["__main__.py (Server)"]
        MainPy -- "Delegates to" --> Executor["agent_executor.py"]
        Executor -- "Uses its own" --> Runner2["ADK Runner instance"]
    end

    subgraph "Path A: Direct Execution via ADK CLI"
        User -- "adk run" --> ADK_Toolkit

        subgraph ADK_Toolkit ["ADK Toolkit (Internal Process)"]
            Runner["ADK Runner"]
        end

        subgraph "Agent Code Files"
            InitPy["__init__.py"]
            AgentPy["agent.py (root_agent)"]
        end

        ADK_Toolkit -- "Discovers package via" --> InitPy
        InitPy -- "Imports module" --> AgentPy
        ADK_Toolkit -- "Reads root_agent from" --> AgentPy
        AgentPy -- "Agent is loaded into" --> Runner
    end
```

- `adk run` / `adk web` (Path A): This is for local development and direct interaction.

  1.  The ADK Toolkit scans your project for packages and discovers the agent via its `__init__.py` file.
  2.  The `__init__.py` file points the toolkit to the `agent.py` module.
  3.  The toolkit reads the `root_agent` variable from `agent.py`.
  4.  Finally, it loads this agent into its **own internal ADK Runner** to execute it.
  5.  This entire process **ignores** `__main__.py` and `agent_executor.py`.

- **A2A Endpoint (Path B)**: This is for running the agent as a decoupled, network-accessible service.
  1.  An external client sends an HTTP request.
  2.  The web server started by `__main__.py` receives the request.
  3.  It hands off the request to your `agent_executor.py` logic.
  4.  Your executor code then creates and uses its **own instance of the ADK Runner** to run the agent.

---

## 3. Two Agent Roles: Coordinator vs. Worker

Our system uses two types of agents, which have different internal toolsets.

```mermaid
graph TD
    subgraph "Agent Roles"
        subgraph "Coordinator (HostAgent)"
            Coord["Host Agent<br/>(agent.py)"]
            CoordTools["tools.py"]
            RemoteConn["remote_connections.py"]
            OtherAgent["A2A Worker Agent Service"]

            Coord -- "Uses Tools From" --> CoordTools
            CoordTools -- "Makes A2A calls via" --> RemoteConn
            RemoteConn -- "HTTP Request" --> OtherAgent
        end

        subgraph "Worker (Notion/ElevenLabs Agent)"
            Work["Worker Agent<br/>(agent.py)"]
            MCP["MCPToolset"]
            RemoteMCP["Remote MCP Server<br/>(e.g., Notion's)"]

            Work -- "Uses" --> MCP
            MCP -- "MCP Protocol" --> RemoteMCP
        end
    end
```

- **Coordinator (The Host)**: Its purpose is to orchestrate other agents.

  - Its tools are defined in `tools.py`.
  - These tools use a helper class (`remote_connections.py`) to make **A2A calls** to other agents.
  - It is stateful and relies on `context_id` for memory.

- **Worker (The Specialists)**: Its purpose is to perform a specific task (like search or text-to-speech).
  - Its "tool" is typically the `MCPToolset`.
  - `MCPToolset` connects to a remote **MCP Server** which provides the actual functionality.
  - They are generally stateless and operate on a per-task basis.

---

## 4. Two UI Architectures: Embedded vs. Decoupled

Finally, we demonstrate two ways a UI can interact with the `HostAgent`.

```mermaid
graph TD
    subgraph "UI Patterns"
        subgraph "Embedded Runner (ui/app.py)"
            direction LR
            UI1["Streamlit UI"]
            Runner1["HostAgent ADK Runner"]
            UI1 -- "Direct Python Call<br/>(In same process)" --> Runner1
        end

        subgraph "Decoupled A2A Client (ui/a2a_app.py)"
            direction LR
            UI2["Streamlit UI"]
            HostSvc["HostAgent A2A Service<br/>(Separate process)"]
            UI2 -- "HTTP / A2A Request<br/>(Polling for results)" --> HostSvc
        end
    end
```

- **Embedded Runner (`ui/app.py`)**: The Streamlit application directly imports the `HostAgent`'s code and runs its ADK `Runner` within the same process. Communication is instant (a Python function call), but it's a tightly coupled, monolithic application.
- **Decoupled A2A Client (`ui/a2a_app.py`)**: The Streamlit application acts as a pure A2A client. It communicates with the `HostAgent`'s A2A service over the network via HTTP. This is a more robust, scalable, and production-ready architecture that demonstrates the true power of decoupled multi-agent systems.

---

## 5. The A2A Communication Flow (Send & Poll)

At its heart, the A2A communication in this project follows a simple but powerful "Send & Poll" pattern. The client never gets the final answer immediately; instead, it gets a "ticket" (a `taskId`) and has to check back until the job is done.

```mermaid
sequenceDiagram
    participant Client
    participant A2A Server

    Client->>+A2A Server: 1. Send Message (POST /tasks/send)<br/>Payload: { message: { text: "Do a thing" } }
    A2A Server-->>-Client: 2. Immediate Response<br/>Payload: { result: { taskId: "abc-123" } }

    loop Until task is done
        Client->>+A2A Server: 3. Poll Status (GET /tasks/get?id=abc-123)
        A2A Server-->>-Client: 4. Task Status Response<br/>Payload: { result: { status: "working", ... } }
    end

    Client->>+A2A Server: 5. Final Poll
    A2A Server-->>-Client: 6. Final Task Response<br/>Payload: { result: { status: "completed", artifacts: [...] } }
```

### Phase 1: Kicking off the Task

- **What the Client Sends**: A `SendMessageRequest`. This is a JSON object that wraps the user's `message`.
- **What the Server Responds With**: A `SendMessageSuccessResponse`. This response is **immediate** and does **not** contain the agent's final answer. Instead, its most important content is the `taskId`.

### Phase 2: Retrieving the Result

- **What the Client Sends**: A series of `GetTaskRequest`s, sent in a loop every few seconds. Each request simply asks for the status of the `taskId` received in Phase 1.
- **What the Server Responds With**: A `GetTaskSuccessResponse` containing the full `Task` object. The client checks `task.status.state`:
  - If the state is `working`, the client waits and sends another `GetTaskRequest`.
  - If the state is `completed`, the client stops the loop.
- **Where's the Final Answer?**: The final result is found in the completed `Task` object. For complex, orchestrated results, this is typically inside the `task.artifacts` array. For simpler, direct responses, it may be in the task's message `history`.

### Example JSON Payloads

These are simplified examples of the JSON data being sent and received.

#### 1. Client Sends Message (Request Body for `POST /tasks/send`)

```json
{
  "id": "a-unique-request-id",
  "jsonrpc": "2.0",
  "method": "tasks_send",
  "params": {
    "message": {
      "role": "user",
      "parts": [
        {
          "text": "Search my Notion workspace for 'sermon notes'"
        }
      ],
      "messageId": "a-unique-message-id",
      "contextId": "an-id-for-the-whole-conversation"
    }
  }
}
```

#### 2. Server Responds with TaskID (Response Body)

```json
{
  "id": "a-unique-request-id",
  "jsonrpc": "2.0",
  "result": {
    "taskId": "abc-123",
    "messageId": "server-generated-message-id",
    "role": "agent",
    "parts": []
  }
}
```

_The client now uses `"taskId": "abc-123"` for polling._

#### 3. Server Responds with Final Task (Response Body for `GET /tasks/get`)

```json
{
  "id": "another-unique-request-id",
  "jsonrpc": "2.0",
  "result": {
    "id": "abc-123",
    "status": {
      "state": "completed"
    },
    "artifacts": [
      {
        "role": "agent",
        "parts": [
          {
            "text": "Here are the sermon notes I found. I have also converted the text to speech as requested."
          }
        ]
      }
    ]
  }
}
```

_The client finds the final answer inside the `artifacts` array. This example shows a final text response from the `HostAgent` after it has completed an orchestrated task._
