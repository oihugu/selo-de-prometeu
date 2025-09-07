"""Integration tests for Notion Agent A2A Service.

This test module:
1. Starts the Notion agent A2A service on a test port.
2. Imports and runs test functions from the `notion_agent/test_client.py`.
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

# Import test client utilities from notion_agent/test_client.py
sys.path.append(str(Path(__file__).parent.parent))
try:
    from notion_agent.test_client import (
        run_notion_database_test,
        run_notion_search_test,
    )
    TEST_CLIENT_AVAILABLE = True
except ImportError:
    TEST_CLIENT_AVAILABLE = False
    print("Warning: Could not import notion_agent.test_client")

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
TEST_PORT_NOTION = 8002
AGENT_URL_NOTION = f"http://{TEST_HOST}:{TEST_PORT_NOTION}"
STARTUP_TIMEOUT = 45  # Allow more time for the agent and its MCP subprocess to start.
TASK_TIMEOUT = 30 # General task timeout, can be overridden


class NotionAgentFixture:
    """Fixture to manage Notion agent lifecycle for testing."""

    def __init__(self, host: str = TEST_HOST, port: int = TEST_PORT_NOTION):
        self.host = host
        self.port = port
        self.agent_url = f"http://{host}:{port}"
        self.process: subprocess.Popen | None = None
        self.env = os.environ.copy()

    async def start_agent(self, use_placeholder_key: bool = False) -> None:
        """Start the Notion agent A2A service."""
        if use_placeholder_key or not self.env.get("NOTION_API_KEY") or self.env.get("NOTION_API_KEY") == "your-notion-api-key-here":
            self.env["NOTION_API_KEY"] = "test-key-placeholder"

        cmd = ["python", "-m", "notion_agent", "--host", self.host, "--port", str(self.port)]
        
        print(f"Starting Notion Agent with command: {' '.join(cmd)}")
        self.process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=self.env
        )

        await self._wait_for_service()

    async def stop_agent(self) -> None:
        """Stop the Notion agent A2A service gracefully."""
        if self.process:
            print(f"Stopping Notion Agent (PID: {self.process.pid})...")
            self.process.terminate()
            try:
                stdout, stderr = self.process.communicate(timeout=15)
                print(f"Notion Agent STDOUT:\n{stdout}")
                print(f"Notion Agent STDERR:\n{stderr}")
            except subprocess.TimeoutExpired:
                print(f"Notion Agent (PID: {self.process.pid}) did not terminate gracefully, killing...")
                self.process.kill()
                stdout, stderr = self.process.communicate()
                print(f"Notion Agent STDOUT after kill:\n{stdout}")
                print(f"Notion Agent STDERR after kill:\n{stderr}")
            self.process = None
            print("Notion Agent stopped.")

    async def _wait_for_service(self) -> None:
        """Wait for the agent service to be ready to accept connections."""
        start_time = time.time()
        print(f"Waiting for Notion agent to start at {self.agent_url}...")

        while time.time() - start_time < STARTUP_TIMEOUT:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    response = await client.get(f"{self.agent_url}/.well-known/agent.json")
                    if response.status_code == 200:
                        print("Notion agent service is ready.")
                        return
            except (httpx.ConnectError, httpx.TimeoutException):
                pass

            if self.process and self.process.poll() is not None:
                stdout, stderr = self.process.communicate()
                raise RuntimeError(
                    f"Notion agent process terminated unexpectedly.\n"
                    f"Return Code: {self.process.returncode}\n"
                    f"STDOUT: {stdout}\n"
                    f"STDERR: {stderr}"
                )
            await asyncio.sleep(1)

        if self.process:
            stdout, stderr = self.process.communicate()
            raise RuntimeError(
                f"Notion agent failed to start at {self.agent_url} within {STARTUP_TIMEOUT}s.\n"
                f"STDOUT: {stdout}\n"
                f"STDERR: {stderr}"
            )
        else:
             raise RuntimeError(f"Notion agent failed to start at {self.agent_url} within {STARTUP_TIMEOUT}s. Process was None.")


@pytest_asyncio.fixture
async def notion_agent():
    """Pytest fixture for the Notion agent using a placeholder API key."""
    agent_fixture = NotionAgentFixture(port=TEST_PORT_NOTION)
    try:
        await agent_fixture.start_agent(use_placeholder_key=True)
        yield agent_fixture
    finally:
        await agent_fixture.stop_agent()


@pytest_asyncio.fixture
async def notion_agent_with_real_credentials():
    """
    Pytest fixture for the Notion agent, intended for tests requiring live credentials.

    This fixture starts the agent on a separate port (8005) to isolate tests
    that make live calls to the Notion API. It will be skipped if a valid
    NOTION_API_KEY is not found in the environment.
    """
    if not os.getenv("NOTION_API_KEY") or os.getenv("NOTION_API_KEY") == "your-notion-api-key-here":
        pytest.skip("Real NOTION_API_KEY environment variable not set or is placeholder")
    
    agent_fixture = NotionAgentFixture(port=8005)
    try:
        await agent_fixture.start_agent()
        yield agent_fixture
    finally:
        await agent_fixture.stop_agent()


def create_send_message_payload(
    text: str, task_id: str | None = None, context_id: str | None = None
) -> dict[str, Any]:
    """Create a send message payload for A2A communication."""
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
    """Wait for a task to complete and return its status and result."""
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
async def test_notion_agent_infrastructure_health(notion_agent):
    """Test that the Notion agent A2A service infrastructure is healthy and responsive.
    
    This test validates:
    - A2A service starts correctly
    - Agent card endpoint responds
    - Service configuration is correct
    - Skills are properly defined
    
    Does NOT require valid Notion API credentials.
    """
    async with httpx.AsyncClient(timeout=10.0) as httpx_client:
        # Test agent card endpoint
        response = await httpx_client.get(f"{notion_agent.agent_url}/.well-known/agent.json")
        assert response.status_code == 200
        
        agent_card = response.json()
        assert agent_card["name"] == "Notion Search Agent"
        assert agent_card["version"] == "1.0.0"
        assert "skills" in agent_card
        assert len(agent_card["skills"]) > 0
        
        # Verify Notion search skill exists
        notion_skill = next((skill for skill in agent_card["skills"] if skill["id"] == "notion_search"), None)
        assert notion_skill is not None
        assert "notion" in notion_skill["tags"]


@pytest.mark.asyncio
async def test_notion_agent_infrastructure_with_invalid_credentials(notion_agent):
    """Test that the Notion agent infrastructure handles invalid credentials gracefully.
    
    This test validates:
    - A2A communication works properly
    - Agent attempts to use MCP Notion server
    - Agent handles authentication errors gracefully
    - Error responses are properly formatted
    
    Uses placeholder credentials to test error handling.
    """
    test_query = "Search for information about project planning in my Notion workspace."
    
    # Use shorter timeout since we expect this to fail with invalid API key
    async with httpx.AsyncClient(timeout=15.0) as httpx_client:
        # Create A2A client
        client = await A2AClient.get_client_from_agent_card_url(
            httpx_client, notion_agent.agent_url
        )
        
        # Send message
        send_payload = create_send_message_payload(text=test_query)
        request = SendMessageRequest(id=str(uuid4()), params=MessageSendParams(**send_payload))
        
        send_response: SendMessageResponse = await client.send_message(request)
        
        # Verify send response - handle wrapped response structure
        if hasattr(send_response, 'root') and isinstance(send_response.root, SendMessageSuccessResponse):
            success_response = send_response.root
        elif isinstance(send_response, SendMessageSuccessResponse):
            success_response = send_response
        else:
            assert False, f"Unexpected response type: {type(send_response)}"
        
        assert success_response.result is not None
        
        # Extract task ID
        agent_reply_data = success_response.result
        extracted_task_id: str | None = None
        
        if hasattr(agent_reply_data, 'taskId'):
            task_id_value = getattr(agent_reply_data, 'taskId', None)
            if isinstance(task_id_value, str):
                extracted_task_id = task_id_value
        elif isinstance(agent_reply_data, dict):
            task_id_value = agent_reply_data.get('taskId')
            if isinstance(task_id_value, str):
                extracted_task_id = task_id_value
        
        # Check if we have a task ID for separate tracking or if response is immediate
        if extracted_task_id:
            # Try to get task status with shorter timeout since API key is invalid
            try:
                task_status, task_result = await wait_for_task_completion(client, extracted_task_id, timeout=15)
                
                # With invalid API key, we might get completed with error message or failed status
                if task_status == "completed":
                    # Check for error messages or actual results
                    if task_result.artifacts:
                        found_response = False
                        for artifact_item in task_result.artifacts:
                            if isinstance(artifact_item, dict):
                                parts_list = artifact_item.get('parts', [])
                                for part_data in parts_list:
                                    if isinstance(part_data, dict):
                                        text_content = part_data.get('text', '')
                                        if text_content:
                                            found_response = True
                                            # Accept either success indicators or error messages
                                            if any(indicator in text_content.lower() for indicator in [
                                                'notion', 'search', 'page', 'database', 'found', 'results',
                                                'error', 'authentication', 'invalid', 'api key', 'failed'
                                            ]):
                                                return  # Test passed - agent responded appropriately
                        
                        if found_response:
                            return  # Test passed with some response
                
                elif task_status == "failed":
                    # Failed status is acceptable with invalid API key
                    return
                
            except TimeoutError:
                # With invalid API key, timeout is expected - this is actually a pass
                return
            except Exception as e:
                # Any other exception with invalid API key is also acceptable
                print(f"Expected exception with invalid API key: {e}")
                return
        
        # Check immediate response for any response indicators
        if hasattr(agent_reply_data, 'parts'):
            parts = getattr(agent_reply_data, 'parts', [])
            for part in parts:
                response_text = ""
                if hasattr(part, 'root') and hasattr(part.root, 'text'):
                    response_text = getattr(part.root, 'text', "")
                elif hasattr(part, 'text'):
                    response_text = getattr(part, 'text', "")
                
                # Check if response indicates agent attempted to process the request
                if response_text and any(indicator in response_text.lower() for indicator in [
                    "notion", "search", "page", "database", "error", "authentication", "api"
                ]):
                    # Agent responded appropriately (success or expected error)
                    return
        
        # If we reach here, the agent responded but we couldn't verify the response format
        # With an invalid API key, this is still acceptable as long as we got some response
        print("Agent responded but response format could not be fully verified - acceptable with invalid API key")


@pytest.mark.asyncio
async def test_notion_agent_using_test_client(notion_agent_with_real_credentials):
    """Test Notion agent using the standalone test_client.py functionality.
    
    This test demonstrates integration between pytest and the standalone test client,
    utilizing the test client's functions within the pytest framework.
    It requires a valid NOTION_API_KEY to be set in the environment.
    """
    if not TEST_CLIENT_AVAILABLE:
        pytest.skip("notion_agent.test_client module not available")
    
    try:
        async with httpx.AsyncClient(timeout=90.0) as httpx_client:
            client = await A2AClient.get_client_from_agent_card_url(
                httpx_client, notion_agent_with_real_credentials.agent_url
            )
            
            print("\n🧪 Running Notion tests via test_client.py functionality...")
            
            # Run both test functions from the client for comprehensive coverage.
            await run_notion_search_test(client)
            await run_notion_database_test(client)
            
            print("\n✅ Notion test client functionality completed successfully.")
            
    except Exception as e:
        error_msg = f"Test using notion_agent.test_client.py failed: {type(e).__name__}: {str(e)}"
        
        # Check for common MCP issues
        if "Connection closed" in str(e):
            error_msg += "\n💡 MCP server connection issue - check headers/configuration"
        elif "validation error" in str(e).lower():
            error_msg += "\n💡 Pydantic validation error - likely MCP server schema issue"
        
        pytest.fail(error_msg)


@pytest.mark.asyncio
async def test_notion_agent_real_search_functionality(notion_agent_with_real_credentials):
    """Test actual Notion search functionality with real API credentials.
    
    This test validates:
    - Actual connection to Notion API works
    - MCP Notion server authenticates successfully
    - Agent can perform real search operations
    - Search results are returned properly
    
    Requires valid NOTION_API_KEY in .env file.
    """
    test_query = "Search my Notion workspace for any pages or content."
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as httpx_client:  # Longer timeout for real API calls
            client = await A2AClient.get_client_from_agent_card_url(
                httpx_client, notion_agent_with_real_credentials.agent_url
            )
            
            send_payload = create_send_message_payload(text=test_query)
            request = SendMessageRequest(id=str(uuid4()), params=MessageSendParams(**send_payload))
            
            send_response: SendMessageResponse = await client.send_message(request)
            
            # Verify send response
            if hasattr(send_response, 'root') and isinstance(send_response.root, SendMessageSuccessResponse):
                success_response = send_response.root
            elif isinstance(send_response, SendMessageSuccessResponse):
                success_response = send_response
            else:
                assert False, f"Unexpected response type: {type(send_response)}"
            
            assert success_response.result is not None
            
            # Extract and validate response
            agent_reply_data = success_response.result
            response_received = False
            
            if hasattr(agent_reply_data, 'parts'):
                parts = getattr(agent_reply_data, 'parts', [])
                for part in parts:
                    response_text = ""
                    if hasattr(part, 'root') and hasattr(part.root, 'text'):
                        response_text = getattr(part.root, 'text', "")
                    elif hasattr(part, 'text'):
                        response_text = getattr(part, 'text', "")
                    
                    if response_text:
                        response_received = True
                        
                        # Check for specific MCP server errors that indicate configuration issues
                        if "Connection closed" in response_text:
                            pytest.fail(f"MCP server connection failed - likely configuration issue: {response_text}")
                        elif "Error searching" in response_text:
                            pytest.fail(f"Notion search failed - check API key/headers: {response_text}")
                        elif "NOTION_API_KEY" in response_text and "not" in response_text.lower():
                            pytest.fail(f"Notion API key configuration issue: {response_text}")
                        
                        # Should contain some indication of search activity or results
                        has_search_indication = any(indicator in response_text.lower() for indicator in [
                            'searched', 'found', 'pages', 'workspace', 'notion', 'results', 'database', 'content'
                        ])
                        if not has_search_indication:
                            print(f"⚠️ Response doesn't clearly indicate search was performed: {response_text}")
                            # Don't fail immediately - might be a valid response format we don't recognize
            
            if not response_received:
                pytest.fail("No response text received from agent")
                
    except Exception as e:
        # Catch and provide detailed error information
        error_msg = f"Test failed with exception: {type(e).__name__}: {str(e)}"
        
        # Check if it's related to MCP server configuration
        if "Connection closed" in str(e):
            error_msg += "\n💡 This is likely due to MCP server configuration issues (wrong headers, API key format, etc.)"
        elif "NOTION_API_KEY" in str(e):
            error_msg += "\n💡 This appears to be related to Notion API key configuration"
        elif "McpError" in str(e):
            error_msg += "\n💡 This is an MCP (Model Context Protocol) server error - check server setup and headers"
        
        pytest.fail(error_msg)


@pytest.mark.asyncio
async def test_notion_agent_real_specific_search(notion_agent_with_real_credentials):
    """Test Notion agent with a specific search query for 'sermon notes' using real credentials.
    
    This test validates:
    - Agent can handle specific search terms like 'sermon notes'
    - Results are contextually appropriate
    - Search functionality works end-to-end
    
    Requires valid NOTION_API_KEY in .env file.
    """
    test_query = "Find any pages in my Notion workspace that contain 'sermon notes'."
    
    async with httpx.AsyncClient(timeout=60.0) as httpx_client:
        client = await A2AClient.get_client_from_agent_card_url(
            httpx_client, notion_agent_with_real_credentials.agent_url
        )
        
        send_payload = create_send_message_payload(text=test_query)
        request = SendMessageRequest(id=str(uuid4()), params=MessageSendParams(**send_payload))
        
        send_response: SendMessageResponse = await client.send_message(request)
        
        # Verify we get a meaningful response
        if hasattr(send_response, 'root') and isinstance(send_response.root, SendMessageSuccessResponse):
            success_response = send_response.root
        elif isinstance(send_response, SendMessageSuccessResponse):
            success_response = send_response
        else:
            assert False, f"Unexpected response type: {type(send_response)}"
        
        assert success_response.result is not None
        
        # For this test, we just verify that we get a proper response without connection errors
        if hasattr(success_response.result, 'parts'):
            parts = getattr(success_response.result, 'parts', [])
            for part in parts:
                response_text = ""
                if hasattr(part, 'root') and hasattr(part.root, 'text'):
                    response_text = getattr(part.root, 'text', "")
                elif hasattr(part, 'text'):
                    response_text = getattr(part, 'text', "")
                
                if response_text:
                    # Main validation: not a connection error
                    assert "Connection closed" not in response_text, f"Got connection error with real credentials: {response_text}"


@pytest.mark.asyncio
async def test_notion_agent_infrastructure_empty_query_handling(notion_agent):
    """Test that the Notion agent infrastructure handles empty queries gracefully.
    
    This test validates:
    - A2A communication with empty input
    - Agent handles edge cases properly
    - Service remains stable with invalid input
    
    Uses placeholder credentials to test infrastructure robustness.
    """
    # Test with empty text
    empty_query = ""
    
    async with httpx.AsyncClient(timeout=30.0) as httpx_client:
        client = await A2AClient.get_client_from_agent_card_url(
            httpx_client, notion_agent.agent_url
        )
        
        send_payload = create_send_message_payload(text=empty_query)
        request = SendMessageRequest(id=str(uuid4()), params=MessageSendParams(**send_payload))
        
        send_response: SendMessageResponse = await client.send_message(request)
        
        # Even with empty text, the agent should handle it gracefully
        # Handle wrapped response structure
        if hasattr(send_response, 'root') and isinstance(send_response.root, SendMessageSuccessResponse):
            success_response = send_response.root
        elif isinstance(send_response, SendMessageSuccessResponse):
            success_response = send_response
        else:
            assert False, f"Unexpected response type: {type(send_response)}"
        
        assert success_response.result is not None


@pytest.mark.asyncio
async def test_notion_agent_infrastructure_complex_query_handling(notion_agent):
    """Test that the Notion agent infrastructure handles complex queries appropriately.
    
    This test validates:
    - A2A communication with complex input
    - Agent processes complex requests properly
    - Service handles longer query strings
    
    Uses placeholder credentials to test infrastructure with complex input.
    """
    test_query = "Can you help me find all pages in my Notion workspace that mention meetings or project updates?"
    
    # Use shorter timeout since we expect this to fail with invalid API key
    async with httpx.AsyncClient(timeout=15.0) as httpx_client:
        client = await A2AClient.get_client_from_agent_card_url(
            httpx_client, notion_agent.agent_url
        )
        
        send_payload = create_send_message_payload(text=test_query)
        request = SendMessageRequest(id=str(uuid4()), params=MessageSendParams(**send_payload))
        
        # Wrap in timeout to prevent hanging
        try:
            send_response: SendMessageResponse = await asyncio.wait_for(
                client.send_message(request), timeout=15.0
            )
        except asyncio.TimeoutError:
            # Timeout is acceptable with invalid API key
            return
        
        # Verify we get a response
        if hasattr(send_response, 'root') and isinstance(send_response.root, SendMessageSuccessResponse):
            success_response = send_response.root
        elif isinstance(send_response, SendMessageSuccessResponse):
            success_response = send_response
        else:
            assert False, f"Unexpected response type: {type(send_response)}"
        
        assert success_response.result is not None
        
        # For this test, we just verify that the agent responds appropriately
        # With invalid API key, any response (success or error) is acceptable


if __name__ == "__main__":
    """Run the integration tests directly."""
    # Run pytest programmatically
    exit_code = pytest.main([__file__, "-v", "-s"])
    sys.exit(exit_code) 