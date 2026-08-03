"""The single composition root.

`AppPlugin` builds every agent's port, runs startup guards, constructs each
agent's singleton service, and wires routes, guards, dependencies, and
shutdown into Litestar. Nothing else in the codebase constructs a port or
reads environment configuration — all coupling is assembled here and nowhere
else. Ordering matters: observability is constructed BEFORE any port builder
runs, because constructing `LangfuseObservability` installs the global tracer
provider that the engines' instrumentation resolves at build time.
"""

import logging
from collections.abc import Sequence

from litestar import Controller, Request, Response
from litestar.config.app import AppConfig
from litestar.exceptions import ImproperlyConfiguredException, ValidationException
from litestar.plugins import InitPluginProtocol

from api.dependencies import agent_service_state_key
from api.guards import SETTINGS_STATE_KEY
from api.health import HealthController
from api.rate_limit import SlidingWindowRateLimiter, rate_limiter_state_key
from app.agents import AGENTS, RATE_LIMITS, AgentDefinition, RateLimitConfig, resolve_model
from app.config import Settings
from engine.errors import InvalidAgentInputError, LLMConfigurationError, LLMUpstreamError
from engine.ports import AgentWiring, ObservabilityPort, SessionStateCapability
from engine.runners.fake import build_fake_port
from engine.tracing.langfuse_observability import LangfuseObservability
from engine.tracing.noop_observability import NoopObservability

logger = logging.getLogger(__name__)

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
        _guard_unique_agent_names(AGENTS)

        # Must precede every build_port call: Langfuse installs the global
        # tracer provider the engines' instrumentation binds to.
        observability = _select_observability(settings)

        # LOCAL to this call, not a module global: a module-level list would leak
        # registrations across app instances between tests. Dedupes by identity so
        # a route module shared by two AgentDefinitions is only ever registered once.
        registered: list[type[Controller]] = []

        def _register_controller(controller: type[Controller]) -> None:
            if any(existing is controller for existing in registered):
                return
            registered.append(controller)
            app_config.route_handlers.append(controller)

        for definition in AGENTS:
            model = resolve_model(definition, settings)
            wiring = AgentWiring(
                agent_name=definition.name,
                model=model,
                api_key=settings.openai_api_key,
                observability=observability,
                tags=definition.tags,
                session_max_entries=settings.session_max_entries,
            )
            port = (
                build_fake_port(wiring, fake_output=definition.fake_output)
                if settings.use_fake_llm
                else definition.build_port(wiring)
            )
            _guard_single_worker(settings, agent_name=definition.name, port=port)
            service = definition.build_service(port, namespace=definition.name)

            app_config.state[agent_service_state_key(definition.name)] = service
            rate_limit = _rate_limit_for(definition.name, settings)
            app_config.state[rate_limiter_state_key(definition.name)] = SlidingWindowRateLimiter(
                max_requests=rate_limit.max_requests,
                window_seconds=rate_limit.window_seconds,
            )
            _register_controller(definition.controller)
            logger.info(
                "Agent %r wired: engine=%s model=%s fake=%s",
                definition.name,
                definition.engine,
                model,
                settings.use_fake_llm,
            )

        # Registered independently of the AGENTS loop so it survives an empty or
        # entirely-failed registry.
        _register_controller(HealthController)

        app_config.state.update({SETTINGS_STATE_KEY: settings})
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


def _guard_unique_agent_names(definitions: Sequence[AgentDefinition]) -> None:
    names = [definition.name for definition in definitions]
    duplicates = {name for name in names if names.count(name) > 1}
    if duplicates:
        raise ImproperlyConfiguredException(
            f"Duplicate agent name(s) in AGENTS: {sorted(duplicates)}. "
            "Each AgentDefinition.name must be unique."
        )


def _rate_limit_for(name: str, settings: Settings) -> RateLimitConfig:
    return RATE_LIMITS.get(
        name,
        RateLimitConfig(
            max_requests=settings.rate_limit_max_requests,
            window_seconds=settings.rate_limit_window_seconds,
        ),
    )


def _guard_single_worker(settings: Settings, *, agent_name: str, port: object) -> None:
    if settings.workers <= 1:
        return
    if isinstance(port, SessionStateCapability) and port.session_state_is_shared is False:
        raise ImproperlyConfiguredException(
            f"WORKERS > 1 but agent {agent_name!r} keeps its session state in process "
            "memory, which would split a conversation across workers. Run a single "
            "worker or wire a shared session store."
        )


def _select_observability(settings: Settings) -> ObservabilityPort:
    if settings.langfuse_configured:
        return LangfuseObservability(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            base_url=settings.langfuse_base_url,
        )
    logger.warning(
        "Langfuse is not fully configured; tracing is disabled. Agents will work "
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
