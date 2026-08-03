"""The triage agent's application service.

`TriageService` is the ticket-shaped wrapper over any `AgentPort`. Extraction
validates all three output keys independently (`category`, `severity`,
`summary`) because the agent SDK's own schema validation only guards the real
Pydantic AI path — the fake/offline path hands back a plain mapping with no
validation at all, so an unguarded read would let a malformed fake or a
misbehaving model serve a broken response as a 200.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from engine.errors import LLMUpstreamError
from engine.models import AgentRequest
from engine.ports import AgentPort

DEFAULT_NAMESPACE = "triage"

CATEGORY_KEY = "category"
SEVERITY_KEY = "severity"
SUMMARY_KEY = "summary"

_VALID_CATEGORIES = frozenset({"bug", "billing", "feature_request", "other"})
_SEVERITY_MIN = 1
_SEVERITY_MAX = 5


@dataclass(frozen=True)
class TriageResult:
    """Outcome of a single triage run."""

    ticket_id: str
    category: str
    severity: int
    summary: str
    trace_id: str


class TriageService:
    """Runs triage through the injected agent port."""

    def __init__(self, agent: AgentPort, *, namespace: str = DEFAULT_NAMESPACE) -> None:
        self._agent = agent
        self._namespace = namespace

    async def run(
        self,
        *,
        ticket: str,
        ticket_id: str | None,
        user_id: str | None = None,
    ) -> TriageResult:
        request = AgentRequest(
            input=ticket,
            context_id=ticket_id,
            user_id=user_id,
            metadata={"kind": "triage"},
        )
        result = await self._agent.run(request)
        category, severity, summary = _extract_triage_fields(result.output)
        return TriageResult(
            ticket_id=result.context_id,
            category=category,
            severity=severity,
            summary=summary,
            trace_id=result.trace_id,
        )


def _extract_triage_fields(output: Mapping[str, Any]) -> tuple[str, int, str]:
    category = output.get(CATEGORY_KEY)
    if not isinstance(category, str) or category not in _VALID_CATEGORIES:
        raise LLMUpstreamError(
            f"Agent produced an invalid category: {category!r}. "
            f"Expected one of {sorted(_VALID_CATEGORIES)}."
        )

    severity = output.get(SEVERITY_KEY)
    if not isinstance(severity, int) or isinstance(severity, bool):
        raise LLMUpstreamError(f"Agent produced a non-integer severity: {severity!r}.")
    if not (_SEVERITY_MIN <= severity <= _SEVERITY_MAX):
        raise LLMUpstreamError(
            f"Agent produced an out-of-range severity: {severity!r}. "
            f"Expected {_SEVERITY_MIN}..{_SEVERITY_MAX}."
        )

    summary = output.get(SUMMARY_KEY)
    if not summary:
        raise LLMUpstreamError("Agent produced no summary.")
    summary = summary if isinstance(summary, str) else str(summary)

    return category, severity, summary
