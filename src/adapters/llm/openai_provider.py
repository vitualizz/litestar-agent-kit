"""OpenAI-backed implementation of the LLM provider port."""

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from domain.errors import LLMConfigurationError

OPENAI_PROVIDER = "openai"


class OpenAIProvider:
    """Builds an OpenAI chat model. Fails closed when no API key is present."""

    def __init__(self, api_key: str | None, model: str) -> None:
        if not api_key:
            raise LLMConfigurationError(
                "OpenAI API key is missing. Set OPENAI_API_KEY or enable the fake "
                "provider with USE_FAKE_LLM=true for local runs."
            )
        self._api_key = api_key
        self._model = model

    def get_model(self) -> BaseChatModel:
        return init_chat_model(
            self._model,
            model_provider=OPENAI_PROVIDER,
            api_key=self._api_key,
        )
