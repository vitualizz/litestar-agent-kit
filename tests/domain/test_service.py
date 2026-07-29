"""Unit tests for AgentService with fake provider and no-op observability."""

from adapters.chat.graph import build_chat_graph
from adapters.chat.service import AgentService
from adapters.checkpoint.memory_checkpointer import MemoryCheckpointer
from adapters.llm.fake_provider import CANNED_REPLY, FakeProvider
from adapters.tracing.noop_observability import NoopObservability


def build_service() -> AgentService:
    provider = FakeProvider()
    checkpointer = MemoryCheckpointer()
    graph = build_chat_graph(provider.get_model(), checkpointer.get_checkpointer())
    return AgentService(graph=graph, observability=NoopObservability(), namespace="chat")


async def test_run_returns_canned_reply() -> None:
    service = build_service()

    result = await service.run(message="hi", session_id="session-1")

    assert result.reply == CANNED_REPLY
    assert result.session_id == "session-1"


async def test_run_generates_session_id_when_absent() -> None:
    service = build_service()

    result = await service.run(message="hi", session_id=None)

    assert result.session_id
    assert result.session_id != ""


async def test_run_trace_id_is_empty_under_noop() -> None:
    service = build_service()

    result = await service.run(message="hi", session_id="session-1")

    assert result.trace_id == ""
