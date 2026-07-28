"""Framework-agnostic domain data structures.

`TraceHandle` is the key indirection that lets observability metadata (and an
opaque provider-specific callback object) travel through the domain without the
domain importing any tracing library. The concrete handler lives in `raw` as an
opaque value; only the observability adapter ever interprets it.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any


def _default_metadata() -> Mapping[str, Any]:
    # Deferred import: ports.py imports TraceHandle from this module, so importing
    # ports at module load time would create a circular import. Resolving the
    # shared sentinel lazily, only when a handle is built, breaks that cycle.
    from domain.ports import _NO_METADATA

    return _NO_METADATA


@dataclass(frozen=True)
class AgentResult:
    """Outcome of a single agent run: the raw graph output plus its trace."""

    context_id: str
    output: Any
    trace_id: str


@dataclass
class TraceHandle:
    """Opaque carrier for one request's tracing context.

    `raw` holds the provider-specific callback object (or `None` when tracing is
    disabled). The domain treats it as an unreadable token and hands it straight
    back to the observability port; only the adapter knows its real type.
    """

    context_id: str
    user_id: str | None = None
    tags: tuple[str, ...] = field(default_factory=tuple)
    metadata: Mapping[str, Any] = field(default_factory=_default_metadata)
    raw: Any = None
