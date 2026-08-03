"""Contract tests for the observability adapters.

The Langfuse adapter is exercised against a real OpenTelemetry `TracerProvider`
with an in-memory exporter — never against the process-global provider, so no
test may ever call `set_tracer_provider`. The Langfuse SDK client itself is
stubbed: seeding the real singleton would install a global tracer provider and
spawn background exporters, which the injected provider exists to avoid.
"""

from datetime import datetime

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from adapters.tracing import langfuse_observability
from adapters.tracing.langfuse_observability import (
    METADATA_ATTRIBUTE_PREFIX,
    SESSION_ID_ATTRIBUTE,
    TAGS_ATTRIBUTE,
    USER_ID_ATTRIBUTE,
    LangfuseObservability,
)
from adapters.tracing.noop_observability import NoopObservability

TRACE_ID_HEX_LENGTH = 32


class _StubClient:
    def flush(self) -> None:
        return None


@pytest.fixture
def span_exporter() -> InMemorySpanExporter:
    return InMemorySpanExporter()


@pytest.fixture
def langfuse(
    monkeypatch: pytest.MonkeyPatch, span_exporter: InMemorySpanExporter
) -> LangfuseObservability:
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(span_exporter))
    monkeypatch.setattr(langfuse_observability, "get_client", lambda **_: _StubClient())
    return LangfuseObservability(
        public_key="pk",
        secret_key="sk",
        base_url="http://local",
        tracer_provider=provider,
    )


def test_noop_start_trace_accepts_context_kwargs() -> None:
    observability = NoopObservability()

    handle = observability.start_trace(
        context_id="ctx-1",
        user_id="user-1",
        tags=("a",),
        metadata={"doc_id": "d1"},
    )

    assert handle.context_id == "ctx-1"


def test_noop_span_yields_same_handle_and_trace_id_is_none() -> None:
    observability = NoopObservability()
    handle = observability.start_trace(context_id="ctx-1")

    with observability.span(handle) as entered:
        assert entered is handle

    assert observability.trace_id_for(handle) is None


def test_langfuse_start_trace_accepts_context_kwargs(langfuse: LangfuseObservability) -> None:
    handle = langfuse.start_trace(
        context_id="ctx-1",
        user_id="user-1",
        tags=("a",),
        metadata={"doc_id": "d1"},
    )

    assert handle.context_id == "ctx-1"


def test_langfuse_span_assigns_trace_id_on_entry(langfuse: LangfuseObservability) -> None:
    handle = langfuse.start_trace(context_id="ctx-1")

    with langfuse.span(handle) as entered:
        assert entered is handle
        assert entered.trace_id is not None
        assert len(entered.trace_id) == TRACE_ID_HEX_LENGTH


def test_langfuse_trace_id_matches_exported_span(
    langfuse: LangfuseObservability, span_exporter: InMemorySpanExporter
) -> None:
    handle = langfuse.start_trace(context_id="ctx-1")

    with langfuse.span(handle):
        pass

    spans = span_exporter.get_finished_spans()
    assert len(spans) == 1
    expected = format(spans[0].context.trace_id, "032x")

    trace_id = langfuse.trace_id_for(handle)
    assert trace_id == expected
    assert trace_id not in ("", None)
    assert len(trace_id) == TRACE_ID_HEX_LENGTH
    assert trace_id == trace_id.lower()
    int(trace_id, 16)  # must be valid hex


def test_langfuse_span_redacts_sensitive_metadata(
    langfuse: LangfuseObservability, span_exporter: InMemorySpanExporter
) -> None:
    handle = langfuse.start_trace(
        context_id="ctx-1",
        user_id="user-1",
        tags=("chat",),
        metadata={"api_token": "super-secret", "user_password": "hunter2", "doc_id": "d1"},
    )

    with langfuse.span(handle):
        pass

    attributes = span_exporter.get_finished_spans()[0].attributes
    assert attributes[f"{METADATA_ATTRIBUTE_PREFIX}.api_token"] == "[REDACTED]"
    assert attributes[f"{METADATA_ATTRIBUTE_PREFIX}.user_password"] == "[REDACTED]"
    assert attributes[f"{METADATA_ATTRIBUTE_PREFIX}.doc_id"] == "d1"
    assert attributes[SESSION_ID_ATTRIBUTE] == "ctx-1"
    assert attributes[USER_ID_ATTRIBUTE] == "user-1"
    assert tuple(attributes[TAGS_ATTRIBUTE]) == ("chat",)


def test_langfuse_span_coerces_non_serializable_value(
    langfuse: LangfuseObservability, span_exporter: InMemorySpanExporter
) -> None:
    handle = langfuse.start_trace(
        context_id="ctx-1",
        metadata={"created_at": datetime(2026, 7, 17, 12, 0, 0)},
    )

    with langfuse.span(handle):
        pass

    attributes = span_exporter.get_finished_spans()[0].attributes
    assert isinstance(attributes[f"{METADATA_ATTRIBUTE_PREFIX}.created_at"], str)
