"""No-op observability adapter — the fail-open default.

Used whenever Langfuse is not configured. It satisfies the observability port
while doing nothing, so every agent works unchanged with tracing simply absent.
`trace_id_for` returning `None` here is the ONLY sanctioned empty-trace-id path
in the system; services surface it as an empty string.
"""

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager, nullcontext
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

    def span(self, handle: TraceHandle) -> AbstractContextManager[TraceHandle]:
        return nullcontext(handle)

    def trace_id_for(self, handle: TraceHandle) -> str | None:
        return None

    def flush(self) -> None:
        return None
