"""The conversation graph for the chat adapter.

A minimal single-node LangGraph state machine: it feeds the running message
history to the model and appends the model's reply. Persistence and the model
itself are injected, so this module stays independent of any provider or store.
"""

from typing import Annotated, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph

AGENT_NODE = "agent"


class ChatState(TypedDict):
    """Graph state: the accumulating conversation transcript."""

    messages: Annotated[list[BaseMessage], add_messages]


def build_chat_graph(
    model: BaseChatModel,
    checkpointer: BaseCheckpointSaver,
) -> CompiledStateGraph:
    """Compile the single-node chat graph around an injected model and store."""

    def call_agent(state: ChatState) -> dict[str, list[BaseMessage]]:
        response = model.invoke(state["messages"])
        return {"messages": [response]}

    builder = StateGraph(ChatState)
    builder.add_node(AGENT_NODE, call_agent)
    builder.add_edge(START, AGENT_NODE)
    builder.add_edge(AGENT_NODE, END)
    return builder.compile(checkpointer=checkpointer)
