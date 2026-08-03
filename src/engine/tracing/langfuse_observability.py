"""Langfuse-backed observability adapter.

This module is the only place that imports Langfuse or the OpenTelemetry SDK.
Instead of minting per-framework callback handlers, it brackets each agent run
in one OpenTelemetry span carrying Langfuse's trace attributes: any engine
instrumented against OpenTelemetry (Pydantic AI, Agno) then nests its own spans
under that root automatically, so tracing works identically across engines.
The span's trace id is recorded on the handle the moment the span opens, which
is why a configured deployment can never silently return an empty trace id.
"""

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any

from langfuse import Langfuse, get_client

# Private-module import, pinned by `langfuse>=3,<4`: these are the attribute
# names the Langfuse backend maps to session/user/tags/metadata, and importing
# them keeps this adapter in lockstep with the SDK instead of hardcoding copies.
from langfuse._client.attributes import LangfuseOtelSpanAttributes
from opentelemetry import trace as otel_trace_api
from opentelemetry.sdk.trace import TracerProvider

from engine.models import _NO_METADATA, TraceHandle

TRACER_NAME = "engine.tracing.langfuse"
SPAN_NAME = "agent.request"

SESSION_ID_ATTRIBUTE = LangfuseOtelSpanAttributes.TRACE_SESSION_ID
USER_ID_ATTRIBUTE = LangfuseOtelSpanAttributes.TRACE_USER_ID
TAGS_ATTRIBUTE = LangfuseOtelSpanAttributes.TRACE_TAGS
METADATA_ATTRIBUTE_PREFIX = LangfuseOtelSpanAttributes.TRACE_METADATA

_SENSITIVE_KEY_SUBSTRINGS = ("password", "secret", "token", "key", "email", "auth")
_REDACTED = "[REDACTED]"

TRACE_ID_HEX_FORMAT = "032x"


class LangfuseObservability:
    """Observability port implementation backed by Langfuse over OpenTelemetry."""

    def __init__(
        self,
        public_key: str,
        secret_key: str,
        base_url: str,
        tracer_provider: TracerProvider | None = None,
    ) -> None:
        # Credentials are only accepted by the constructor — `get_client` takes
        # nothing but an optional public_key and returns whatever singleton has
        # already been seeded. Constructing here seeds that singleton AND installs
        # Langfuse's global tracer provider (see
        # langfuse/_client/resource_manager.py), which is why the composition root
        # must build this adapter before any engine resolves the global provider.
        # `tracer_provider` exists so tests can inject an in-memory provider
        # instead of relying on that global install.
        self._client = Langfuse(public_key=public_key, secret_key=secret_key, host=base_url)
        self._tracer_provider = tracer_provider

    def start_trace(
        self,
        *,
        context_id: str,
        user_id: str | None = None,
        tags: Sequence[str] = (),
        metadata: Mapping[str, Any] = _NO_METADATA,
    ) -> TraceHandle:
        return TraceHandle(
            context_id=context_id,
            user_id=user_id,
            tags=tuple(tags),
            metadata=metadata,
            raw=None,
        )

    @contextmanager
    def span(self, handle: TraceHandle) -> Iterator[TraceHandle]:
        provider = self._tracer_provider or otel_trace_api.get_tracer_provider()
        tracer = provider.get_tracer(TRACER_NAME)
        with tracer.start_as_current_span(
            SPAN_NAME, attributes=_span_attributes(handle)
        ) as otel_span:
            # Recorded on entry so the id exists even if the run fails mid-span.
            handle.trace_id = format(otel_span.get_span_context().trace_id, TRACE_ID_HEX_FORMAT)
            yield handle

    def trace_id_for(self, handle: TraceHandle) -> str | None:
        return handle.trace_id

    def flush(self) -> None:
        get_client().flush()


def _span_attributes(handle: TraceHandle) -> dict[str, Any]:
    attributes: dict[str, Any] = {SESSION_ID_ATTRIBUTE: handle.context_id}
    if handle.user_id is not None:
        attributes[USER_ID_ATTRIBUTE] = handle.user_id
    if handle.tags:
        attributes[TAGS_ATTRIBUTE] = list(handle.tags)
    for key, value in _sanitize_metadata(handle.metadata).items():
        if value is None:
            continue
        attributes[f"{METADATA_ATTRIBUTE_PREFIX}.{key}"] = _attribute_value(value)
    return attributes


def _attribute_value(value: Any) -> Any:
    # OpenTelemetry attributes only accept primitives; anything richer (already
    # sanitized) is coerced to its string form rather than dropped.
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _sanitize_metadata(metadata: Mapping[str, Any]) -> dict[str, Any]:
    return {key: _sanitize_key_value(key, value) for key, value in metadata.items()}


def _sanitize_key_value(key: str, value: Any) -> Any:
    if any(pattern in key.lower() for pattern in _SENSITIVE_KEY_SUBSTRINGS):
        return _REDACTED
    return _sanitize_value(value)


def _sanitize_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _sanitize_key_value(key, item) for key, item in value.items()}
    if isinstance(value, list):
        return [_sanitize_value(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)
