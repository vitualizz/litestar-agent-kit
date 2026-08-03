"""Startup-guard tests for multi-worker deployments.

The conversational port declares `session_state_is_shared = False` (its
session db is process-local), so `WORKERS > 1` must refuse to start. The fake
adapter declares no session-state capability, so the offline path stays
multi-worker friendly. Real builders run offline here: they construct SDK
objects but never open a network connection.
"""

import pytest
from litestar.config.app import AppConfig
from litestar.exceptions import ImproperlyConfiguredException

from app.config import Settings
from app.plugin import AppPlugin


def _settings(*, workers: int, use_fake_llm: bool) -> Settings:
    return Settings(
        auth_enabled=False,
        api_key=None,
        use_fake_llm=use_fake_llm,
        openai_api_key=None if use_fake_llm else "sk-test",
        workers=workers,
        langfuse_public_key=None,
        langfuse_secret_key=None,
        langfuse_base_url=None,
    )


def test_multi_worker_with_process_local_session_state_fails_closed() -> None:
    plugin = AppPlugin(settings=_settings(workers=2, use_fake_llm=False))

    with pytest.raises(ImproperlyConfiguredException):
        plugin.on_app_init(AppConfig())


def test_single_worker_with_process_local_session_state_starts() -> None:
    plugin = AppPlugin(settings=_settings(workers=1, use_fake_llm=False))

    plugin.on_app_init(AppConfig())


def test_multi_worker_with_fake_ports_is_allowed() -> None:
    plugin = AppPlugin(settings=_settings(workers=2, use_fake_llm=True))

    plugin.on_app_init(AppConfig())
