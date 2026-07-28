"""No-op observability adapter — the fail-open default.

Used whenever Langfuse is not configured. It satisfies the observability port
while doing nothing, so the chat path works unchanged with tracing simply
absent. Trace ids are `None`, which the service surfaces as an empty string.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from domain.models import TraceHandle
from domain.ports import _NO_METADATA


class NoopObservability:
    """Observability port implementation that records nothing."""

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

    def config_for(self, handle: TraceHandle) -> dict[str, Any]:
        return {}

    def trace_id_for(self, handle: TraceHandle) -> str | None:
        return None

    def flush(self) -> None:
        return None
