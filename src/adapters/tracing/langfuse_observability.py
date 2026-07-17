"""Langfuse-backed observability adapter.

This module is the only place that imports Langfuse. It configures the SDK's
singleton client once at construction, then mints a fresh callback handler for
every trace so no handler state is ever shared across concurrent requests.
"""

from collections.abc import Sequence
from typing import Any

from langfuse import get_client
from langfuse.langchain import CallbackHandler

from domain.models import TraceHandle

METADATA_SESSION_KEY = "langfuse_session_id"
METADATA_USER_KEY = "langfuse_user_id"
METADATA_TAGS_KEY = "langfuse_tags"


class LangfuseObservability:
    """Observability port implementation backed by Langfuse."""

    def __init__(self, public_key: str, secret_key: str, base_url: str) -> None:
        # First call to get_client seeds the SDK singleton with these credentials;
        # later calls (for example in flush) reuse that same configured client.
        self._client = get_client(public_key=public_key, secret_key=secret_key, host=base_url)

    def start_trace(
        self,
        *,
        session_id: str,
        user_id: str | None = None,
        tags: Sequence[str] = (),
    ) -> TraceHandle:
        # A brand-new handler per call keeps request traces isolated under load.
        handler = CallbackHandler()
        return TraceHandle(
            session_id=session_id,
            user_id=user_id,
            tags=tuple(tags),
            raw=handler,
        )

    def config_for(self, handle: TraceHandle) -> dict[str, Any]:
        return {
            "callbacks": [handle.raw],
            "metadata": {
                METADATA_SESSION_KEY: handle.session_id,
                METADATA_USER_KEY: handle.user_id,
                METADATA_TAGS_KEY: list(handle.tags),
            },
        }

    def trace_id_for(self, handle: TraceHandle) -> str | None:
        return getattr(handle.raw, "last_trace_id", None)

    def flush(self) -> None:
        get_client().flush()
