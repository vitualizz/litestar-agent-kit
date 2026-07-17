"""Domain error hierarchy.

These are the only exception types the domain layer raises. Adapters translate
them into transport-specific responses (for example HTTP status codes) at the
edge of the system, so the domain never needs to know about any framework.
"""


class DomainError(Exception):
    """Base type for every error originating inside the domain."""


class LLMConfigurationError(DomainError):
    """The language-model provider is misconfigured and cannot be used.

    Raised at construction time so a misconfigured deployment fails to start
    rather than failing later on the first request. Maps to HTTP 503.
    """


class LLMUpstreamError(DomainError):
    """The language-model provider failed while handling a request.

    Wraps network or provider-side failures so raw client exceptions never
    leak past the domain boundary. Maps to HTTP 502.
    """
