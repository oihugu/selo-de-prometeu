"""
Streamlit UI for the Reddit Agent using embedded ADK Runner pattern.
"""

import os
import sys

# Add project root to the Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import asyncio
import re  # For cleaning subreddit names
import traceback
import uuid
from typing import Any, Dict, List

import streamlit as st
from google.adk.events import Event
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import the reddit agent creation logic
from reddit_agent.agent import create_reddit_agent

# --- Helper for asyncio in Streamlit ---

def get_event_loop() -> asyncio.AbstractEventLoop:
    """
    Returns the running event loop or creates a new one if none exists.
    This is to deal with how Streamlit manages threads.
    """
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        # This occurs when running in a new thread, which Streamlit does.
        # Set a new event loop and return it.
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        return loop

# App configuration
APP_NAME = "reddit_agent_ui" # Changed
USER_ID = "streamlit_user_reddit" # Can be specific if needed

# --- Service and Runner Initialization ---

@st.cache_resource
def get_adk_runner() -> Runner:
    """
    Initializes and caches the ADK Runner for the Reddit Agent.
    """
    print("🔧 Creating new ADK Runner instance for Reddit Agent (this should only appear once per session)")

    session_service = InMemorySessionService()
    reddit_agent_instance = create_reddit_agent() # Changed
    return Runner(
        agent=reddit_agent_instance, # Changed
        app_name=APP_NAME,
        session_service=session_service,
    )

# --- Agent Logic ---

async def run_agent_logic(prompt: str, session_id: str) -> Dict[str, Any]:
    """
    Instantiates and runs the Reddit Agent, returning structured results.
    """
    try:
        runner = get_adk_runner()

        if 'adk_session_initialized' not in st.session_state:
            try:
                await runner.session_service.create_session(
                    app_name=APP_NAME,
                    user_id=USER_ID,
                    session_id=session_id
                )
                print(f"✅ Reddit ADK session created: {session_id}")
                st.session_state.adk_session_initialized = True
            except Exception:
                st.session_state.adk_session_initialized = True # Assume exists

        tool_calls = []
        tool_responses = []
        final_response = ""

        async for event in runner.run_async(
            user_id=USER_ID,
            session_id=session_id,
            new_message=types.Content(role="user", parts=[types.Part(text=prompt)]),
        ):
            if event.content and event.content.parts:
                for part in event.content.parts:
                    if part.function_call:
                        tool_calls.append({
                            'name': part.function_call.name,
                            'args': dict(part.function_call.args) if part.function_call.args else {}
                        })
                    elif part.function_response:
                        tool_responses.append({
                            'name': part.function_response.name,
                            'response': dict(part.function_response.response) if part.function_response.response else {}
                        })

            if event.is_final_response():
                if event.content and event.content.parts:
                    final_response = "".join([p.text for p in event.content.parts if p.text])
                elif event.actions and event.actions.escalate:
                    final_response = f"Agent escalated: {event.error_message or 'No specific message.'}"
                break

        return {
            'final_response': final_response,
            'tool_calls': tool_calls,
            'tool_responses': tool_responses,
            'success': True
        }

    except Exception as e:
        st.error(f"Error running Reddit agent: {str(e)}")
        traceback.print_exc()
        return {
            'final_response': f"An error occurred with the Reddit agent: {str(e)}",
            'tool_calls': [],
            'tool_responses': [],
            'success': False
        }


def initialize_session_state():
    """Initialize Streamlit session state variables."""
    if 'session_id' not in st.session_state:
        st.session_state.session_id = f"session-reddit-{uuid.uuid4()}"
    if 'conversation_history' not in st.session_state:
        st.session_state.conversation_history = []
    # Removed 'audio_files' as Reddit agent doesn't produce audio


def display_tool_calls(tool_calls: List[Dict[str, Any]]):
    if tool_calls:
        with st.expander(f"🛠️ Tool Calls ({len(tool_calls)})", expanded=False):
            for call in tool_calls:
                st.code(f"Tool: {call['name']}\nArguments: {call['args']}", language="json")


def display_tool_responses(tool_responses: List[Dict[str, Any]]):
    if tool_responses:
        with st.expander(f"⚡ Tool Responses ({len(tool_responses)})", expanded=False):
            for resp in tool_responses:
                st.write(f"**{resp['name']}:**")
                # Assuming response is a dict, display as JSON
                st.json(resp['response'])


