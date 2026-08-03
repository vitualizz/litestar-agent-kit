"""Unit tests for the chat service over the fake agent port.

The service's whole job is envelope translation — message in, `reply` out — so
these tests pin the extraction contract (missing/empty reply is an upstream
error, never a silent empty string) and the immutability of the result.
"""

import dataclasses

import pytest

from adapters.agents.fake.canned_outputs import FAKE_CHAT_OUTPUT
from adapters.agents.fake.fake_agent import FakeAgentAdapter
from adapters.chat.service import AgentService, ChatResult
from adapters.tracing.noop_observability import NoopObservability
from domain.errors import LLMUpstreamError


async def test_run_returns_reply_and_preserves_session(agent_service: AgentService) -> None:
    result = await agent_service.run(message="hello", session_id="s-1")

    assert result.reply == FAKE_CHAT_OUTPUT["reply"]
    assert result.session_id == "s-1"
    assert result.trace_id == ""


async def test_run_generates_session_id_when_absent(agent_service: AgentService) -> None:
    result = await agent_service.run(message="hello", session_id=None)

    assert result.session_id


async def test_missing_reply_key_is_an_upstream_error() -> None:
    service = AgentService(FakeAgentAdapter({"summary": "not-a-reply"}, NoopObservability()))

    with pytest.raises(LLMUpstreamError):
        await service.run(message="hello", session_id=None)


async def test_empty_reply_is_an_upstream_error() -> None:
    service = AgentService(FakeAgentAdapter({"reply": ""}, NoopObservability()))

    with pytest.raises(LLMUpstreamError):
        await service.run(message="hello", session_id=None)


def test_chat_result_is_frozen() -> None:
    result = ChatResult(session_id="s-1", reply="hi", trace_id="")

    with pytest.raises(dataclasses.FrozenInstanceError):
        result.reply = "tampered"  # type: ignore[misc]
