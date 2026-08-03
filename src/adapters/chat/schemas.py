"""HTTP request/response payloads.

Validation lives in the type itself via `msgspec.Meta`: Litestar enforces these
bounds during request decoding, so an over-length message — or a session id
that could smuggle separators or unbounded text into session keys and trace
attributes — is rejected with a 422 before any handler, dependency, or model
call runs.
"""

from typing import Annotated

import msgspec

MESSAGE_MIN_LENGTH = 1
MESSAGE_MAX_LENGTH = 4000
SESSION_ID_MAX_LENGTH = 128
ID_PATTERN = r"^[A-Za-z0-9_.-]+$"


class ChatRequest(msgspec.Struct):
    message: Annotated[
        str,
        msgspec.Meta(min_length=MESSAGE_MIN_LENGTH, max_length=MESSAGE_MAX_LENGTH),
    ]
    session_id: (
        Annotated[str, msgspec.Meta(max_length=SESSION_ID_MAX_LENGTH, pattern=ID_PATTERN)] | None
    ) = None


class ChatResponse(msgspec.Struct):
    session_id: str
    reply: str
    trace_id: str
