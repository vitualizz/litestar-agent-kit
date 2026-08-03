"""Conversational (multi-turn) agent adapter, built on Agno.

All Agno imports are deferred into the builder: the registry imports this
module even on the fake/offline path, and that path must never pay for (or
break on) the SDK import. Session ids are namespaced as
`"{agent_name}:{context_id}"` so two agents can never collide on a
client-supplied context id. Engine-native exceptions become `LLMUpstreamError`
here and nowhere else.
"""

import uuid
from typing import Any

from adapters.agents.credentials import require_api_key
from domain.errors import DomainError, LLMUpstreamError
from domain.models import AgentRequest, AgentResult
from domain.ports import AgentPort, AgentWiring, ObservabilityPort

CHAT_OUTPUT_KEY = "reply"
NAMESPACE_SEPARATOR = ":"

# Agno never lets a model exception escape `arun`: it logs the failure and hands
# back a RunOutput whose `status` is ERROR and whose `content` is the error
# message. Returning that unchecked would serve the provider's failure text to
# the caller as a perfectly ordinary 200 reply, so the status is the real error
# channel and has to be read as one.
_FAILED_RUN_STATUSES = frozenset({"ERROR", "CANCELLED"})


def _guard_run_status(run_output: Any) -> None:
    status = getattr(run_output, "status", None)
    name = getattr(status, "value", status)
    if isinstance(name, str) and name.upper() in _FAILED_RUN_STATUSES:
        raise LLMUpstreamError("Language model provider failed while handling the request.")

# Instrumenting Agno patches its run pipeline globally, so it must happen at
# most once per process — and only inside the builder, because instrumenting at
# import time would (a) run on the fake path and (b) resolve the global tracer
# provider before the composition root has let Langfuse install it.
_agno_instrumented = False


def _ensure_agno_instrumented() -> None:
    global _agno_instrumented
    if _agno_instrumented:
        return
    from openinference.instrumentation.agno import AgnoInstrumentor

    AgnoInstrumentor().instrument()
    _agno_instrumented = True


class AgnoAgentAdapter:
    """AgentPort over one Agno agent.

    `agent` is deliberately public: tests swap `agent.model` for a
    deterministic stub without a network or credentials. Session state lives in
    the agent's in-process db, hence `session_state_is_shared = False` — an
    assigned value, not a bare annotation, so the runtime capability check
    (`hasattr`) sees it.
    """

    session_state_is_shared: bool = False

    def __init__(
        self,
        agent: Any,
        *,
        agent_name: str,
        observability: ObservabilityPort,
        tags: tuple[str, ...],
    ) -> None:
        self.agent = agent
        self._agent_name = agent_name
        self._observability = observability
        self._tags = tags

    async def run(self, request: AgentRequest) -> AgentResult:
        context_id = request.context_id or str(uuid.uuid4())
        session_id = f"{self._agent_name}{NAMESPACE_SEPARATOR}{context_id}"
        handle = self._observability.start_trace(
            context_id=context_id,
            user_id=request.user_id,
            tags=self._tags,
            metadata=request.metadata,
        )
        with self._observability.span(handle):
            try:
                run_output = await self.agent.arun(
                    request.input, session_id=session_id, user_id=request.user_id
                )
            except DomainError:
                raise
            except Exception as exc:
                raise LLMUpstreamError(
                    "Language model provider failed while handling the request."
                ) from exc
        _guard_run_status(run_output)
        content = run_output.content
        reply = content if isinstance(content, str) else str(content)
        trace_id = self._observability.trace_id_for(handle) or ""
        return AgentResult(
            context_id=context_id, output={CHAT_OUTPUT_KEY: reply}, trace_id=trace_id
        )


def build_conversational_port(wiring: AgentWiring) -> AgentPort:
    """Build the chat-bound conversational port. Fails closed without a key."""
    api_key = require_api_key(wiring)
    _ensure_agno_instrumented()

    from agno.agent import Agent
    from agno.models.openai import OpenAIChat

    from adapters.agents.conversational.bounded_session_db import BoundedSessionDb

    agent = Agent(
        name=wiring.agent_name,
        model=OpenAIChat(id=wiring.model, api_key=api_key),
        db=BoundedSessionDb(max_entries=wiring.session_max_entries),
        add_history_to_context=True,
        telemetry=False,
    )
    return AgnoAgentAdapter(
        agent,
        agent_name=wiring.agent_name,
        observability=wiring.observability,
        tags=wiring.tags,
    )
