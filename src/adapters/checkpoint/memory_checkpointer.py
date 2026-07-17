"""In-process checkpointer adapter.

State lives in memory only, so it is per-process and lost on restart. This is why
`is_persistent` is `False`: the startup guard uses that flag to refuse a
multi-worker deployment that would otherwise split a session across processes.
"""

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver


class MemoryCheckpointer:
    """Supplies an in-memory checkpoint saver."""

    def __init__(self) -> None:
        self._saver = InMemorySaver()

    def get_checkpointer(self) -> BaseCheckpointSaver:
        return self._saver

    @property
    def is_persistent(self) -> bool:
        return False
