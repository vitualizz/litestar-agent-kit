"""Engine error hierarchy.

These are the only exception types the engine core raises. Callers in `api`
translate them into transport-specific responses (for example HTTP status
codes) at the edge of the system, so `engine` never needs to know about any
framework.
"""


class DomainError(Exception):
    """Base type for every error originating inside the engine core."""


class LLMConfigurationError(DomainError):
    """The language-model provider is misconfigured and cannot be used.

    Raised at construction time so a misconfigured deployment fails to start
    rather than failing later on the first request. Maps to HTTP 503.
    """


class LLMUpstreamError(DomainError):
    """The language-model provider failed while handling a request.

    Wraps network or provider-side failures so raw client exceptions never
    leak past the engine boundary. Maps to HTTP 502.
    """


class InvalidAgentInputError(DomainError):
    """The input handed to the agent engine is not a valid graph state.

    Raised before any provider call when the caller passes a value the graph
    cannot run on (for example, a non-mapping state). Maps to HTTP 400.
    """
