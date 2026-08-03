"""Shared fail-closed credential check for every real agent builder.

One function instead of a per-builder copy, so the "no key means no start, with
an error naming the agent" behavior cannot drift between engines. Deliberately
imports no SDK: it must stay importable on the fake/offline path.
"""

from engine.errors import LLMConfigurationError
from engine.ports import AgentWiring


def require_api_key(wiring: AgentWiring) -> str:
    if not wiring.api_key:
        raise LLMConfigurationError(
            f"Agent {wiring.agent_name!r} has no LLM API key. Set OPENAI_API_KEY or "
            "enable the offline fake with USE_FAKE_LLM=true for local runs."
        )
    return wiring.api_key
