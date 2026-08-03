"""The agent registry: the single place new agents are declared.

`AgentDefinition` is data — the engine kind, port builder, service constructor,
controller, and fake output for one agent. `AGENTS` is the tuple the
composition root iterates to wire every agent identically. Adding an agent
means adding an entry here, not editing `plugin.py`; declaring an unknown
engine, a duplicate name, or a name that would break session namespacing fails
startup closed instead of failing on the first request.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from litestar import Controller
from litestar.exceptions import ImproperlyConfiguredException

from adapters.agents.conversational.agno_agent import build_conversational_port
from adapters.agents.fake.canned_outputs import FAKE_CHAT_OUTPUT, FAKE_SUMMARIZE_OUTPUT
from adapters.agents.transactional.pydantic_ai_agent import build_transactional_port
from adapters.chat.controller import ChatController
from adapters.chat.service import AgentService
from adapters.summarize.controller import SummarizeController
from adapters.summarize.service import SummarizeService
from app.config import Settings
from domain.ports import AgentPort, AgentWiring

KNOWN_ENGINES = frozenset({"transactional", "conversational"})

# Conversational session ids are namespaced "{agent_name}:{context_id}"; an
# agent name containing the separator could forge its way into another agent's
# session namespace, so it is rejected at declaration time.
NAMESPACE_SEPARATOR = ":"


@dataclass(frozen=True)
class AgentDefinition:
    """One agent's wiring: engine, port builder, service, controller, fake output."""

    name: str
    engine: str
    build_port: Callable[[AgentWiring], AgentPort]
    build_service: Callable[..., Any]
    controller: type[Controller]
    fake_output: Mapping[str, Any]
    model: str | None = None
    tags: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ImproperlyConfiguredException("AgentDefinition.name must be non-empty.")
        if NAMESPACE_SEPARATOR in self.name:
            raise ImproperlyConfiguredException(
                f"AgentDefinition.name {self.name!r} must not contain "
                f"{NAMESPACE_SEPARATOR!r}: it is the session-namespace separator."
            )
        if self.engine not in KNOWN_ENGINES:
            raise ImproperlyConfiguredException(
                f"Agent {self.name!r} declares unknown engine {self.engine!r}. "
                f"Known engines: {sorted(KNOWN_ENGINES)}."
            )


def resolve_model(definition: AgentDefinition, settings: Settings) -> str:
    """Single precedence point: per-agent definition.model wins, else settings.llm_model."""
    return definition.model or settings.llm_model


class RateLimitConfig(NamedTuple):
    max_requests: int
    window_seconds: float


# Per-agent OVERRIDES only. An agent with no entry falls back to
# settings.rate_limit_max_requests / rate_limit_window_seconds, so
# RATE_LIMIT_MAX_REQUESTS keeps its documented meaning for /chat.
RATE_LIMITS: dict[str, RateLimitConfig] = {
    "summarize": RateLimitConfig(max_requests=5, window_seconds=60.0),
}

AGENTS: tuple[AgentDefinition, ...] = (
    AgentDefinition(
        name="chat",
        engine="conversational",
        build_port=build_conversational_port,
        build_service=AgentService,
        controller=ChatController,
        fake_output=FAKE_CHAT_OUTPUT,
        tags=("chat",),
    ),
    AgentDefinition(
        name="summarize",
        engine="transactional",
        build_port=build_transactional_port,
        build_service=SummarizeService,
        controller=SummarizeController,
        fake_output=FAKE_SUMMARIZE_OUTPUT,
        tags=("summarize",),
    ),
)
