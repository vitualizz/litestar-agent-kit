"""The application's single domain service.

`AgentService` orchestrates one chat turn: it resolves the session, opens a
trace, runs the graph with that session's persisted state, and returns a plain
`ChatResult`. It knows nothing about HTTP, LLM vendors, or the tracing backend —
only the ports it was handed.
"""

import uuid

from langchain_core.messages import BaseMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph

from domain.errors import DomainError, LLMUpstreamError
from domain.models import ChatResult
from domain.ports import ObservabilityPort

DEFAULT_TAGS = ("chat",)


class AgentService:
    """Runs chat turns through the compiled graph with tracing attached."""

    def __init__(self, graph: CompiledStateGraph, observability: ObservabilityPort) -> None:
        self._graph = graph
        self._observability = observability

    async def run(
        self,
        *,
        message: str,
        session_id: str | None,
        user_id: str | None = None,
    ) -> ChatResult:
        resolved_session_id = session_id or str(uuid.uuid4())
        handle = self._observability.start_trace(
            session_id=resolved_session_id,
            user_id=user_id,
            tags=DEFAULT_TAGS,
        )

        config = {
            **self._observability.config_for(handle),
            "configurable": {"thread_id": resolved_session_id},
        }

        final_state = await self._invoke_graph(message, config)

        reply = _extract_reply(final_state)
        trace_id = self._observability.trace_id_for(handle) or ""
        return ChatResult(session_id=resolved_session_id, reply=reply, trace_id=trace_id)

    async def _invoke_graph(self, message: str, config: dict) -> dict:
        try:
            return await self._graph.ainvoke(
                {"messages": [HumanMessage(content=message)]},
                config=config,
            )
        except DomainError:
            raise
        except Exception as exc:
            raise LLMUpstreamError(
                "Language model provider failed while handling the request."
            ) from exc


def _extract_reply(state: dict) -> str:
    messages: list[BaseMessage] = state.get("messages", [])
    if not messages:
        raise LLMUpstreamError("Graph produced no messages to reply with.")

    content = messages[-1].content
    if isinstance(content, str):
        return content
    return str(content)
