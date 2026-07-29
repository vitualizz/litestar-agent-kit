"""HTTP request/response payloads.

Validation lives in the type itself via `msgspec.Meta`: Litestar enforces these
bounds during request decoding, so an over-length or empty document is rejected
with a 422 before any handler, dependency, or model call runs.
"""

from typing import Annotated

import msgspec

DOCUMENT_MIN_LENGTH = 1
DOCUMENT_MAX_LENGTH = 20000


class SummarizeRequest(msgspec.Struct):
    document: Annotated[
        str,
        msgspec.Meta(min_length=DOCUMENT_MIN_LENGTH, max_length=DOCUMENT_MAX_LENGTH),
    ]
    document_id: str | None = None


class SummarizeResponse(msgspec.Struct):
    document_id: str
    summary: str
    trace_id: str
