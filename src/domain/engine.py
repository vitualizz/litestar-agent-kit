"""The generic agent core.

`AgentEngine` orchestrates one agent run over any compiled LangGraph: it resolves
a context id, opens a trace, runs the graph with that context's persisted state,
and returns a plain `AgentResult` carrying the raw graph output. It knows nothing
about chat, HTTP, LLM vendors, or the tracing backend — only the ports it was
handed and the graph it was built with.
"""

import uuid
from collections.abc import Mapping, Sequence
from typing import Any

from langgraph.graph.state import CompiledStateGraph

from domain.errors import DomainError, InvalidAgentInputError, LLMUpstreamError
from domain.models import AgentResult
from domain.ports import _NO_METADATA, ObservabilityPort

NAMESPACE_SEPARATOR = ":"


class AgentEngine:
    """Runs a compiled graph once, with tracing attached, over generic state."""

    def __init__(
        self,
        *,
        graph: CompiledStateGraph,
        observability: ObservabilityPort,
        context_namespace: str,
        tags: Sequence[str] = (),
    ) -> None:
        if not context_namespace or not context_namespace.strip():
            raise ValueError("AgentEngine requires a non-empty context_namespace.")
        self._graph = graph
        self._observability = observability
        self._context_namespace = context_namespace
        self._tags = tuple(tags)

    @classmethod
    def for_agent(
        cls,
        *,
        name: str,
        graph: CompiledStateGraph,
        observability: ObservabilityPort,
        tags: Sequence[str] = (),
    ) -> "AgentEngine":
        return cls(graph=graph, observability=observability, context_namespace=name, tags=tags)

    async def run(
        self,
        *,
        input: Any,
        context_id: str | None = None,
        user_id: str | None = None,
        metadata: Mapping[str, Any] = _NO_METADATA,
    ) -> AgentResult:
        self._guard_input(input)
        resolved_context_id = context_id or str(uuid.uuid4())
        handle = self._observability.start_trace(
            context_id=resolved_context_id,
            user_id=user_id,
            tags=self._tags,
            metadata=metadata,
        )

        config = {
            **self._observability.config_for(handle),
            "configurable": {
                "thread_id": f"{self._context_namespace}{NAMESPACE_SEPARATOR}{resolved_context_id}"
            },
        }

        output = await self._invoke_graph(input, config)

        trace_id = self._observability.trace_id_for(handle) or ""
        return AgentResult(context_id=resolved_context_id, output=output, trace_id=trace_id)

    def _guard_input(self, input: Any) -> None:
        if not isinstance(input, Mapping):
            raise InvalidAgentInputError(
                f"AgentEngine.run expected a Mapping-shaped graph state, "
                f"got {type(input).__name__}."
            )

    async def _invoke_graph(self, input: Any, config: dict[str, Any]) -> Any:
        try:
            return await self._graph.ainvoke(input, config=config)
        except DomainError:
            raise
        except Exception as exc:
            raise LLMUpstreamError(
                "Language model provider failed while handling the request."
            ) from exc
