"""Integration tests for Reddit Agent A2A Service.

This test module:
1. Starts the Reddit agent A2A service on a test port.
2. Imports and runs test functions from the `reddit_agent/test_client.py`.
3. Verifies that the agent's A2A service is healthy and responds correctly to test scenarios.
"""

import asyncio
import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from dotenv import load_dotenv

# Import test client utilities from reddit_agent/test_client.py
sys.path.append(str(Path(__file__).parent.parent))
try:
    # Import the test functions from the standalone test client.
    from reddit_agent.test_client import (
        run_reddit_fetch_hot_threads_test,
        run_reddit_summarize_posts_test,
    )
    TEST_CLIENT_AVAILABLE = True
except ImportError:
    TEST_CLIENT_AVAILABLE = False
    print("Warning: Could not import reddit_agent.test_client")

from a2a.client import A2AClient
from a2a.types import (
    GetTaskRequest,
    GetTaskResponse,
    GetTaskSuccessResponse,
    MessageSendParams,
    SendMessageRequest,
    SendMessageResponse,
    SendMessageSuccessResponse,
    TaskQueryParams,
)

# Load environment variables
load_dotenv()

# Test configuration
TEST_HOST = "localhost"
TEST_PORT_REDDIT = 8004
AGENT_URL_REDDIT = f"http://{TEST_HOST}:{TEST_PORT_REDDIT}"
STARTUP_TIMEOUT = 45  # Allow more time for the agent and its MCP subprocess to start.
TASK_TIMEOUT = 30 # General task timeout, can be overridden

class RedditAgentFixture:
    """Fixture to manage Reddit agent lifecycle for testing."""

    def __init__(self, host: str = TEST_HOST, port: int = TEST_PORT_REDDIT):
        self.host = host
        self.port = port
        self.agent_url = f"http://{host}:{port}"
        self.process: subprocess.Popen | None = None

    async def start_agent(self) -> None:
        """Start the Reddit agent A2A service."""
        # Reddit MCP server (@mcap/reddit-mcp-server) typically does not require API keys
        # passed as environment variables to the agent itself.
        # Auth (if any) is usually handled by the MCP server's own configuration
        # or through OAuth flow if it interacts with Reddit API on behalf of a user.
        # For this test setup, we assume the MCP server can run without explicit API keys
        # or uses its own internal/default configuration for basic/test queries.

        # Start the agent service
        cmd = [
            "python", "-m", "reddit_agent", # Changed to run reddit_agent
            "--host", self.host,
            "--port", str(self.port)
        ]

        print(f"Starting Reddit Agent with command: {' '.join(cmd)}")
        self.process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )

        await self._wait_for_service()

    async def stop_agent(self) -> None:
        """Stop the Reddit agent A2A service."""
        if self.process:
            print(f"Stopping Reddit Agent (PID: {self.process.pid})...")
            self.process.terminate()
            try:
                stdout, stderr = self.process.communicate(timeout=15)
                print(f"Reddit Agent STDOUT:\n{stdout}")
                print(f"Reddit Agent STDERR:\n{stderr}")
            except subprocess.TimeoutExpired:
                print(f"Reddit Agent (PID: {self.process.pid}) did not terminate gracefully, killing...")
                self.process.kill()
                stdout, stderr = self.process.communicate() # Capture output after kill
                print(f"Reddit Agent STDOUT after kill:\n{stdout}")
                print(f"Reddit Agent STDERR after kill:\n{stderr}")
            self.process = None
            print("Reddit Agent stopped.")

    async def _wait_for_service(self) -> None:
        """Wait for the agent service to be ready to accept connections."""
        start_time = time.time()
        print(f"Waiting for Reddit agent to start at {self.agent_url}...")

        while time.time() - start_time < STARTUP_TIMEOUT:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    response = await client.get(f"{self.agent_url}/.well-known/agent.json")
                    if response.status_code == 200:
                        print("Reddit agent service is ready.")
                        return
            except (httpx.ConnectError, httpx.TimeoutException):
                pass # Service not ready yet

            if self.process and self.process.poll() is not None:
                # Process terminated prematurely
                stdout, stderr = self.process.communicate()
                raise RuntimeError(
                    f"Reddit agent process terminated unexpectedly.\n"
                    f"Return Code: {self.process.returncode}\n"
                    f"STDOUT: {stdout}\n"
                    f"STDERR: {stderr}"
                )
            await asyncio.sleep(1)

        # If we get here, the service didn't start in time
        if self.process:
            stdout, stderr = self.process.communicate() # Ensure we capture output
            raise RuntimeError(
                f"Reddit agent failed to start at {self.agent_url} within {STARTUP_TIMEOUT}s.\n"
                f"STDOUT: {stdout}\n"
                f"STDERR: {stderr}"
            )
        else: # Should not happen if process was set
             raise RuntimeError(f"Reddit agent failed to start at {self.agent_url} within {STARTUP_TIMEOUT}s. Process was None.")


