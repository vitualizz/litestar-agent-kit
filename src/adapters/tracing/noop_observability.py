"""No-op observability adapter — the fail-open default.

Used whenever Langfuse is not configured. It satisfies the observability port
while doing nothing, so the chat path works unchanged with tracing simply
absent. Trace ids are `None`, which the service surfaces as an empty string.
"""

from collections.abc import Sequence
from typing import Any

from domain.models import TraceHandle


class NoopObservability:
    """Observability port implementation that records nothing."""

    def start_trace(
        self,
        *,
        session_id: str,
        user_id: str | None = None,
        tags: Sequence[str] = (),
    ) -> TraceHandle:
        return TraceHandle(session_id=session_id, user_id=user_id, tags=tuple(tags), raw=None)

    def config_for(self, handle: TraceHandle) -> dict[str, Any]:
        return {}

    def trace_id_for(self, handle: TraceHandle) -> str | None:
        return None

    def flush(self) -> None:
        return None
