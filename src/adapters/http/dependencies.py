"""Dependency providers wiring app-state singletons into handlers."""

from collections.abc import Callable
from typing import Any

from litestar.datastructures import State

AGENT_SERVICE_STATE_KEY_PREFIX = "agent_service:"


def agent_service_state_key(name: str) -> str:
    return f"{AGENT_SERVICE_STATE_KEY_PREFIX}{name}"


def make_agent_service_provider(name: str) -> Callable[[State], Any]:
    state_key = agent_service_state_key(name)

    def provide_agent_service(state: State) -> Any:
        return state[state_key]

    return provide_agent_service
