"""Shared test fixtures.

Everything here runs with the fake agent adapter and no-op observability, so
the suite needs no network, no credentials, and no Docker. The `client` fixture
wires a real Litestar app through `AppPlugin` with a known test API key.
"""

from collections.abc import Iterator

import pytest
from litestar.testing import TestClient

from adapters.agents.fake.canned_outputs import FAKE_CHAT_OUTPUT
from adapters.agents.fake.fake_agent import FakeAgentAdapter
from adapters.chat.service import AgentService
from adapters.tracing.noop_observability import NoopObservability
from app.config import Settings
from app.plugin import AppPlugin

TEST_API_KEY = "test-secret-key"


@pytest.fixture
def noop_observability() -> NoopObservability:
    return NoopObservability()


@pytest.fixture
def agent_service(noop_observability: NoopObservability) -> AgentService:
    return AgentService(
        FakeAgentAdapter(FAKE_CHAT_OUTPUT, noop_observability, tags=("chat",)),
        namespace="chat",
    )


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


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    from litestar import Litestar

    app = Litestar(plugins=[AppPlugin(settings=test_settings)])
    with TestClient(app=app) as test_client:
        yield test_client
