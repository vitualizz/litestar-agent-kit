"""One contract suite over every AgentPort implementation.

The three engines — Pydantic AI (transactional), Agno (conversational), and the
fake — must be indistinguishable through the port: same request envelope, same
result shape, same fail-closed credential behavior, same upstream-error
wrapping, same trace lifecycle. Real models are replaced with deterministic
in-process stubs so the whole suite runs offline with no credentials.
"""

from collections.abc import Iterator, Mapping
from typing import Any

import pytest
from agno.models.openai import OpenAIChat
from agno.models.response import ModelResponse
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

from core_agents.triage.runner_config import TRIAGE_INSTRUCTIONS
from core_agents.triage.schemas import TriageOutput
from engine.errors import LLMConfigurationError, LLMUpstreamError
from engine.models import AgentRequest, AgentResult
from engine.ports import AgentPort, AgentWiring
from engine.runners.agno import build_agno_port
from engine.runners.fake import FAKE_CHAT_OUTPUT, FakeAgentAdapter
from engine.runners.pydantic_ai import build_pydantic_ai_port
from engine.tracing import langfuse_observability
from engine.tracing.langfuse_observability import LangfuseObservability
from engine.tracing.noop_observability import NoopObservability

STUB_REPLY = "stub-reply"


class StubChatModel(OpenAIChat):
    """Overrides the async entry point the agno agent loop awaits.

    Base coroutine: `agno/models/base.py` `Model.aresponse` — replacing it
    short-circuits every network call while the rest of the run pipeline
    (session db, output assembly) executes for real.
    """

    async def aresponse(self, messages: Any, **kwargs: Any) -> ModelResponse:
        return ModelResponse(role="assistant", content=STUB_REPLY)


class RaisingChatModel(OpenAIChat):
    async def aresponse(self, messages: Any, **kwargs: Any) -> ModelResponse:
        raise RuntimeError("engine-native failure")


def _raising_function_model(messages: Any, info: AgentInfo) -> Any:
    raise RuntimeError("engine-native failure")


def _wiring(
    name: str, observability: Any, api_key: str | None = "sk-test"
) -> AgentWiring:
    return AgentWiring(
        agent_name=name,
        model="gpt-4o-mini",
        api_key=api_key,
        observability=observability,
        tags=(name,),
        session_max_entries=8,
    )


class _StubClient:
    def flush(self) -> None:
        return None


@pytest.fixture(params=["transactional", "conversational", "fake"])
def port(request: pytest.FixtureRequest) -> Iterator[Any]:
    observability = NoopObservability()
    if request.param == "transactional":
        built = build_pydantic_ai_port(
            _wiring("triage", observability),
            output_type=TriageOutput,
            instructions=TRIAGE_INSTRUCTIONS,
        )
        with built.agent.override(model=TestModel()):
            yield built
    elif request.param == "conversational":
        built = build_agno_port(_wiring("chat", observability))
        built.agent.model = StubChatModel(id="stub-model")
        yield built
    else:
        yield FakeAgentAdapter(FAKE_CHAT_OUTPUT, observability, tags=("chat",))


async def test_port_satisfies_contract(port: Any) -> None:
    assert isinstance(port, AgentPort)

    result = await port.run(AgentRequest(input="hello", context_id="ctx-1"))

    assert isinstance(result, AgentResult)
    assert result.context_id == "ctx-1"
    assert isinstance(result.output, Mapping)
    assert result.output


async def test_port_generates_context_id_when_absent(port: Any) -> None:
    result = await port.run(AgentRequest(input="hello"))

    assert result.context_id


def test_transactional_builder_fails_closed_without_api_key() -> None:
    with pytest.raises(LLMConfigurationError) as exc_info:
        build_pydantic_ai_port(
            _wiring("triage", NoopObservability(), api_key=None),
            output_type=TriageOutput,
            instructions=TRIAGE_INSTRUCTIONS,
        )

    assert "triage" in str(exc_info.value)


def test_conversational_builder_fails_closed_without_api_key() -> None:
    with pytest.raises(LLMConfigurationError) as exc_info:
        build_agno_port(_wiring("chat", NoopObservability(), api_key=None))

    assert "chat" in str(exc_info.value)


async def test_fake_adapter_never_requires_credentials() -> None:
    port = FakeAgentAdapter(FAKE_CHAT_OUTPUT, NoopObservability())

    result = await port.run(AgentRequest(input="hello", context_id="ctx-1"))

    assert result.output == dict(FAKE_CHAT_OUTPUT)


async def test_transactional_raising_model_becomes_upstream_error() -> None:
    port = build_pydantic_ai_port(
        _wiring("triage", NoopObservability()),
        output_type=TriageOutput,
        instructions=TRIAGE_INSTRUCTIONS,
    )

    with port.agent.override(model=FunctionModel(_raising_function_model)):
        with pytest.raises(LLMUpstreamError):
            await port.run(AgentRequest(input="a document", context_id="ctx-1"))


async def test_conversational_raising_model_becomes_upstream_error() -> None:
    port = build_agno_port(_wiring("chat", NoopObservability()))
    port.agent.model = RaisingChatModel(id="stub-model")

    with pytest.raises(LLMUpstreamError):
        await port.run(AgentRequest(input="hello", context_id="ctx-1"))


async def test_fake_adapter_emits_exactly_one_langfuse_span(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    span_exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(span_exporter))
    monkeypatch.setattr(langfuse_observability, "get_client", lambda **_: _StubClient())
    observability = LangfuseObservability(
        public_key="pk", secret_key="sk", base_url="http://local", tracer_provider=provider
    )
    port = FakeAgentAdapter(FAKE_CHAT_OUTPUT, observability, tags=("chat",))

    result = await port.run(AgentRequest(input="hello", context_id="ctx-1"))

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    assert result.trace_id == format(spans[0].context.trace_id, "032x")
