"""Contract tests for the observability adapters.

Both adapters must accept the `context_id`/`metadata` trace signature, and the
Langfuse adapter must sanitize caller-supplied trace metadata before it leaves
the process. The Langfuse SDK client is stubbed so no network or credentials are
needed.
"""

from datetime import datetime
from types import SimpleNamespace

import pytest

from adapters.tracing import langfuse_observability
from adapters.tracing.langfuse_observability import (
    METADATA_SESSION_KEY,
    LangfuseObservability,
)
from adapters.tracing.noop_observability import NoopObservability


@pytest.fixture
def langfuse(monkeypatch: pytest.MonkeyPatch) -> LangfuseObservability:
    monkeypatch.setattr(langfuse_observability, "get_client", lambda **_: SimpleNamespace())
    monkeypatch.setattr(langfuse_observability, "CallbackHandler", lambda: SimpleNamespace())
    return LangfuseObservability(public_key="pk", secret_key="sk", base_url="http://local")


def test_noop_start_trace_accepts_context_kwargs() -> None:
    observability = NoopObservability()

    handle = observability.start_trace(
        context_id="ctx-1",
        user_id="user-1",
        tags=("a",),
        metadata={"doc_id": "d1"},
    )

    assert handle.context_id == "ctx-1"


def test_langfuse_start_trace_accepts_context_kwargs(langfuse: LangfuseObservability) -> None:
    handle = langfuse.start_trace(
        context_id="ctx-1",
        user_id="user-1",
        tags=("a",),
        metadata={"doc_id": "d1"},
    )

    assert handle.context_id == "ctx-1"


def test_langfuse_config_for_redacts_sensitive_metadata(langfuse: LangfuseObservability) -> None:
    handle = langfuse.start_trace(
        context_id="ctx-1",
        metadata={"api_token": "super-secret", "user_password": "hunter2", "doc_id": "d1"},
    )

    metadata = langfuse.config_for(handle)["metadata"]

    assert metadata["api_token"] == "[REDACTED]"
    assert metadata["user_password"] == "[REDACTED]"
    assert metadata["doc_id"] == "d1"
    assert metadata[METADATA_SESSION_KEY] == "ctx-1"


def test_langfuse_config_for_coerces_non_serializable_value(
    langfuse: LangfuseObservability,
) -> None:
    handle = langfuse.start_trace(
        context_id="ctx-1",
        metadata={"created_at": datetime(2026, 7, 17, 12, 0, 0)},
    )

    metadata = langfuse.config_for(handle)["metadata"]

    assert isinstance(metadata["created_at"], str)


def test_langfuse_reserved_keys_win_over_caller_metadata(langfuse: LangfuseObservability) -> None:
    handle = langfuse.start_trace(
        context_id="ctx-real",
        metadata={METADATA_SESSION_KEY: "ctx-spoofed"},
    )

    metadata = langfuse.config_for(handle)["metadata"]

    assert metadata[METADATA_SESSION_KEY] == "ctx-real"
