"""The chat adapter's application service.

`AgentService` is the chat-shaped wrapper over any `AgentPort`: it turns a
single user message into one agent run and a single reply. Tracing belongs to
the agent adapter, not here — this service never sees the observability port,
it only reads the engine-agnostic `AgentResult` and lifts `output["reply"]`
into a plain `ChatResult`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from engine.errors import LLMUpstreamError
from engine.models import AgentRequest
from engine.ports import AgentPort

DEFAULT_NAMESPACE = "chat"
REPLY_KEY = "reply"


@dataclass(frozen=True)
class ChatResult:
    """Outcome of a single chat turn."""

    session_id: str
    reply: str
    trace_id: str


class AgentService:
    """Runs chat turns through the injected agent port."""

    def __init__(self, agent: AgentPort, *, namespace: str = DEFAULT_NAMESPACE) -> None:
        self._agent = agent
        self._namespace = namespace

    async def run(
        self,
        *,
        message: str,
        session_id: str | None,
        user_id: str | None = None,
    ) -> ChatResult:
        request = AgentRequest(input=message, context_id=session_id, user_id=user_id)
        result = await self._agent.run(request)
        reply = _extract_reply(result.output)
        return ChatResult(session_id=result.context_id, reply=reply, trace_id=result.trace_id)


def _extract_reply(output: Mapping[str, Any]) -> str:
    reply = output.get(REPLY_KEY)
    if not reply:
        raise LLMUpstreamError("Agent produced no reply.")
    return reply if isinstance(reply, str) else str(reply)
