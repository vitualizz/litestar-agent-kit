"""Unit tests for the agent registry's fail-closed startup guards."""

import pytest
from litestar import Controller
from litestar.exceptions import ImproperlyConfiguredException

from adapters.agents.conversational.agno_agent import build_conversational_port
from adapters.agents.transactional.pydantic_ai_agent import build_transactional_port
from app.agents import AGENTS, AgentDefinition, resolve_model
from app.config import Settings
from app.plugin import _guard_unique_agent_names


class DummyController(Controller):
    path = "/"


def _dummy_definition(name: str, *, engine: str = "conversational") -> AgentDefinition:
    return AgentDefinition(
        name=name,
        engine=engine,
        build_port=lambda wiring: None,  # type: ignore[arg-type,return-value]
        build_service=lambda *args, **kwargs: None,
        controller=DummyController,
        fake_output={"reply": "canned"},
    )


def test_duplicate_agent_names_fail_closed() -> None:
    definitions = (_dummy_definition("dup"), _dummy_definition("dup"))

    with pytest.raises(ImproperlyConfiguredException):
        _guard_unique_agent_names(definitions)


def test_unknown_engine_fails_closed() -> None:
    with pytest.raises(ImproperlyConfiguredException) as exc_info:
        _dummy_definition("bad-agent", engine="not-a-real-engine")

    assert "bad-agent" in str(exc_info.value)
    assert "not-a-real-engine" in str(exc_info.value)


def test_agent_name_with_namespace_separator_fails_closed() -> None:
    with pytest.raises(ImproperlyConfiguredException):
        _dummy_definition("bad:name")


def test_registry_binds_each_engine_to_its_builder() -> None:
    by_name = {definition.name: definition for definition in AGENTS}

    assert by_name["chat"].engine == "conversational"
    assert by_name["chat"].build_port is build_conversational_port
    assert by_name["summarize"].engine == "transactional"
    assert by_name["summarize"].build_port is build_transactional_port


def test_resolve_model_prefers_per_agent_model() -> None:
    settings = Settings(
        auth_enabled=False,
        api_key=None,
        llm_model="global-model",
        use_fake_llm=True,
        langfuse_public_key=None,
        langfuse_secret_key=None,
        langfuse_base_url=None,
    )
    without_model = _dummy_definition("plain")

    assert resolve_model(without_model, settings) == "global-model"
