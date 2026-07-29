"""The chat adapter's application service.

`AgentService` is the chat-shaped wrapper over the generic `AgentEngine`: it turns
a single user message into a graph run and a single reply, resolving the session,
attaching the `chat` tag, and returning a plain `ChatResult`. It knows nothing
about HTTP, LLM vendors, or the tracing backend — only the engine it wraps.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from langchain_core.messages import BaseMessage, HumanMessage
from langgraph.graph.state import CompiledStateGraph

from domain.engine import AgentEngine
from domain.errors import LLMUpstreamError
from domain.ports import ObservabilityPort

DEFAULT_NAMESPACE = "chat"
DEFAULT_TAGS = ("chat",)


@dataclass(frozen=True)
class ChatResult:
    """Outcome of a single chat turn."""

    session_id: str
    reply: str
    trace_id: str


class AgentService:
    """Runs chat turns through the generic engine with the chat graph attached."""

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
        message: str,
        session_id: str | None,
        user_id: str | None = None,
    ) -> ChatResult:
        result = await self._engine.run(
            input={"messages": [HumanMessage(content=message)]},
            context_id=session_id,
            user_id=user_id,
        )
        reply = _extract_reply(result.output)
        return ChatResult(session_id=result.context_id, reply=reply, trace_id=result.trace_id)


def _extract_reply(state: dict) -> str:
    messages: list[BaseMessage] = state.get("messages", [])
    if not messages:
        raise LLMUpstreamError("Graph produced no messages to reply with.")

    content = messages[-1].content
    if isinstance(content, str):
        return content
    return str(content)
