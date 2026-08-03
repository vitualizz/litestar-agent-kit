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

from api.chat import ChatController
from api.triage import TriageController
from app.config import Settings
from core_agents.chat.runner_config import build_chat_port
from core_agents.chat.service import AgentService
from core_agents.triage.runner_config import build_triage_port
from core_agents.triage.service import TriageService
from engine.ports import AgentPort, AgentWiring
from engine.runners.fake import FAKE_CHAT_OUTPUT, FAKE_TRIAGE_OUTPUT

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
    "triage": RateLimitConfig(max_requests=5, window_seconds=60.0),
}

AGENTS: tuple[AgentDefinition, ...] = (
    AgentDefinition(
        name="chat",
        engine="conversational",
        build_port=build_chat_port,
        build_service=AgentService,
        controller=ChatController,
        fake_output=FAKE_CHAT_OUTPUT,
        tags=("chat",),
    ),
    AgentDefinition(
        name="triage",
        engine="transactional",
        build_port=build_triage_port,
        build_service=TriageService,
        controller=TriageController,
        fake_output=FAKE_TRIAGE_OUTPUT,
        tags=("triage",),
    ),
)
