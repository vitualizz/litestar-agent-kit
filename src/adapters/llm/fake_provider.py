"""Deterministic in-memory LLM provider for tests and offline local runs.

Produces a fixed reply with zero network access, so the graph and service can be
exercised without credentials or a live provider.
"""

from langchain_core.language_models import BaseChatModel
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

CANNED_REPLY = "This is a canned reply from the fake language model provider."


class FakeProvider:
    """Returns a canned, deterministic model. Never touches the network."""

    def __init__(self, reply: str = CANNED_REPLY) -> None:
        self._reply = reply

    def get_model(self) -> BaseChatModel:
        return FakeMessagesListChatModel(responses=[AIMessage(content=self._reply)])
