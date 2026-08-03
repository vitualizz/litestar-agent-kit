"""Structured output schema and HTTP request/response payloads for triage.

`TriageOutput` gives the model three independent ways to fail extraction
(an out-of-Literal category, an out-of-range severity, a missing summary),
none of which chat's single-field `_extract_reply` can raise — proving
triage genuinely exercises different failure modes, not a copy of chat.
`TriageRequest`/`TriageResponse` are `msgspec.Struct`s (validated by Litestar
at the HTTP boundary) and are deliberately named so their field set overlaps
`ChatResponse` only at `trace_id`, so triage can never be mistaken for a chat
twin at the wire level.
"""

from typing import Annotated, Literal

import msgspec
from pydantic import BaseModel, Field

TICKET_MIN_LENGTH = 1
TICKET_MAX_LENGTH = 20000
TICKET_ID_MAX_LENGTH = 128
ID_PATTERN = r"^[A-Za-z0-9_.-]+$"

TRIAGE_SEVERITY_MIN = 1
TRIAGE_SEVERITY_MAX = 5


class TriageOutput(BaseModel):
    """The triage agent's structured result."""

    category: Literal["bug", "billing", "feature_request", "other"]
    severity: int = Field(ge=TRIAGE_SEVERITY_MIN, le=TRIAGE_SEVERITY_MAX)
    summary: str


class TriageRequest(msgspec.Struct):
    ticket: Annotated[
        str,
        msgspec.Meta(min_length=TICKET_MIN_LENGTH, max_length=TICKET_MAX_LENGTH),
    ]
    ticket_id: (
        Annotated[str, msgspec.Meta(max_length=TICKET_ID_MAX_LENGTH, pattern=ID_PATTERN)] | None
    ) = None


class TriageResponse(msgspec.Struct):
    ticket_id: str
    category: str
    severity: int
    summary: str
    trace_id: str
