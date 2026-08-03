"""Deterministic offline agent adapter.

Replaces every real engine when `USE_FAKE_LLM=true`: zero network, zero
credentials, and it must never raise `LLMConfigurationError`. It runs the SAME
trace lifecycle as the real adapters (start_trace -> span -> result), so the
observability contract is exercised even in fully offline test runs. The
canned output constants live here too (folded in from the old
`canned_outputs.py`): stdlib-only, so tests and the composition root can
import them without pulling in any agent SDK. Keys mirror what each real
engine produces (`reply` for chat, the three triage keys for triage), so the
fake is a drop-in replacement at the service layer.
"""

import uuid
from collections.abc import Mapping
from types import MappingProxyType
from typing import Any

from engine.models import AgentRequest, AgentResult
from engine.ports import AgentPort, AgentWiring, ObservabilityPort

FAKE_CHAT_OUTPUT: Mapping[str, Any] = MappingProxyType(
    {"reply": "This is a canned reply from the fake agent."}
)

FAKE_TRIAGE_OUTPUT: Mapping[str, Any] = MappingProxyType(
    {
        "category": "other",
        "severity": 1,
        "summary": "This is a canned triage summary from the fake agent.",
    }
)


class FakeAgentAdapter:
    """AgentPort that returns a fixed output through the real trace lifecycle."""

    def __init__(
        self,
        fake_output: Mapping[str, Any],
        observability: ObservabilityPort,
        *,
        tags: tuple[str, ...] = (),
    ) -> None:
        self._fake_output = dict(fake_output)
        self._observability = observability
        self._tags = tags

    async def run(self, request: AgentRequest) -> AgentResult:
        context_id = request.context_id or str(uuid.uuid4())
        handle = self._observability.start_trace(
            context_id=context_id,
            user_id=request.user_id,
            tags=self._tags,
            metadata=request.metadata,
        )
        with self._observability.span(handle):
            output = dict(self._fake_output)
        trace_id = self._observability.trace_id_for(handle) or ""
        return AgentResult(context_id=context_id, output=output, trace_id=trace_id)


def build_fake_port(wiring: AgentWiring, *, fake_output: Mapping[str, Any]) -> AgentPort:
    """Build the offline fake port. Shape-parity with the real engine builders."""
    return FakeAgentAdapter(fake_output, wiring.observability, tags=wiring.tags)
