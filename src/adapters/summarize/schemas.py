"""HTTP request/response payloads.

Validation lives in the type itself via `msgspec.Meta`: Litestar enforces these
bounds during request decoding, so an over-length document — or a document id
that could smuggle separators or unbounded text into session keys and trace
attributes — is rejected with a 422 before any handler, dependency, or model
call runs.
"""

from typing import Annotated

import msgspec

DOCUMENT_MIN_LENGTH = 1
DOCUMENT_MAX_LENGTH = 20000
DOCUMENT_ID_MAX_LENGTH = 128
ID_PATTERN = r"^[A-Za-z0-9_.-]+$"


class SummarizeRequest(msgspec.Struct):
    document: Annotated[
        str,
        msgspec.Meta(min_length=DOCUMENT_MIN_LENGTH, max_length=DOCUMENT_MAX_LENGTH),
    ]
    document_id: (
        Annotated[str, msgspec.Meta(max_length=DOCUMENT_ID_MAX_LENGTH, pattern=ID_PATTERN)] | None
    ) = None


class SummarizeResponse(msgspec.Struct):
    document_id: str
    summary: str
    trace_id: str
