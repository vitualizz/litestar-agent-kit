"""Unit tests for the agent registry's fail-closed startup guards."""

import pytest
from litestar import Controller
from litestar.exceptions import ImproperlyConfiguredException

from app.agents import AgentDefinition
from app.config import Settings
from app.plugin import _guard_unique_agent_names
from app.providers import ProviderResolver


class DummyController(Controller):
    path = "/"


def _dummy_definition(name: str, *, provider: str = "openai") -> AgentDefinition:
    return AgentDefinition(
        name=name,
        build_graph=lambda model, checkpointer: None,
        build_service=lambda **kwargs: None,
        controller=DummyController,
        provider=provider,
    )


def test_duplicate_agent_names_fail_closed() -> None:
    definitions = (_dummy_definition("dup"), _dummy_definition("dup"))

    with pytest.raises(ImproperlyConfiguredException):
        _guard_unique_agent_names(definitions)


def test_unknown_provider_fails_closed() -> None:
    settings = Settings(
        auth_enabled=False,
        api_key=None,
        use_fake_llm=True,
        langfuse_public_key=None,
        langfuse_secret_key=None,
        langfuse_base_url=None,
    )
    resolver = ProviderResolver(settings)

    with pytest.raises(ImproperlyConfiguredException) as exc_info:
        resolver.resolve(
            agent_name="bad-agent", provider_key="not-a-real-provider", model="whatever"
        )

    assert "bad-agent" in str(exc_info.value)
    assert "not-a-real-provider" in str(exc_info.value)
