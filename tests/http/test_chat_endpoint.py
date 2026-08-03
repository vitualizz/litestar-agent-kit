"""End-to-end HTTP tests through a real Litestar app wired with the fake LLM."""

import pytest
from litestar import Litestar
from litestar.testing import TestClient

from adapters.agents.fake.canned_outputs import FAKE_CHAT_OUTPUT
from adapters.chat.service import AgentService
from adapters.http.guards import API_KEY_HEADER
from app.config import Settings
from app.plugin import AppPlugin
from domain.errors import LLMConfigurationError

# Mirrors the key wired into the `client` fixture in conftest.py.
TEST_API_KEY = "test-secret-key"

CHAT_PATH = "/chat"
MAX_MESSAGE_LENGTH = 4000

HTTP_OK = 200
HTTP_UNAUTHORIZED = 401
HTTP_UNPROCESSABLE = 422


def test_valid_key_and_fake_llm_returns_reply(client: TestClient) -> None:
    response = client.post(
        CHAT_PATH,
        json={"message": "hello"},
        headers={API_KEY_HEADER: TEST_API_KEY},
    )

    assert response.status_code == HTTP_OK
    body = response.json()
    assert body["reply"] == FAKE_CHAT_OUTPUT["reply"]
    assert body["session_id"]
    assert "trace_id" in body


def test_missing_key_is_unauthorized_and_skips_the_llm(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    invoked = {"count": 0}
    original = AgentService.run

    async def spy(self, **kwargs):
        invoked["count"] += 1
        return await original(self, **kwargs)

    monkeypatch.setattr(AgentService, "run", spy)

    response = client.post(CHAT_PATH, json={"message": "hello"})

    assert response.status_code == HTTP_UNAUTHORIZED
    assert invoked["count"] == 0


def test_wrong_key_is_unauthorized(client: TestClient) -> None:
    response = client.post(
        CHAT_PATH,
        json={"message": "hello"},
        headers={API_KEY_HEADER: "not-the-key"},
    )

    assert response.status_code == HTTP_UNAUTHORIZED


def test_over_length_message_is_rejected_before_the_handler(client: TestClient) -> None:
    response = client.post(
        CHAT_PATH,
        json={"message": "x" * (MAX_MESSAGE_LENGTH + 1)},
        headers={API_KEY_HEADER: TEST_API_KEY},
    )

    assert response.status_code == HTTP_UNPROCESSABLE


def test_app_fails_to_start_without_llm_credentials() -> None:
    settings = Settings(
        auth_enabled=False,
        api_key=None,
        use_fake_llm=False,
        openai_api_key=None,
        langfuse_public_key=None,
        langfuse_secret_key=None,
        langfuse_base_url=None,
    )

    with pytest.raises(LLMConfigurationError):
        Litestar(plugins=[AppPlugin(settings=settings)])
