"""Integration tests for Host Agent A2A Service.

This test module:
1. Starts all required agent A2A services (Host, Notion, ElevenLabs)
2. Runs test_client.py functionality against the running host agent service
3. Verifies successful A2A orchestration and multi-agent communication
"""

import asyncio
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

# Import test client utilities from host_agent/test_client.py
sys.path.append(str(Path(__file__).parent.parent))
try:
    from host_agent.test_client import (
        create_send_message_payload,
        print_json_response,
        run_all_tests,
        run_host_agent_test,
    )
    TEST_CLIENT_AVAILABLE = True
except ImportError:
    TEST_CLIENT_AVAILABLE = False
    print("Warning: Could not import host_agent.test_client")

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
HOST_AGENT_PORT = 8001
NOTION_AGENT_PORT = 8002
ELEVENLABS_AGENT_PORT = 8003

AGENT_URLS = {
    "host": f"http://{TEST_HOST}:{HOST_AGENT_PORT}",
    "notion": f"http://{TEST_HOST}:{NOTION_AGENT_PORT}",
    "elevenlabs": f"http://{TEST_HOST}:{ELEVENLABS_AGENT_PORT}"
}

STARTUP_TIMEOUT = 45  # seconds to wait for agents to start (longer for multi-agent)
TASK_TIMEOUT = 120    # seconds to wait for orchestration tasks (longer for multi-step)


class MultiAgentFixture:
    """Fixture to manage multi-agent lifecycle for Host Agent testing."""
    
    def __init__(self):
        self.processes: dict[str, subprocess.Popen | None] = {
            "notion": None,
            "elevenlabs": None,
            "host": None
        }
    
    async def start_all_agents(self) -> None:
        """Start all required agents for Host Agent testing."""
        # Check required API keys
        if not os.getenv("NOTION_API_KEY") or os.getenv("NOTION_API_KEY") == "your-notion-api-key-here":
            pytest.skip("NOTION_API_KEY environment variable not set or is placeholder")
        
        if not os.getenv("ELEVENLABS_API_KEY"):
            pytest.skip("ELEVENLABS_API_KEY environment variable not set")
        
        # Start child agents first
        await self._start_agent("notion", "notion_agent", NOTION_AGENT_PORT)
        await self._start_agent("elevenlabs", "elevenlabs_agent", ELEVENLABS_AGENT_PORT)
        
        # Start host agent last (depends on child agents)
        await self._start_agent("host", "host_agent", HOST_AGENT_PORT)
    
    async def stop_all_agents(self) -> None:
        """Stop all agents in reverse order gracefully."""
        # Stop host agent first
        await self._stop_agent("host")
        
        # Stop child agents
        await self._stop_agent("elevenlabs")
        await self._stop_agent("notion")
    
    async def _start_agent(self, agent_name: str, module_name: str, port: int) -> None:
        """Start a specific agent service."""
        cmd = [
            "python", "-m", module_name,
            "--host", TEST_HOST,
            "--port", str(port)
        ]
        
        print(f"Starting {agent_name.title()} Agent with command: {' '.join(cmd)}")
        self.processes[agent_name] = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        # Wait for the service to be ready
        await self._wait_for_service(agent_name, AGENT_URLS[agent_name])
    
    async def _stop_agent(self, agent_name: str) -> None:
        """Stop a specific agent service gracefully."""
        process = self.processes.get(agent_name)
        if process:
            print(f"Stopping {agent_name.title()} Agent (PID: {process.pid})...")
            process.terminate()
            try:
                stdout, stderr = process.communicate(timeout=15)
                print(f"{agent_name.title()} Agent STDOUT:\n{stdout}")
                print(f"{agent_name.title()} Agent STDERR:\n{stderr}")
            except subprocess.TimeoutExpired:
                print(f"{agent_name.title()} Agent (PID: {process.pid}) did not terminate gracefully, killing...")
                process.kill()
                stdout, stderr = process.communicate()
                print(f"{agent_name.title()} Agent STDOUT after kill:\n{stdout}")
                print(f"{agent_name.title()} Agent STDERR after kill:\n{stderr}")
            self.processes[agent_name] = None
            print(f"{agent_name.title()} Agent stopped.")
    
    async def _wait_for_service(self, agent_name: str, agent_url: str) -> None:
        """Wait for an agent service to be ready to accept connections."""
        start_time = time.time()
        
        while time.time() - start_time < STARTUP_TIMEOUT:
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    response = await client.get(f"{agent_url}/.well-known/agent.json")
                    if response.status_code == 200:
                        print(f"✅ {agent_name.title()} agent ready at {agent_url}")
                        return  # Service is ready
            except (httpx.ConnectError, httpx.TimeoutException):
                pass # Service not ready yet
            
            process = self.processes.get(agent_name)
            if process and process.poll() is not None:
                stdout, stderr = process.communicate()
                raise RuntimeError(
                    f"{agent_name.title()} agent process terminated unexpectedly.\n"
                    f"Return Code: {process.returncode}\n"
                    f"STDOUT: {stdout}\n"
                    f"STDERR: {stderr}"
                )

            await asyncio.sleep(2)
        
        # If we get here, the service didn't start in time
        process = self.processes.get(agent_name)
        if process:
            stdout, stderr = process.communicate()
            raise RuntimeError(
                f"{agent_name.title()} agent failed to start within {STARTUP_TIMEOUT}s.\n"
                f"STDOUT: {stdout}\n"
                f"STDERR: {stderr}"
            )


