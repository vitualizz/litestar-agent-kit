"""Binds the generic conversational engine builder to the chat agent.

A thin wrapper so the registry points at `core_agents` uniformly for both
chat and triage — never at an engine builder directly.
"""

from engine.ports import AgentPort, AgentWiring
from engine.runners.agno import build_agno_port


def build_chat_port(wiring: AgentWiring) -> AgentPort:
    """Build the chat-bound conversational port. Fails closed without a key."""
    return build_agno_port(wiring)
