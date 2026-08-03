"""Transactional (single-shot) agent adapter, built on Pydantic AI.

This module is the only place Pydantic AI is imported. The builder is bound to
the summarize agent on purpose — the registry asserts identity on it, so a
generic factory would break the fail-closed wiring contract. Engine-native
exceptions are converted to `LLMUpstreamError` here and nowhere else, so no SDK
exception ever escapes the adapter boundary.
"""

import uuid

from pydantic_ai import Agent, InstrumentationSettings
from pydantic_ai.capabilities.instrumentation import Instrumentation
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from adapters.agents.credentials import require_api_key
from adapters.agents.transactional.outputs import SummaryOutput
from domain.errors import DomainError, LLMUpstreamError
from domain.models import AgentRequest, AgentResult
from domain.ports import AgentPort, AgentWiring, ObservabilityPort

# The prompt framing that used to live in the summarize graph; the document
# itself arrives as the run input.
SUMMARIZE_INSTRUCTIONS = "Summarize:"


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


def build_transactional_port(wiring: AgentWiring) -> AgentPort:
    """Build the summarize-bound transactional port. Fails closed without a key."""
    api_key = require_api_key(wiring)
    model = OpenAIChatModel(wiring.model, provider=OpenAIProvider(api_key=api_key))
    agent = Agent(
        model,
        output_type=SummaryOutput,
        instructions=SUMMARIZE_INSTRUCTIONS,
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
