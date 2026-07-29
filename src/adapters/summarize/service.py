"""The summarize adapter's application service.

`SummarizeService` is the document-shaped wrapper over the generic `AgentEngine`:
it turns a single document into a graph run and a single summary, resolving the
document id, attaching the `summarize` tag, and returning a plain
`SummarizeResult`. It knows nothing about HTTP, LLM vendors, or the tracing
backend — only the engine it wraps.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from langgraph.graph.state import CompiledStateGraph

from domain.engine import AgentEngine
from domain.errors import LLMUpstreamError
from domain.ports import ObservabilityPort

DEFAULT_NAMESPACE = "summarize"
DEFAULT_TAGS = ("summarize",)


@dataclass(frozen=True)
class SummarizeResult:
    """Outcome of a single summarization run."""

    document_id: str
    summary: str
    trace_id: str


class SummarizeService:
    """Runs summarization through the generic engine with the summarize graph attached."""

    def __init__(
        self,
        graph: CompiledStateGraph,
        observability: ObservabilityPort,
        *,
        namespace: str = DEFAULT_NAMESPACE,
        tags: Sequence[str] = DEFAULT_TAGS,
    ) -> None:
        self._engine = AgentEngine.for_agent(
            name=namespace, graph=graph, observability=observability, tags=tags
        )

    async def run(
        self,
        *,
        document: str,
        document_id: str | None,
        user_id: str | None = None,
    ) -> SummarizeResult:
        result = await self._engine.run(
            input={"document": document},
            context_id=document_id,
            user_id=user_id,
            metadata={"kind": "summary"},
        )
        summary = _extract_summary(result.output)
        return SummarizeResult(
            document_id=result.context_id, summary=summary, trace_id=result.trace_id
        )


def _extract_summary(state: dict) -> str:
    summary = state.get("summary")
    if not summary:
        raise LLMUpstreamError("Graph produced no summary.")
    return summary
