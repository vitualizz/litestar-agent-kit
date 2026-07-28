"""The single composition root.

`AppPlugin` builds every adapter, runs startup guards, compiles the graph once,
constructs the singleton service, and wires routes, guards, dependencies, and
shutdown into Litestar. Nothing else in the codebase constructs adapters or reads
environment configuration — all coupling is assembled here and nowhere else.
"""

import logging

from litestar import Request, Response
from litestar.config.app import AppConfig
from litestar.exceptions import ImproperlyConfiguredException, ValidationException
from litestar.plugins import InitPluginProtocol

from adapters.chat.graph import build_chat_graph
from adapters.chat.service import AgentService
from adapters.checkpoint.memory_checkpointer import MemoryCheckpointer
from adapters.http.controllers import ChatController
from adapters.http.guards import SETTINGS_STATE_KEY
from adapters.http.rate_limit import RATE_LIMITER_STATE_KEY, SlidingWindowRateLimiter
from adapters.llm.fake_provider import FakeProvider
from adapters.llm.openai_provider import OpenAIProvider
from adapters.tracing.langfuse_observability import LangfuseObservability
from adapters.tracing.noop_observability import NoopObservability
from app.config import Settings
from domain.errors import InvalidAgentInputError, LLMConfigurationError, LLMUpstreamError
from domain.ports import CheckpointerPort, LLMProviderPort, ObservabilityPort

logger = logging.getLogger(__name__)

AGENT_SERVICE_STATE_KEY = "agent_service"

HTTP_SERVICE_UNAVAILABLE = 503
HTTP_BAD_GATEWAY = 502
HTTP_UNPROCESSABLE_ENTITY = 422
HTTP_BAD_REQUEST = 400


class AppPlugin(InitPluginProtocol):
    """Assembles the whole application graph at startup."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings

    def on_app_init(self, app_config: AppConfig) -> AppConfig:
        settings = self._settings or Settings()

        _guard_auth_config(settings)
        provider = _build_llm_provider(settings)
        checkpointer = MemoryCheckpointer()
        _guard_single_worker(settings, checkpointer)

        observability = _select_observability(settings)

        graph = build_chat_graph(provider.get_model(), checkpointer.get_checkpointer())
        service = AgentService(graph=graph, observability=observability)

        rate_limiter = SlidingWindowRateLimiter(
            max_requests=settings.rate_limit_max_requests,
            window_seconds=settings.rate_limit_window_seconds,
        )

        app_config.state.update(
            {
                SETTINGS_STATE_KEY: settings,
                RATE_LIMITER_STATE_KEY: rate_limiter,
                AGENT_SERVICE_STATE_KEY: service,
            }
        )
        app_config.route_handlers.append(ChatController)
        app_config.exception_handlers.update(
            {
                ValidationException: _handle_validation_error,
                LLMConfigurationError: _handle_llm_configuration_error,
                LLMUpstreamError: _handle_llm_upstream_error,
                InvalidAgentInputError: _handle_invalid_agent_input_error,
            }
        )
        app_config.on_shutdown.append(_make_flush_hook(observability))
        return app_config


def _guard_auth_config(settings: Settings) -> None:
    if settings.auth_enabled and not settings.api_key:
        raise ImproperlyConfiguredException(
            "Authentication is enabled but API_KEY is not set. Set API_KEY or set "
            "AUTH_ENABLED=false for an unauthenticated local run."
        )


def _build_llm_provider(settings: Settings) -> LLMProviderPort:
    if settings.use_fake_llm:
        return FakeProvider()
    # A misconfigured provider raises LLMConfigurationError here, failing startup
    # closed rather than surfacing the fault on the first live request.
    return OpenAIProvider(api_key=settings.openai_api_key, model=settings.llm_model)


def _guard_single_worker(settings: Settings, checkpointer: CheckpointerPort) -> None:
    if settings.workers > 1 and not checkpointer.is_persistent:
        raise ImproperlyConfiguredException(
            "WORKERS > 1 requires a persistent checkpointer, but the in-memory "
            "checkpointer is per-process. Run a single worker or wire a shared store."
        )


def _select_observability(settings: Settings) -> ObservabilityPort:
    if settings.langfuse_configured:
        return LangfuseObservability(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            base_url=settings.langfuse_base_url,
        )
    logger.warning(
        "Langfuse is not fully configured; tracing is disabled. Chat will work "
        "without observability. Set LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, and "
        "LANGFUSE_BASE_URL to enable it."
    )
    return NoopObservability()


def _make_flush_hook(observability: ObservabilityPort):
    async def _flush(app) -> None:
        observability.flush()

    return _flush


def _handle_validation_error(_request: Request, exc: ValidationException) -> Response:
    return Response(
        content={"error": "validation", "detail": exc.detail},
        status_code=HTTP_UNPROCESSABLE_ENTITY,
    )


def _handle_llm_configuration_error(_request: Request, exc: LLMConfigurationError) -> Response:
    return Response(
        content={"error": "llm_configuration", "detail": str(exc)},
        status_code=HTTP_SERVICE_UNAVAILABLE,
    )


def _handle_llm_upstream_error(_request: Request, exc: LLMUpstreamError) -> Response:
    return Response(
        content={"error": "llm_upstream", "detail": str(exc)},
        status_code=HTTP_BAD_GATEWAY,
    )


def _handle_invalid_agent_input_error(_request: Request, exc: InvalidAgentInputError) -> Response:
    return Response(
        content={"error": "invalid_agent_input", "detail": str(exc)},
        status_code=HTTP_BAD_REQUEST,
    )
