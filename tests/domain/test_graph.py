"""Unit tests for the chat graph — no web server, no Docker."""

from langchain_core.messages import HumanMessage

from adapters.checkpoint.memory_checkpointer import MemoryCheckpointer
from adapters.llm.fake_provider import CANNED_REPLY, FakeProvider


async def test_graph_appends_model_reply() -> None:
    graph = build_graph()

    config = {"configurable": {"thread_id": "session-1"}}
    state = await graph.ainvoke({"messages": [HumanMessage(content="hello")]}, config=config)

    assert state["messages"][-1].content == CANNED_REPLY


async def test_graph_persists_history_across_turns() -> None:
    graph = build_graph()
    config = {"configurable": {"thread_id": "session-1"}}

    await graph.ainvoke({"messages": [HumanMessage(content="first")]}, config=config)
    state = await graph.ainvoke({"messages": [HumanMessage(content="second")]}, config=config)

    human_messages = [m for m in state["messages"] if isinstance(m, HumanMessage)]
    assert len(human_messages) == 2


def build_graph():
    from adapters.chat.graph import build_chat_graph

    provider = FakeProvider()
    checkpointer = MemoryCheckpointer()
    return build_chat_graph(provider.get_model(), checkpointer.get_checkpointer())