@pytest_asyncio.fixture
async def multi_agent_system():
    """Pytest fixture to start and stop all agents for Host Agent testing."""
    agent_fixture = MultiAgentFixture()
    
    try:
        await agent_fixture.start_all_agents()
        yield agent_fixture
    finally:
        await agent_fixture.stop_all_agents()


def create_send_message_payload_local(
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
        
        await asyncio.sleep(3)  # Longer delay for multi-agent orchestration
    
    raise TimeoutError(f"Task {task_id} did not complete within {timeout}s")


@pytest.mark.asyncio
async def test_host_agent_infrastructure_health(multi_agent_system):
    """Test that the Host Agent A2A service infrastructure is healthy and responsive.
    
    This test validates:
    - Host Agent A2A service starts correctly
    - Agent card endpoint responds
    - Service configuration is correct
    - Orchestration tools are properly defined
    """
    async with httpx.AsyncClient(timeout=10.0) as httpx_client:
        # Test agent card endpoint
        response = await httpx_client.get(f"{AGENT_URLS['host']}/.well-known/agent.json")
        assert response.status_code == 200
        
        agent_card = response.json()
        assert agent_card["name"] == "Host Agent Orchestrator"
        assert agent_card["version"] == "1.0.0"
        assert "skills" in agent_card
        assert len(agent_card["skills"]) > 0
        
        # Verify orchestration skills exist
        skill_ids = [skill["id"] for skill in agent_card["skills"]]
        expected_skills = ["notion_search", "text_to_speech", "orchestration"]
        
        for expected_skill in expected_skills:
            assert any(expected_skill in skill_id for skill_id in skill_ids), f"Missing skill: {expected_skill}"


@pytest.mark.asyncio
async def test_host_agent_child_agent_connectivity(multi_agent_system):
    """Test that the Host Agent can connect to its child agents.
    
    This test validates:
    - Child agents are accessible via A2A protocol
    - Host agent tools can establish connections
    - Basic communication flow works
    """
    # Test child agent connectivity
    child_agents = ["notion", "elevenlabs"]
    
    for agent_name in child_agents:
        agent_url = AGENT_URLS[agent_name]
        
        async with httpx.AsyncClient(timeout=10.0) as httpx_client:
            # Test agent card is accessible
            response = await httpx_client.get(f"{agent_url}/.well-known/agent.json")
            assert response.status_code == 200, f"{agent_name.title()} agent not accessible"
            
            # Test A2A client creation
            client = await A2AClient.get_client_from_agent_card_url(httpx_client, agent_url)
            assert client is not None, f"Could not create A2A client for {agent_name}"


@pytest.mark.asyncio
async def test_host_agent_notion_orchestration(multi_agent_system):
    """Test Host Agent's ability to orchestrate Notion searches for 'sermon notes' via A2A."""
    test_query = "Search my Notion workspace for content related to 'sermon notes'."
    
    async with httpx.AsyncClient(timeout=90.0) as httpx_client:
        client = await A2AClient.get_client_from_agent_card_url(
            httpx_client, AGENT_URLS["host"]
        )
        
        send_payload = create_send_message_payload_local(text=test_query)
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
        
        # Check for meaningful response
        if hasattr(success_response.result, 'parts'):
            parts = getattr(success_response.result, 'parts', [])
            response_found = False
            
            for part in parts:
                response_text = ""
                if hasattr(part, 'root') and hasattr(part.root, 'text'):
                    response_text = getattr(part.root, 'text', "")
                elif hasattr(part, 'text'):
                    response_text = getattr(part, 'text', "")
                
                if response_text:
                    response_found = True
                    # Verify it contains orchestration-related content
                    assert any(indicator in response_text.lower() for indicator in [
                        'notion', 'search', 'found', 'page', 'workspace', 'content', 'sermon'
                    ]), f"Response doesn't indicate Notion search: {response_text}"
            
            assert response_found, "No response text found from Host Agent"


@pytest.mark.asyncio
async def test_host_agent_elevenlabs_orchestration(multi_agent_system):
    """Test Host Agent's ability to orchestrate ElevenLabs TTS via A2A."""
    test_query = "Convert this text to speech: 'Hello from the Host Agent integration test!'"
    
    async with httpx.AsyncClient(timeout=90.0) as httpx_client:
        client = await A2AClient.get_client_from_agent_card_url(
            httpx_client, AGENT_URLS["host"]
        )
        
        send_payload = create_send_message_payload_local(text=test_query)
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
        
        # Check for TTS response
        if hasattr(success_response.result, 'parts'):
            parts = getattr(success_response.result, 'parts', [])
            response_found = False
            
            for part in parts:
                response_text = ""
                if hasattr(part, 'root') and hasattr(part.root, 'text'):
                    response_text = getattr(part.root, 'text', "")
                elif hasattr(part, 'text'):
                    response_text = getattr(part, 'text', "")
                
                if response_text:
                    response_found = True
                    # Verify it contains TTS-related content
                    assert any(indicator in response_text.lower() for indicator in [
                        'converted', 'speech', 'audio', 'tts', '.mp3', '.wav', 'saved'
                    ]), f"Response doesn't indicate TTS conversion: {response_text}"
            
            assert response_found, "No response text found from Host Agent"


@pytest.mark.asyncio
async def test_host_agent_full_orchestration_workflow(multi_agent_system):
    """Test Host Agent's full orchestration workflow (Notion sermon notes + ElevenLabs)."""
    test_query = "Search my Notion for 'sermon notes' and then convert the summary to speech."
    
    async with httpx.AsyncClient(timeout=120.0) as httpx_client:  # Extra long timeout for full workflow
        client = await A2AClient.get_client_from_agent_card_url(
            httpx_client, AGENT_URLS["host"]
        )
        
        send_payload = create_send_message_payload_local(text=test_query)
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
        
        # Check for full orchestration response
        if hasattr(success_response.result, 'parts'):
            parts = getattr(success_response.result, 'parts', [])
            response_found = False
            
            for part in parts:
                response_text = ""
                if hasattr(part, 'root') and hasattr(part.root, 'text'):
                    response_text = getattr(part.root, 'text', "")
                elif hasattr(part, 'text'):
                    response_text = getattr(part, 'text', "")
                
                if response_text:
                    response_found = True
                    # For full orchestration, we should see both Notion and TTS indicators
                    has_notion_indicator = any(indicator in response_text.lower() for indicator in [
                        'notion', 'search', 'found', 'page', 'workspace', 'sermon'
                    ])
                    has_tts_indicator = any(indicator in response_text.lower() for indicator in [
                        'speech', 'audio', 'converted', 'tts', '.mp3', '.wav'
                    ])
                    
                    # Should have evidence of both operations or be a meaningful combined response
                    assert has_notion_indicator or has_tts_indicator or 'orchestrat' in response_text.lower(), \
                        f"Response doesn't show orchestration: {response_text}"
            
            assert response_found, "No response text found from Host Agent"


@pytest.mark.asyncio
async def test_host_agent_using_test_client(multi_agent_system):
    """Test Host Agent using the standalone test_client.py functionality.
    
    This test demonstrates integration between pytest and the standalone test client,
    utilizing the test client's orchestration functionality within the pytest framework.
    """
    if not TEST_CLIENT_AVAILABLE:
        pytest.skip("host_agent.test_client module not available")
    
    try:
        async with httpx.AsyncClient(timeout=150.0) as httpx_client:  # Very long timeout for full test suite
            client = await A2AClient.get_client_from_agent_card_url(
                httpx_client, AGENT_URLS["host"]
            )
            
            print("\n🧪 Running test via test_client.py functionality...")
            
            # Use the test client's function directly
            await run_all_tests(client)
            
            print("\n✅ Test client functionality completed successfully")
            
    except Exception as e:
        error_msg = f"Test using test_client.py failed: {type(e).__name__}: {str(e)}"
        
        # Check for common issues
        if "Connection closed" in str(e):
            error_msg += "\n💡 Child agent connection issue - check if all agents are running"
        elif "timeout" in str(e).lower():
            error_msg += "\n💡 Orchestration timeout - workflow may be taking longer than expected"
        elif "TaskId" in str(e):
            error_msg += "\n💡 Task tracking issue - check A2A protocol implementation"
        
        pytest.fail(error_msg)


@pytest.mark.asyncio
async def test_host_agent_error_handling(multi_agent_system):
    """Test Host Agent's error handling when child agents are not available."""
    # Test with a query that would normally require both agents
    test_query = "This should handle gracefully when things go wrong."
    
    # Temporarily stop one child agent to test error handling
    await multi_agent_system._stop_agent("notion")
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as httpx_client:
            client = await A2AClient.get_client_from_agent_card_url(
                httpx_client, AGENT_URLS["host"]
            )
            
            send_payload = create_send_message_payload_local(text=test_query)
            request = SendMessageRequest(id=str(uuid4()), params=MessageSendParams(**send_payload))
            
            # Should still get a response, even if it's an error
            send_response: SendMessageResponse = await client.send_message(request)
            
            # Verify we get some kind of response (success or error)
            if hasattr(send_response, 'root') and isinstance(send_response.root, SendMessageSuccessResponse):
                success_response = send_response.root
            elif isinstance(send_response, SendMessageSuccessResponse):
                success_response = send_response
            else:
                assert False, f"Unexpected response type: {type(send_response)}"
            
            assert success_response.result is not None
            
    finally:
        # Restart the agent for other tests
        await multi_agent_system._start_agent("notion", "notion_agent", NOTION_AGENT_PORT)


if __name__ == "__main__":
    """Run the integration tests directly."""
    import sys
    
    # Run pytest programmatically
    exit_code = pytest.main([__file__, "-v", "-s"])
    sys.exit(exit_code) 