"""HTTP tests proving rate limits are configured per agent, not globally shared."""

import pytest
from litestar import Litestar
from litestar.testing import TestClient

from adapters.http.guards import API_KEY_HEADER
from app.agents import RATE_LIMITS, RateLimitConfig
from app.config import Settings
from app.plugin import AppPlugin

TEST_API_KEY = "test-secret-key"

SUMMARIZE_PATH = "/summarize"
CHAT_PATH = "/chat"

HTTP_OK = 200
HTTP_TOO_MANY_REQUESTS = 429


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        auth_enabled=True,
        api_key=TEST_API_KEY,
        use_fake_llm=True,
        langfuse_public_key=None,
        langfuse_secret_key=None,
        langfuse_base_url=None,
    )


def test_summarize_rate_limit_override_applies_independently_of_chat(
    monkeypatch: pytest.MonkeyPatch,
    test_settings: Settings,
) -> None:
    monkeypatch.setitem(
        RATE_LIMITS, "summarize", RateLimitConfig(max_requests=1, window_seconds=60.0)
    )

    app = Litestar(plugins=[AppPlugin(settings=test_settings)])
    with TestClient(app=app) as client:
        first = client.post(
            SUMMARIZE_PATH,
            json={"document": "a document"},
            headers={API_KEY_HEADER: TEST_API_KEY},
        )
        second = client.post(
            SUMMARIZE_PATH,
            json={"document": "a document"},
            headers={API_KEY_HEADER: TEST_API_KEY},
        )
        chat_response = client.post(
            CHAT_PATH,
            json={"message": "hello"},
            headers={API_KEY_HEADER: TEST_API_KEY},
        )

    assert first.status_code == HTTP_OK
    assert second.status_code == HTTP_TOO_MANY_REQUESTS
    assert chat_response.status_code == HTTP_OK
