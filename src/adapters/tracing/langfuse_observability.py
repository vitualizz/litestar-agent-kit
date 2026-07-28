"""Langfuse-backed observability adapter.

This module is the only place that imports Langfuse. It configures the SDK's
singleton client once at construction, then mints a fresh callback handler for
every trace so no handler state is ever shared across concurrent requests.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from langfuse import get_client
from langfuse.langchain import CallbackHandler

from domain.models import TraceHandle
from domain.ports import _NO_METADATA

METADATA_SESSION_KEY = "langfuse_session_id"
METADATA_USER_KEY = "langfuse_user_id"
METADATA_TAGS_KEY = "langfuse_tags"

_SENSITIVE_KEY_SUBSTRINGS = ("password", "secret", "token", "key", "email", "auth")
_REDACTED = "[REDACTED]"


class LangfuseObservability:
    """Observability port implementation backed by Langfuse."""

    def __init__(self, public_key: str, secret_key: str, base_url: str) -> None:
        # First call to get_client seeds the SDK singleton with these credentials;
        # later calls (for example in flush) reuse that same configured client.
        self._client = get_client(public_key=public_key, secret_key=secret_key, host=base_url)

    def start_trace(
        self,
        *,
        context_id: str,
        user_id: str | None = None,
        tags: Sequence[str] = (),
        metadata: Mapping[str, Any] = _NO_METADATA,
    ) -> TraceHandle:
        # A brand-new handler per call keeps request traces isolated under load.
        handler = CallbackHandler()
        return TraceHandle(
            context_id=context_id,
            user_id=user_id,
            tags=tuple(tags),
            metadata=metadata,
            raw=handler,
        )

    def config_for(self, handle: TraceHandle) -> dict[str, Any]:
        # Reserved langfuse_* keys are set last so they always win over any
        # caller-supplied metadata that happens to reuse a reserved key name.
        metadata = _sanitize_metadata(handle.metadata)
        metadata[METADATA_SESSION_KEY] = handle.context_id
        metadata[METADATA_USER_KEY] = handle.user_id
        metadata[METADATA_TAGS_KEY] = list(handle.tags)
        return {
            "callbacks": [handle.raw],
            "metadata": metadata,
        }

    def trace_id_for(self, handle: TraceHandle) -> str | None:
        return getattr(handle.raw, "last_trace_id", None)

    def flush(self) -> None:
        get_client().flush()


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
