"""HTTP tests proving `/health` survives an empty or failed agent registry.

Monkeypatches `app.plugin.AGENTS`, NOT `app.agents.AGENTS`: `app/plugin.py`
binds the name at import time via `from app.agents import AGENTS`, so
patching the source module would not affect the name `plugin.py` already
holds.
"""

import pytest
from litestar import Litestar
from litestar.testing import TestClient

from app.config import Settings
from app.plugin import AppPlugin

HEALTH_PATH = "/health"
CHAT_PATH = "/chat"

HTTP_OK = 200
HTTP_NOT_FOUND = 404


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        auth_enabled=True,
        api_key="test-secret-key",
        use_fake_llm=True,
        langfuse_public_key=None,
        langfuse_secret_key=None,
        langfuse_base_url=None,
    )


def test_health_returns_ok_with_the_full_registry(test_settings: Settings) -> None:
    app = Litestar(plugins=[AppPlugin(settings=test_settings)])

    with TestClient(app=app) as client:
        response = client.get(HEALTH_PATH)

    assert response.status_code == HTTP_OK
    assert response.json() == {"status": "ok"}


def test_health_survives_an_empty_agent_registry(
    monkeypatch: pytest.MonkeyPatch, test_settings: Settings
) -> None:
    import app.plugin

    monkeypatch.setattr(app.plugin, "AGENTS", ())

    app_instance = Litestar(plugins=[AppPlugin(settings=test_settings)])

    with TestClient(app=app_instance) as client:
        health_response = client.get(HEALTH_PATH)
        chat_response = client.get(CHAT_PATH)

    assert health_response.status_code == HTTP_OK
    assert health_response.json() == {"status": "ok"}
    assert chat_response.status_code == HTTP_NOT_FOUND
