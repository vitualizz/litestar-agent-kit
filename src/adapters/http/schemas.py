"""HTTP request/response payloads.

Validation lives in the type itself via `msgspec.Meta`: Litestar enforces these
bounds during request decoding, so an over-length or empty message is rejected
with a 422 before any handler, dependency, or model call runs.
"""

from typing import Annotated

import msgspec

MESSAGE_MIN_LENGTH = 1
MESSAGE_MAX_LENGTH = 4000


class ChatRequest(msgspec.Struct):
    message: Annotated[
        str,
        msgspec.Meta(min_length=MESSAGE_MIN_LENGTH, max_length=MESSAGE_MAX_LENGTH),
    ]
    session_id: str | None = None


class ChatResponse(msgspec.Struct):
    session_id: str
    reply: str
    trace_id: str
