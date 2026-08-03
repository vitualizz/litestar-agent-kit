"""The summarize adapter's application service.

`SummarizeService` is the document-shaped wrapper over any `AgentPort`: it
turns a single document into one agent run and a single summary. Tracing
belongs to the agent adapter, not here — this service only reads the
engine-agnostic `AgentResult` and lifts `output["summary"]` into a plain
`SummarizeResult`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from domain.errors import LLMUpstreamError
from domain.models import AgentRequest
from domain.ports import AgentPort

DEFAULT_NAMESPACE = "summarize"
SUMMARY_KEY = "summary"


@dataclass(frozen=True)
class SummarizeResult:
    """Outcome of a single summarization run."""

    document_id: str
    summary: str
    trace_id: str


class SummarizeService:
    """Runs summarization through the injected agent port."""

    def __init__(self, agent: AgentPort, *, namespace: str = DEFAULT_NAMESPACE) -> None:
        self._agent = agent
        self._namespace = namespace

    async def run(
        self,
        *,
        document: str,
        document_id: str | None,
        user_id: str | None = None,
    ) -> SummarizeResult:
        request = AgentRequest(
            input=document,
            context_id=document_id,
            user_id=user_id,
            metadata={"kind": "summary"},
        )
        result = await self._agent.run(request)
        summary = _extract_summary(result.output)
        return SummarizeResult(
            document_id=result.context_id, summary=summary, trace_id=result.trace_id
        )


def _extract_summary(output: Mapping[str, Any]) -> str:
    summary = output.get(SUMMARY_KEY)
    if not summary:
        raise LLMUpstreamError("Agent produced no summary.")
    return summary if isinstance(summary, str) else str(summary)
