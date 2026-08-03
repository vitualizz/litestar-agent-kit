"""Transactional (single-shot) agent adapter, built on Pydantic AI.

This module is the only place Pydantic AI is imported. The builder takes its
output type and instructions as explicit keyword arguments rather than
importing a concrete `BaseModel` itself — binding this module to one agent's
schema would make `engine` depend on `core_agents`, inverting the layer order
(`app > api > core_agents > engine`). Each agent's own
`core_agents/<agent>/runner_config.py` closes over its schema and calls this
builder. Engine-native exceptions are converted to `LLMUpstreamError` here and
nowhere else, so no SDK exception ever escapes the adapter boundary.
"""

import uuid

from pydantic import BaseModel
from pydantic_ai import Agent, InstrumentationSettings
from pydantic_ai.capabilities.instrumentation import Instrumentation
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from engine.errors import DomainError, LLMUpstreamError
from engine.models import AgentRequest, AgentResult
from engine.ports import AgentPort, AgentWiring, ObservabilityPort
from engine.runners.credentials import require_api_key


class PydanticAIAgentAdapter:
    """AgentPort over one Pydantic AI agent.

    `agent` is deliberately public: tests reach it to `override(model=...)`
    with a deterministic model without a network or credentials.
    """

    def __init__(
        self,
        agent: Agent,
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
        handle = self._observability.start_trace(
            context_id=context_id,
            user_id=request.user_id,
            tags=self._tags,
            metadata=request.metadata,
        )
        with self._observability.span(handle):
            try:
                run_result = await self.agent.run(request.input)
            except DomainError:
                raise
            except Exception as exc:
                raise LLMUpstreamError(
                    "Language model provider failed while handling the request."
                ) from exc
        trace_id = self._observability.trace_id_for(handle) or ""
        return AgentResult(
            context_id=context_id,
            output=run_result.output.model_dump(),
            trace_id=trace_id,
        )


def build_pydantic_ai_port(
    wiring: AgentWiring, *, output_type: type[BaseModel], instructions: str
) -> AgentPort:
    """Build a transactional (Pydantic AI) port for one agent.

    `output_type` and `instructions` come from the calling agent's own
    `runner_config.py` — never a default here — so this module never imports a
    concrete agent schema. Fails closed without a key.
    """
    api_key = require_api_key(wiring)
    model = OpenAIChatModel(wiring.model, provider=OpenAIProvider(api_key=api_key))
    agent = Agent(
        model,
        output_type=output_type,
        instructions=instructions,
        name=wiring.agent_name,
        # Default settings resolve the global tracer provider — the one Langfuse
        # installs when the composition root constructs observability first.
        capabilities=[Instrumentation(settings=InstrumentationSettings())],
    )
    return PydanticAIAgentAdapter(
        agent,
        agent_name=wiring.agent_name,
        observability=wiring.observability,
        tags=wiring.tags,
    )
