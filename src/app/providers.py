"""LLM provider resolution: the registry of provider factories and the resolver
that turns an `AgentDefinition`'s `provider`/`model` into a live `LLMProviderPort`.
"""

from collections.abc import Callable

from litestar.exceptions import ImproperlyConfiguredException

from adapters.llm.fake_provider import FakeProvider
from adapters.llm.openai_provider import OpenAIProvider
from app.agents import AgentDefinition
from app.config import Settings
from domain.ports import LLMProviderPort

ProviderFactory = Callable[[Settings, str], LLMProviderPort]

PROVIDERS: dict[str, ProviderFactory] = {
    "openai": lambda settings, model: OpenAIProvider(api_key=settings.openai_api_key, model=model),
    # "anthropic": intentionally NOT registered. Adding a key here is the whole
    # integration point; until then an agent declaring provider="anthropic" fails
    # startup closed via the unknown-key path in ProviderResolver.resolve.
}


def resolve_model(definition: AgentDefinition, settings: Settings) -> str:
    """Single precedence point: per-agent definition.model wins, else settings.llm_model."""
    return definition.model or settings.llm_model


class ProviderResolver:
    """Resolves and memoizes provider instances for a single app startup."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._cache: dict[tuple[str, str], LLMProviderPort] = {}

    def resolve(self, *, agent_name: str, provider_key: str, model: str) -> LLMProviderPort:
        if provider_key not in PROVIDERS:
            raise ImproperlyConfiguredException(
                f"Agent {agent_name!r} declares unknown provider {provider_key!r}. "
                f"Known providers: {sorted(PROVIDERS)}."
            )

        if self._settings.use_fake_llm:
            return FakeProvider()

        cache_key = (provider_key, model)
        if cache_key not in self._cache:
            self._cache[cache_key] = PROVIDERS[provider_key](self._settings, model)
        return self._cache[cache_key]
