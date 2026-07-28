"""Dependency providers wiring app-state singletons into handlers."""

from litestar.datastructures import State

from adapters.chat.service import AgentService

AGENT_SERVICE_STATE_KEY = "agent_service"


def provide_agent_service(state: State) -> AgentService:
    return state[AGENT_SERVICE_STATE_KEY]