def process_subreddit_input(subreddit_str: str) -> str:
    """Cleans and formats the subreddit input string."""
    if not subreddit_str:
        return ""

    subreddits = subreddit_str.split(',')
    cleaned_subreddits = []
    for sub in subreddits:
        s = sub.strip()
        s = re.sub(r'^(r/|/r/)', '', s) # Remove r/ or /r/ prefix
        if s: # Only add if not empty after stripping
            cleaned_subreddits.append(s)
    return ", ".join(cleaned_subreddits)


def main():
    st.set_page_config(
        page_title="Reddit Agent Assistant",
        page_icon="🤖",
        layout="wide"
    )

    # Initialize runner and session state
    get_adk_runner()
    initialize_session_state()

    # --- Sidebar for session management and query form ---
    with st.sidebar:
        st.header("Session Info")
        st.text(f"Session ID: {st.session_state.session_id[:20]}...")
        st.info("🧠 **Agent Memory**: Context is preserved for this session.")
        if st.button("🔄 New Reddit Session"):
            st.session_state.clear()
            st.rerun()

        # --- Input form in the sidebar ---
        with st.form("reddit_query_form"):
            st.header("Reddit Query")
            
            # Use keys to manage widget state for the clear button
            st.text_input(
                "Subreddits",
                value="cursor, windsurf",
                key="subreddit_input"
            )
            st.text_area(
                "Any other custom instruction? (Optional)",
                key="custom_instruction"
            )

            # --- Form buttons ---
            col1, col2 = st.columns(2)
            with col1:
                submitted = st.form_submit_button("Submit", use_container_width=True)
            with col2:
                cleared = st.form_submit_button("Clear", use_container_width=True)
            
            # Logic for the clear button
            if cleared:
                st.session_state.subreddit_input = ""
                st.session_state.custom_instruction = ""
                st.rerun()

    # --- Main panel for conversation history ---
    st.title("🤖 Reddit Agent Assistant")
    st.markdown("Interact with the Reddit Agent to fetch and summarize threads from subreddits.")

    for message in st.session_state.conversation_history:
        with st.chat_message(message["role"]):
            st.write(message["content"])
            if "tool_calls" in message:
                display_tool_calls(message["tool_calls"])
            if "tool_responses" in message:
                display_tool_responses(message["tool_responses"])

    # --- Process form submission if the button was clicked ---
    if submitted:
        # Get values from session state and block if empty
        subreddit_val = st.session_state.get("subreddit_input", "").strip()
        if not subreddit_val:
            st.sidebar.error("Subreddit input cannot be empty.")
            st.stop()

        processed_subreddits = process_subreddit_input(subreddit_val)
        if not processed_subreddits:
            st.sidebar.error("Please enter at least one valid subreddit name.")
            st.stop()

        # Assemble the prompt for the agent
        custom_instruction_val = st.session_state.get("custom_instruction", "").strip()
        template = (
            "Fetch the hottest threads from {subreddit_list}, "
            "summarise everything into a digestible format, "
            "and prepare it to be entered in a new Notion page under 'ADK Reddit News'."
        )
        final_prompt_to_agent = template.format(subreddit_list=processed_subreddits)

        if custom_instruction_val:
            final_prompt_to_agent += f"\n\nAdditional instructions: {custom_instruction_val}"

        # Add user message to history
        user_query_display = (
            f"**Subreddits:** {processed_subreddits}\n\n"
            f"**Instructions:** {custom_instruction_val or '(Default: Fetch and Summarize)'}"
        )
        st.session_state.conversation_history.append({
            "role": "user",
            "content": user_query_display
        })

        # Get agent's response and add to history
        with st.spinner("🤔 Reddit Agent is fetching and thinking..."):
            loop = get_event_loop()
            result = loop.run_until_complete(
                run_agent_logic(final_prompt_to_agent, st.session_state.session_id)
            )
            assistant_message = {
                "role": "assistant",
                "content": result['final_response'],
                "tool_calls": result['tool_calls'],
                "tool_responses": result['tool_responses']
            }
            st.session_state.conversation_history.append(assistant_message)

        # Rerun the script to display the new messages
        st.rerun()


if __name__ == "__main__":
    main()
