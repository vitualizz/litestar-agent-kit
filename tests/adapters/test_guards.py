"""Unit tests for the API-key guard using lightweight connection stubs."""

from types import SimpleNamespace

import pytest
from litestar.exceptions import NotAuthorizedException

from adapters.http.guards import API_KEY_HEADER, SETTINGS_STATE_KEY, api_key_guard

VALID_KEY = "correct-key"


def make_connection(headers: dict[str, str], settings: SimpleNamespace) -> SimpleNamespace:
    app = SimpleNamespace(state=SimpleNamespace(**{SETTINGS_STATE_KEY: settings}))
    return SimpleNamespace(app=app, headers=headers)


def make_settings(auth_enabled: bool, api_key: str | None) -> SimpleNamespace:
    return SimpleNamespace(auth_enabled=auth_enabled, api_key=api_key)


def test_valid_key_passes() -> None:
    connection = make_connection(
        headers={API_KEY_HEADER: VALID_KEY},
        settings=make_settings(auth_enabled=True, api_key=VALID_KEY),
    )

    api_key_guard(connection, None)  # no exception means allowed


def test_missing_key_is_rejected() -> None:
    connection = make_connection(
        headers={},
        settings=make_settings(auth_enabled=True, api_key=VALID_KEY),
    )

    with pytest.raises(NotAuthorizedException):
        api_key_guard(connection, None)


def test_wrong_key_is_rejected() -> None:
    connection = make_connection(
        headers={API_KEY_HEADER: "wrong-key"},
        settings=make_settings(auth_enabled=True, api_key=VALID_KEY),
    )

    with pytest.raises(NotAuthorizedException):
        api_key_guard(connection, None)


def test_no_op_when_auth_disabled() -> None:
    connection = make_connection(
        headers={},
        settings=make_settings(auth_enabled=False, api_key=None),
    )

    api_key_guard(connection, None)  # disabled auth never raises
