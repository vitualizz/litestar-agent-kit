"""Route guards for the chat endpoint.

`api_key_guard` compares the caller's key against the configured one in constant
time so timing cannot leak how much of the key matched. When auth is disabled the
guard is a deliberate no-op, which keeps local development frictionless.

Settings are read off `app.state` rather than imported, so this adapter never
depends upward on the composition-root layer.
"""

import hmac

from litestar.connection import ASGIConnection
from litestar.exceptions import NotAuthorizedException
from litestar.handlers.base import BaseRouteHandler

SETTINGS_STATE_KEY = "settings"
API_KEY_HEADER = "X-API-Key"


def api_key_guard(connection: ASGIConnection, _handler: BaseRouteHandler) -> None:
    settings = getattr(connection.app.state, SETTINGS_STATE_KEY)
    if not settings.auth_enabled:
        return

    provided = connection.headers.get(API_KEY_HEADER)
    expected = settings.api_key
    if not provided or not expected:
        raise NotAuthorizedException(detail="A valid API key is required.")

    if not hmac.compare_digest(provided, expected):
        raise NotAuthorizedException(detail="A valid API key is required.")