@pytest_asyncio.fixture
async def reddit_agent():
    """Pytest fixture to start and stop the Reddit agent on a standard port."""
    # Using the primary port for the main reddit_agent fixture.
    agent_fixture = RedditAgentFixture(port=TEST_PORT_REDDIT)
    try:
        await agent_fixture.start_agent()
        yield agent_fixture
    finally:
        await agent_fixture.stop_agent()

@pytest_asyncio.fixture
async def reddit_agent_with_real_credentials():
    """
    Pytest fixture for the Reddit agent, intended for tests requiring live credentials.

    For the Reddit agent, "real credentials" typically refers to the configuration
    of the underlying MCP server (`@mcap/reddit-mcp-server`), which might need
    its own API keys to communicate with Reddit. This fixture starts the agent
    on a separate port to isolate tests that might make live calls.
    """
    # Using a different port (8006) for this fixture to avoid conflicts
    # and to clearly separate standard health checks from live functionality tests.
    agent_fixture = RedditAgentFixture(port=8006)
    try:
        await agent_fixture.start_agent()
        yield agent_fixture
    finally:
        await agent_fixture.stop_agent()


def create_send_message_payload(
    text: str, task_id: str | None = None, context_id: str | None = None
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        'message': {
            'role': 'user',
            'parts': [{'text': text}],
            'messageId': uuid4().hex,
        },
    }
    if task_id:
        payload['message']['taskId'] = task_id
    if context_id:
        payload['message']['contextId'] = context_id
    return payload

async def wait_for_task_completion(
    client: A2AClient, task_id: str, timeout: int = TASK_TIMEOUT
) -> tuple[str, Any]:
    start_time = time.time()
    while time.time() - start_time < timeout:
        get_request = GetTaskRequest(id=str(uuid4()), params=TaskQueryParams(id=task_id))
        get_response: GetTaskResponse = await client.get_task(get_request)

        if isinstance(get_response, GetTaskSuccessResponse) and get_response.result:
            task_result = get_response.result
            if task_result.status:
                task_status = task_result.status.state
                if task_status in ["completed", "failed"]:
                    return task_status, task_result
        await asyncio.sleep(2)
    raise TimeoutError(f"Task {task_id} did not complete within {timeout}s")


@pytest.mark.asyncio
async def test_reddit_agent_infrastructure_health(reddit_agent):
    """Test that the Reddit agent A2A service infrastructure is healthy."""
    async with httpx.AsyncClient(timeout=10.0) as httpx_client:
        response = await httpx_client.get(f"{reddit_agent.agent_url}/.well-known/agent.json")
        assert response.status_code == 200

        agent_card = response.json()
        # Name comes from reddit_agent/__main__.py
        assert agent_card["name"] == "Reddit Search Agent"
        assert agent_card["version"] == "1.0.0"
        assert "skills" in agent_card
        assert len(agent_card["skills"]) > 0

        # Verify Reddit search skill
        reddit_skill = next((skill for skill in agent_card["skills"] if skill["id"] == "reddit_search"), None)
        assert reddit_skill is not None
        assert "reddit" in reddit_skill["tags"]
        assert "search" in reddit_skill["tags"]


@pytest.mark.asyncio
async def test_reddit_agent_infrastructure_error_handling(reddit_agent):
    """
    Test Reddit agent's error handling, e.g., if MCP server is unreachable or misconfigured.
    This test sends a query and expects a response, which might be an error message
    from the agent if the MCP server has issues. The key is that the agent itself
    handles this gracefully.
    """
    test_query = "Fetch top posts from r/nonexistentsubreddit12345"

    async with httpx.AsyncClient(timeout=20.0) as httpx_client:
        client = await A2AClient.get_client_from_agent_card_url(
            httpx_client, reddit_agent.agent_url
        )
        send_payload = create_send_message_payload(text=test_query)
        request = SendMessageRequest(id=str(uuid4()), params=MessageSendParams(**send_payload))
        send_response: SendMessageResponse = await client.send_message(request)

        if hasattr(send_response, 'root') and isinstance(send_response.root, SendMessageSuccessResponse):
            success_response = send_response.root
        elif isinstance(send_response, SendMessageSuccessResponse):
            success_response = send_response
        else:
            assert False, f"Unexpected response type: {type(send_response)}"

        assert success_response.result is not None
        agent_reply_data = success_response.result
        extracted_task_id: str | None = None

        if hasattr(agent_reply_data, 'taskId'): extracted_task_id = getattr(agent_reply_data, 'taskId', None)
        elif isinstance(agent_reply_data, dict): extracted_task_id = agent_reply_data.get('taskId')

        if extracted_task_id:
            task_status, task_result = await wait_for_task_completion(client, extracted_task_id, timeout=25)
            # Expecting completion, possibly with an error message in artifacts
            assert task_status in ["completed", "failed"]
            if task_status == "completed":
                assert task_result.artifacts is not None or task_result.status.message is not None
                # Further checks on artifact content if specific error messages are expected
        else: # Immediate response
            if hasattr(agent_reply_data, 'parts'):
                parts = getattr(agent_reply_data, 'parts', [])
                assert len(parts) > 0
                # Check for error message in direct response


