"""Canned agent outputs for tests and offline local runs.

Stdlib-only on purpose: tests and the composition root import these constants
without pulling in any agent SDK. Keys mirror what each real engine produces
(`reply` for chat, `summary` for summarize), so the fake is a drop-in
replacement at the service layer.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

FAKE_CHAT_OUTPUT: Mapping[str, Any] = MappingProxyType(
    {"reply": "This is a canned reply from the fake agent."}
)

FAKE_SUMMARIZE_OUTPUT: Mapping[str, Any] = MappingProxyType(
    {"summary": "This is a canned summary from the fake agent."}
)
