"""Deterministic offline agent adapter.

Replaces every real engine when `USE_FAKE_LLM=true`: zero network, zero
credentials, and it must never raise `LLMConfigurationError`. It runs the SAME
trace lifecycle as the real adapters (start_trace -> span -> result), so the
observability contract is exercised even in fully offline test runs.
"""

import uuid
from collections.abc import Mapping
from typing import Any

from domain.models import AgentRequest, AgentResult
from domain.ports import ObservabilityPort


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
