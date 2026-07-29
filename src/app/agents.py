"""The agent registry: the single place new agents are declared.

`AgentDefinition` is data — the graph builder, service constructor, controller,
and provider/model choice for one agent. `AGENTS` is the tuple the composition
root iterates to wire every agent identically. Adding an agent means adding an
entry here, not editing `plugin.py`.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, NamedTuple

from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph.state import CompiledStateGraph
from litestar import Controller
from litestar.exceptions import ImproperlyConfiguredException

from adapters.chat.controller import ChatController
from adapters.chat.graph import build_chat_graph
from adapters.chat.service import AgentService
from adapters.summarize.controller import SummarizeController
from adapters.summarize.graph import build_summarize_graph
from adapters.summarize.service import SummarizeService


@dataclass(frozen=True)
class AgentDefinition:
    """One agent's wiring: graph, service, controller, and provider choice."""

    name: str
    build_graph: Callable[[BaseChatModel, BaseCheckpointSaver], CompiledStateGraph]
    build_service: Callable[..., Any]
    controller: type[Controller]
    provider: str = "openai"
    model: str | None = None
    tags: tuple[str, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ImproperlyConfiguredException("AgentDefinition.name must be non-empty.")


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
        build_graph=build_chat_graph,
        build_service=AgentService,
        controller=ChatController,
        tags=("chat",),
    ),
    AgentDefinition(
        name="summarize",
        build_graph=build_summarize_graph,
        build_service=SummarizeService,
        controller=SummarizeController,
        tags=("summarize",),
    ),
)
