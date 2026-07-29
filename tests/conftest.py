"""Shared test fixtures.

Everything here runs with the fake LLM provider and no-op observability, so the
suite needs no network, no credentials, and no Docker. The `client` fixture wires
a real Litestar app through `AppPlugin` with a known test API key.
"""

from collections.abc import Iterator

import pytest
from litestar.testing import TestClient

from adapters.chat.graph import build_chat_graph
from adapters.chat.service import AgentService
from adapters.checkpoint.memory_checkpointer import MemoryCheckpointer
from adapters.llm.fake_provider import FakeProvider
from adapters.tracing.noop_observability import NoopObservability
from app.config import Settings
from app.plugin import AppPlugin

TEST_API_KEY = "test-secret-key"


@pytest.fixture
def fake_provider() -> FakeProvider:
    return FakeProvider()


@pytest.fixture
def noop_observability() -> NoopObservability:
    return NoopObservability()


@pytest.fixture
def memory_checkpointer() -> MemoryCheckpointer:
    return MemoryCheckpointer()


@pytest.fixture
def agent_service(
    fake_provider: FakeProvider,
    noop_observability: NoopObservability,
    memory_checkpointer: MemoryCheckpointer,
) -> AgentService:
    graph = build_chat_graph(
        fake_provider.get_model(),
        memory_checkpointer.get_checkpointer(),
    )
    return AgentService(
        graph=graph, observability=noop_observability, namespace="chat", tags=("chat",)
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
