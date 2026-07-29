"""The summarization graph for the summarize adapter.

A minimal single-node LangGraph state machine: it feeds the document to the model
and stores the model's summary. Persistence and the model itself are injected, so
this module stays independent of any provider or store.
"""

from typing import TypedDict

from langchain_core.language_models import BaseChatModel
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

SUMMARIZE_NODE = "summarize"


class SummarizeState(TypedDict):
    """Graph state: the input document and its produced summary."""

    document: str
    summary: str


def build_summarize_graph(
    model: BaseChatModel,
    checkpointer: BaseCheckpointSaver,
) -> CompiledStateGraph:
    """Compile the single-node summarize graph around an injected model and store."""

    def summarize(state: SummarizeState) -> dict[str, str]:
        response = model.invoke(f"Summarize:\n\n{state['document']}")
        content = response.content
        return {"summary": content if isinstance(content, str) else str(content)}

    builder = StateGraph(SummarizeState)
    builder.add_node(SUMMARIZE_NODE, summarize)
    builder.add_edge(START, SUMMARIZE_NODE)
    builder.add_edge(SUMMARIZE_NODE, END)
    return builder.compile(checkpointer=checkpointer)
