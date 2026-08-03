"""Ports: the interfaces the engine core depends on, defined at the consumer side.

Each concrete implementation lives outside `src/engine` (in `src/engine/runners`,
`src/engine/db`, `src/engine/tracing`, or a `core_agents/<agent>/runner_config.py`)
and is injected at composition time. Keeping these as `Protocol` types means
implementations satisfy them structurally without importing this module, and
keeping this module stdlib-only means no agent SDK, web framework, or tracing
library can ever leak into the core.
"""

from collections.abc import Mapping, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from engine.models import _NO_METADATA, AgentRequest, AgentResult, TraceHandle


@runtime_checkable
class ObservabilityPort(Protocol):
    """Owns all tracing knowledge on behalf of the engine core.

    The engine core calls these methods and treats every returned handle as
    opaque, so no tracing library ever needs to be imported inside `engine`.
    `span` brackets one agent run: the adapter opens whatever backend context
    it needs, records the trace id on the handle, and yields the same handle
    back.
    """

    def start_trace(
        self,
        *,
        context_id: str,
        user_id: str | None = None,
        tags: Sequence[str] = (),
        metadata: Mapping[str, Any] = _NO_METADATA,
    ) -> TraceHandle: ...

    def span(self, handle: TraceHandle) -> AbstractContextManager[TraceHandle]: ...

    def trace_id_for(self, handle: TraceHandle) -> str | None: ...

    def flush(self) -> None: ...


@runtime_checkable
class AgentPort(Protocol):
    """One agent engine behind one uniform seam.

    Every engine — transactional, conversational, or fake — is reduced to a
    single async call so the services and the composition root never learn
    which SDK sits behind it.
    """

    async def run(self, request: AgentRequest) -> AgentResult: ...


@runtime_checkable
class SessionStateCapability(Protocol):
    """Declares where an agent's session state lives.

    `False` means state is process-local (a multi-worker deployment would split
    a session across processes), which the startup guard uses to fail closed.
    Runtime checks rely on `hasattr`, so implementations must assign a real
    value, not just annotate the attribute.
    """

    session_state_is_shared: bool


@dataclass(frozen=True)
class AgentWiring:
    """Everything a port builder needs, flattened to stdlib values.

    Builders receive this instead of `Settings` so nothing under `engine` ever
    imports the composition root's configuration machinery, or the settings
    validation library it is built on.
    """

    agent_name: str
    model: str
    api_key: str | None
    observability: ObservabilityPort
    tags: tuple[str, ...] = ()
    session_max_entries: int = 1000
