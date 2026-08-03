"""Binds the generic transactional engine builder to the triage agent's schema.

This is the ONLY module that imports `TriageOutput` alongside the engine
builder — `engine/runners/pydantic_ai.py` never imports a concrete agent
schema, so binding happens here, one layer up, keeping `core_agents -> engine`
the only legal direction.
"""

from core_agents.triage.schemas import TriageOutput
from engine.ports import AgentPort, AgentWiring
from engine.runners.pydantic_ai import build_pydantic_ai_port

# The prompt framing the triage agent runs under; the ticket text itself
# arrives as the run input.
TRIAGE_INSTRUCTIONS = (
    "Triage this support ticket. Classify it into exactly one category "
    "(bug, billing, feature_request, or other), assign a severity from 1 "
    "(trivial) to 5 (critical), and write a one-sentence summary."
)


def build_triage_port(wiring: AgentWiring) -> AgentPort:
    """Build the triage-bound transactional port. Fails closed without a key."""
    return build_pydantic_ai_port(
        wiring, output_type=TriageOutput, instructions=TRIAGE_INSTRUCTIONS
    )
