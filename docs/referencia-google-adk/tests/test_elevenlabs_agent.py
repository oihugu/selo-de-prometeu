"""Integration tests for ElevenLabs Agent A2A Service.

This test module:
1. Starts the ElevenLabs agent A2A service on the correct port
2. Runs test_client.py functionality against the running agent service
3. Verifies successful A2A communication and agent responses
"""

import asyncio
import os
import subprocess
import time
import traceback
from typing import Any
from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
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
from dotenv import load_dotenv

# Import test client utilities from elevenlabs_agent/test_client.py
from elevenlabs_agent.test_client import run_agent_test as run_elevenlabs_test_client

# Load environment variables
load_dotenv()

# Test configuration
TEST_HOST = "localhost"
TEST_PORT = 8003
AGENT_URL = f"http://{TEST_HOST}:{TEST_PORT}"
STARTUP_TIMEOUT = 30  # seconds to wait for agent to start
TASK_TIMEOUT = 60  # seconds to wait for task completion


class ElevenLabsAgentFixture:
    """Fixture to manage ElevenLabs agent lifecycle for testing."""
    
    def __init__(self, host: str = TEST_HOST, port: int = TEST_PORT):
        self.host = host
        self.port = port
        self.agent_url = f"http://{host}:{port}"
        self.process: subprocess.Popen | None = None
        self.env = os.environ.copy()
    
    async def start_agent(self, use_placeholder_key: bool = False) -> None:
        """Start the ElevenLabs agent A2A service."""
        if use_placeholder_key or not self.env.get("ELEVENLABS_API_KEY"):
            self.env["ELEVENLABS_API_KEY"] = "test-key-placeholder"
        elif not os.getenv("ELEVENLABS_API_KEY"):
             pytest.skip("ELEVENLABS_API_KEY environment variable not set")
        
        # Start the agent service
        cmd = [
            "python", "-m", "elevenlabs_agent",
            "--host", self.host,
            "--port", str(self.port)
        ]
        
        print(f"Starting ElevenLabs Agent with command: {' '.join(cmd)}")
        self.process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=self.env
        )
        
        # Wait for the service to be ready
        await self._wait_for_service()
    
    async def stop_agent(self) -> None:
        """Stop the ElevenLabs agent A2A service gracefully."""
        if self.process:
            print(f"Stopping ElevenLabs Agent (PID: {self.process.pid})...")
            self.process.terminate()
            try:
                stdout, stderr = self.process.communicate(timeout=15)
                print(f"ElevenLabs Agent STDOUT:\n{stdout}")
                print(f"ElevenLabs Agent STDERR:\n{stderr}")
            except subprocess.TimeoutExpired:
                print(f"ElevenLabs Agent (PID: {self.process.pid}) did not terminate gracefully, killing...")
                self.process.kill()
                stdout, stderr = self.process.communicate()
                print(f"ElevenLabs Agent STDOUT after kill:\n{stdout}")
                print(f"ElevenLabs Agent STDERR after kill:\n{stderr}")
            self.process = None
            print("ElevenLabs Agent stopped.")
    
    async def _wait_for_service(self) -> None:
        """Wait for the agent service to be ready to accept connections."""
        start_time = time.time()
        print(f"Waiting for ElevenLabs agent to start at {self.agent_url}...")
        
        while time.time() - start_time < STARTUP_TIMEOUT:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    response = await client.get(f"{self.agent_url}/.well-known/agent.json")
                    if response.status_code == 200:
                        print("ElevenLabs agent service is ready.")
                        return
            except (httpx.ConnectError, httpx.TimeoutException):
                pass # Service not ready yet
            
            if self.process and self.process.poll() is not None:
                stdout, stderr = self.process.communicate()
                raise RuntimeError(
                    f"ElevenLabs agent process terminated unexpectedly.\n"
                    f"Return Code: {self.process.returncode}\n"
                    f"STDOUT: {stdout}\n"
                    f"STDERR: {stderr}"
                )

            await asyncio.sleep(1)
        
        # If we get here, the service didn't start in time
        if self.process:
            stdout, stderr = self.process.communicate()
            raise RuntimeError(
                f"ElevenLabs agent failed to start within {STARTUP_TIMEOUT}s.\n"
                f"STDOUT: {stdout}\n"
                f"STDERR: {stderr}"
            )


@pytest_asyncio.fixture
async def elevenlabs_agent_with_real_credentials():
    """Pytest fixture to start and stop the ElevenLabs agent for testing with real credentials."""
    agent_fixture = ElevenLabsAgentFixture()
    
    try:
        await agent_fixture.start_agent()
        yield agent_fixture
    finally:
        await agent_fixture.stop_agent()


@pytest_asyncio.fixture
async def elevenlabs_agent_with_placeholder_credentials():
    """Pytest fixture to start and stop the ElevenLabs agent for testing with placeholder credentials."""
    agent_fixture = ElevenLabsAgentFixture(port=8008) # Use a different port
    
    try:
        await agent_fixture.start_agent(use_placeholder_key=True)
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
async def test_elevenlabs_agent_health(elevenlabs_agent_with_placeholder_credentials):
    """Test that the ElevenLabs agent service is healthy and responsive."""
    agent_fixture = elevenlabs_agent_with_placeholder_credentials
    async with httpx.AsyncClient(timeout=10.0) as httpx_client:
        # Test agent card endpoint
        response = await httpx_client.get(f"{agent_fixture.agent_url}/.well-known/agent.json")
        assert response.status_code == 200
        
        agent_card = response.json()
        assert agent_card["name"] == "ElevenLabs TTS Agent"
        assert agent_card["version"] == "1.0.0"
        assert "skills" in agent_card
        assert len(agent_card["skills"]) > 0
        
        # Verify TTS skill exists
        tts_skill = next((skill for skill in agent_card["skills"] if skill["id"] == "text_to_speech"), None)
        assert tts_skill is not None
        assert "elevenlabs" in tts_skill["tags"]


@pytest.mark.asyncio
async def test_elevenlabs_agent_using_test_client(elevenlabs_agent_with_real_credentials):
    """Test the core TTS functionality of the ElevenLabs agent by running its standalone test client."""
    agent_fixture = elevenlabs_agent_with_real_credentials
    try:
        async with httpx.AsyncClient(timeout=TASK_TIMEOUT) as httpx_client:
            # Create an A2A client to pass to the test function
            client = await A2AClient.get_client_from_agent_card_url(
                httpx_client, agent_fixture.agent_url
            )
            
            # Run the test function from the agent's test_client.py
            await run_elevenlabs_test_client(client)

    except Exception as e:
        pytest.fail(f"Test using elevenlabs_agent.test_client.py failed: {type(e).__name__}: {str(e)}")


@pytest.mark.asyncio
async def test_elevenlabs_agent_error_handling(elevenlabs_agent_with_placeholder_credentials):
    """Test error handling when sending invalid requests to the ElevenLabs agent."""
    agent_fixture = elevenlabs_agent_with_placeholder_credentials
    # Test with empty text
    empty_query = ""
    
    async with httpx.AsyncClient(timeout=30.0) as httpx_client:
        client = await A2AClient.get_client_from_agent_card_url(
            httpx_client, agent_fixture.agent_url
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


if __name__ == "__main__":
    """Run the integration tests directly."""
    import sys
    
    # Run pytest programmatically
    exit_code = pytest.main([__file__, "-v", "-s"])
    sys.exit(exit_code) 