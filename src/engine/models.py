"""Framework-agnostic engine data structures.

`TraceHandle` is the key indirection that lets observability metadata travel
through an agent run without any layer importing a tracing library: the
observability adapter records the backend trace id on the handle it minted, and
everyone else treats the handle as an opaque token. `AgentRequest` and
`AgentResult` are the uniform envelope every agent engine speaks, so services
never see an SDK-shaped input or output.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any

# The canonical empty-metadata sentinel: a read-only mapping shared as the default
# for every trace so no mutable default is ever aliased across calls. Lives here
# (not in ports.py) so this module has no reason to import ports and the old
# ports<->models cycle cannot recur.
_NO_METADATA: Mapping[str, Any] = MappingProxyType({})


def _default_metadata() -> Mapping[str, Any]:
    return _NO_METADATA


@dataclass(frozen=True)
class AgentRequest:
    """One agent run's input: the text plus its conversational/trace context."""

    input: str
    context_id: str | None = None
    user_id: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=_default_metadata)


@dataclass(frozen=True)
class AgentResult:
    """Outcome of a single agent run: a mapping-shaped output plus its trace."""

    context_id: str
    output: Mapping[str, Any]
    trace_id: str


@dataclass
class TraceHandle:
    """Opaque carrier for one request's tracing context.

    `trace_id` is filled in by the observability adapter when its span opens
    (and stays `None` under the no-op adapter — the only sanctioned empty
    trace-id path). `raw` remains available for any provider-specific object an
    adapter needs to smuggle alongside; only the adapter knows its real type.
    """

    context_id: str
    user_id: str | None = None
    tags: tuple[str, ...] = field(default_factory=tuple)
    metadata: Mapping[str, Any] = field(default_factory=_default_metadata)
    raw: Any = None
    trace_id: str | None = None
