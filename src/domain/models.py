"""Framework-agnostic domain data structures.

`TraceHandle` is the key indirection that lets observability metadata (and an
opaque provider-specific callback object) travel through the domain without the
domain importing any tracing library. The concrete handler lives in `raw` as an
opaque value; only the observability adapter ever interprets it.
"""

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ChatResult:
    """Outcome of a single chat turn."""

    session_id: str
    reply: str
    trace_id: str


@dataclass
class TraceHandle:
    """Opaque carrier for one request's tracing context.

    `raw` holds the provider-specific callback object (or `None` when tracing is
    disabled). The domain treats it as an unreadable token and hands it straight
    back to the observability port; only the adapter knows its real type.
    """

    session_id: str
    user_id: str | None = None
    tags: tuple[str, ...] = field(default_factory=tuple)
    raw: Any = None
