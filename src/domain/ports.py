"""Ports: the interfaces the domain depends on, defined at the consumer side.

Each adapter in `app.adapters` provides a concrete implementation, injected into
the domain at composition time. Keeping these as `Protocol` types means adapters
satisfy them structurally without importing the domain's abstractions.
"""

from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import Any, Protocol, runtime_checkable

from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver

from domain.models import TraceHandle

# The canonical empty-metadata sentinel: a read-only mapping shared as the default
# for every trace so no mutable default is ever aliased across calls.
_NO_METADATA: Mapping[str, Any] = MappingProxyType({})


@runtime_checkable
class LLMProviderPort(Protocol):
    """Supplies the chat model the graph reasons with."""

    def get_model(self) -> BaseChatModel: ...


@runtime_checkable
class CheckpointerPort(Protocol):
    """Supplies the graph's conversation-state persistence."""

    def get_checkpointer(self) -> BaseCheckpointSaver: ...

    @property
    def is_persistent(self) -> bool: ...


@runtime_checkable
class ObservabilityPort(Protocol):
    """Owns all tracing knowledge on behalf of the domain.

    The domain calls these methods and treats every returned handle as opaque,
    so no tracing library ever needs to be imported inside the domain.
    """

    def start_trace(
        self,
        *,
        context_id: str,
        user_id: str | None = None,
        tags: Sequence[str] = (),
        metadata: Mapping[str, Any] = _NO_METADATA,
    ) -> TraceHandle: ...

    def config_for(self, handle: TraceHandle) -> dict[str, Any]: ...

    def trace_id_for(self, handle: TraceHandle) -> str | None: ...

    def flush(self) -> None: ...