@pytest.mark.asyncio
async def test_reddit_agent_using_test_client(reddit_agent_with_real_credentials):
    """Test Reddit agent using the standalone test_client.py functionality."""
    if not TEST_CLIENT_AVAILABLE:
        pytest.skip("reddit_agent.test_client module not available")

    try:
        # Use a longer timeout for the client as it runs multiple tests.
        async with httpx.AsyncClient(timeout=90.0) as httpx_client:
            client = await A2AClient.get_client_from_agent_card_url(
                httpx_client, reddit_agent_with_real_credentials.agent_url
            )
            print("\n🧪 Running Reddit tests via test_client.py functionality...")
            
            # Run both test functions from the client.
            await run_reddit_fetch_hot_threads_test(client)
            await run_reddit_summarize_posts_test(client)
            
            print("\n✅ Reddit test client functionality completed successfully.")

    except Exception as e:
        error_msg = f"Test using reddit_agent.test_client.py failed: {type(e).__name__}: {str(e)}"
        if "MCP server" in str(e) or "Connection closed" in str(e): # More generic MCP error check
            error_msg += "\n💡 MCP server connection or configuration issue."
        pytest.fail(error_msg)

@pytest.mark.asyncio
async def test_reddit_agent_real_fetch_functionality(reddit_agent_with_real_credentials):
    """Test actual Reddit fetch functionality.
    Assumes the backing MCP server can fetch from Reddit (e.g., public subreddits).
    """
    # A query that is likely to return results from a public subreddit
    test_query = "Fetch the top 1 hot post from r/test and include title and author."

    try:
        async with httpx.AsyncClient(timeout=45.0) as httpx_client:
            client = await A2AClient.get_client_from_agent_card_url(
                httpx_client, reddit_agent_with_real_credentials.agent_url
            )
            send_payload = create_send_message_payload(text=test_query)
            request = SendMessageRequest(id=str(uuid4()), params=MessageSendParams(**send_payload))
            send_response: SendMessageResponse = await client.send_message(request)

            if hasattr(send_response, 'root') and isinstance(send_response.root, SendMessageSuccessResponse):
                success_response = send_response.root
            elif isinstance(send_response, SendMessageSuccessResponse):
                success_response = send_response
            else:
                assert False, f"Unexpected response type: {type(send_response)}"
            assert success_response.result is not None
            agent_reply_data = success_response.result

            response_text_content = ""
            task_id_to_poll = None

            if hasattr(agent_reply_data, 'taskId') and getattr(agent_reply_data, 'taskId'):
                task_id_to_poll = getattr(agent_reply_data, 'taskId')
            elif isinstance(agent_reply_data, dict) and agent_reply_data.get('taskId'):
                task_id_to_poll = agent_reply_data.get('taskId')

            if task_id_to_poll:
                print(f"Polling task ID: {task_id_to_poll}")
                status, task_data = await wait_for_task_completion(client, task_id_to_poll, timeout=40)
                assert status == "completed", f"Task failed or timed out. Status: {status}, Data: {task_data}"
                if task_data.artifacts:
                    for artifact in task_data.artifacts:
                        if isinstance(artifact, dict) and artifact.get("parts"):
                            for part in artifact["parts"]:
                                if isinstance(part, dict) and part.get("text"):
                                    response_text_content += part["text"] + " "
                elif task_data.status and task_data.status.message: # Check status message if no artifacts
                     response_text_content = task_data.status.message

            elif hasattr(agent_reply_data, 'parts'): # Immediate response
                for part_item in getattr(agent_reply_data, 'parts', []):
                    current_part_text = ""
                    if hasattr(part_item, 'root') and hasattr(part_item.root, 'text'):
                         current_part_text = getattr(part_item.root, 'text', "")
                    elif hasattr(part_item, 'text'):
                         current_part_text = getattr(part_item, 'text', "")
                    response_text_content += current_part_text + " "

            response_text_content = response_text_content.strip().lower()
            print(f"Full response text for validation: {response_text_content}")

            assert response_text_content, "No text content in final response from agent."
            # Check for indicators of successful Reddit data retrieval
            # These are generic; specific keywords depend on MCP output format
            assert "error" not in response_text_content or "no results found" in response_text_content, f"Response indicates an error: {response_text_content}"
            # If "no results found" is okay for r/test, then this passes. Otherwise, more specific positive indicators needed.
            # e.g. assert "title" in response_text_content and "author" in response_text_content
            # For r/test, it might not always have posts, so "no results found" could be valid.
            # A more robust test might use a subreddit guaranteed to have content or mock the MCP.

    except Exception as e:
        error_msg = f"Reddit real fetch test failed: {type(e).__name__}: {str(e)}"
        if "MCP server" in str(e) or "Connection closed" in str(e):
            error_msg += "\n💡 MCP server connection or configuration issue."
        pytest.fail(error_msg)

if __name__ == "__main__":
    """Run the integration tests directly."""
    exit_code = pytest.main([__file__, "-v", "-s"]) # -s for stdout
    sys.exit(exit_code)
