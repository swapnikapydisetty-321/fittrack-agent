# ruff: noqa: E402
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import logging
import os
import unittest.mock

import google.auth
import google.auth.credentials
import google.auth.credentials as auth_credentials
import google.cloud.logging
import google.genai
import pytest
from google.adk.events.event import Event


# Mock google.auth.default to prevent DefaultCredentialsError
class MockCredentials(auth_credentials.Credentials):
    def __init__(self):
        super().__init__()
        self.project_id = "dummy-project"
        self.token = "dummy-token"

    @property
    def quota_project_id(self):
        return "dummy-project"

    def refresh(self, request):
        pass


google.auth.default = unittest.mock.MagicMock(
    return_value=(MockCredentials(), "dummy-project")
)
# Mock google.cloud.logging.Client to prevent external API calls
google.cloud.logging.Client = unittest.mock.MagicMock()

# Mock google.genai.Client and models.generate_content / generate_content_stream
mock_client = unittest.mock.MagicMock()

# Construct a valid GenerateContentResponse mock
from google.genai.types import (
    Candidate,
    Content,
    GenerateContentResponse,
    Part,
    UsageMetadata,
)

mock_response = GenerateContentResponse(
    candidates=[
        Candidate(
            content=Content(
                parts=[
                    Part(
                        text="Mocked exercise response: cardio: burpees, strength: push-ups."
                    )
                ],
                role="model",
            ),
            finish_reason="STOP",
        )
    ],
    model_version="gemini-2.5-flash",
    usage_metadata=UsageMetadata(prompt_token_count=10, total_token_count=20),
)

mock_stream = unittest.mock.MagicMock()
mock_stream.__aiter__.return_value = [mock_response]
mock_client.aio.models.generate_content_stream = unittest.mock.AsyncMock(
    return_value=mock_stream
)
mock_client.aio.models.generate_content = unittest.mock.AsyncMock(
    return_value=mock_response
)
google.genai.Client = unittest.mock.MagicMock(return_value=mock_client)

os.environ["GOOGLE_CLOUD_PROJECT"] = "dummy-project"
os.environ["GOOGLE_CLOUD_LOCATION"] = "us-central1"
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "False"
os.environ["GOOGLE_API_KEY"] = "dummy-key"

from app.agent_runtime_app import AgentEngineApp


@pytest.fixture
def agent_app(monkeypatch: pytest.MonkeyPatch) -> AgentEngineApp:
    """Fixture to create and set up AgentEngineApp instance"""
    # Set integration test flag to mock external services
    monkeypatch.setenv("INTEGRATION_TEST", "TRUE")
    monkeypatch.setenv("GOOGLE_CLOUD_PROJECT", "dummy-project")
    monkeypatch.setenv("GOOGLE_CLOUD_LOCATION", "us-central1")

    from app.agent_runtime_app import agent_runtime

    agent_runtime.set_up()
    return agent_runtime


@pytest.mark.asyncio
async def test_agent_stream_query(agent_app: AgentEngineApp) -> None:
    """
    Integration test for the agent stream query functionality.
    Tests that the agent returns valid streaming responses.
    """
    # Create message and events for the async_stream_query
    message = "Hi!"
    events = []
    async for event in agent_app.async_stream_query(message=message, user_id="test"):
        events.append(event)
    assert len(events) > 0, "Expected at least one chunk in response"

    # Check for valid content in the response
    has_text_content = False
    for event in events:
        validated_event = Event.model_validate(event)
        content = validated_event.content
        if (
            content is not None
            and content.parts
            and any(part.text for part in content.parts)
        ):
            has_text_content = True
            break

    assert has_text_content, "Expected at least one event with text content"


def test_agent_feedback(agent_app: AgentEngineApp) -> None:
    """
    Integration test for the agent feedback functionality.
    Tests that feedback can be registered successfully.
    """
    feedback_data = {
        "score": 5,
        "text": "Great response!",
        "user_id": "test-user-456",
        "session_id": "test-session-456",
    }

    # Should not raise any exceptions
    agent_app.register_feedback(feedback_data)

    # Test invalid feedback
    with pytest.raises(ValueError):
        invalid_feedback = {
            "score": "invalid",  # Score must be numeric
            "text": "Bad feedback",
            "user_id": "test-user-789",
            "session_id": "test-session-789",
        }
        agent_app.register_feedback(invalid_feedback)

    logging.info("All assertions passed for agent feedback test")
