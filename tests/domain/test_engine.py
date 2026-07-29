"""Unit tests for AgentEngine — generic, chat-free, with a stub graph."""

from typing import Any

import pytest

from adapters.tracing.noop_observability import NoopObservability
from domain.engine import AgentEngine
from domain.errors import InvalidAgentInputError


class StubGraph:
    """Minimal CompiledStateGraph stand-in: records the call, returns fixed output."""

    def __init__(self, output: dict[str, Any]) -> None:
        self._output = output
        self.last_input: Any = None
        self.last_config: dict[str, Any] | None = None

    async def ainvoke(self, input: Any, config: dict[str, Any]) -> dict[str, Any]:
        self.last_input = input
        self.last_config = config
        return self._output


TEST_NAMESPACE = "test-agent"


def build_engine(
    output: dict[str, Any] | None = None, *, context_namespace: str = TEST_NAMESPACE
) -> tuple[AgentEngine, StubGraph]:
    graph = StubGraph(output or {"result": "ok"})
    engine = AgentEngine(
        graph=graph, observability=NoopObservability(), context_namespace=context_namespace
    )
    return engine, graph


async def test_run_returns_result_with_graph_output() -> None:
    engine, _ = build_engine({"result": "ok"})

    result = await engine.run(input={"some": "mapping"}, context_id="ctx-1")

    assert result.output == {"result": "ok"}
    assert result.context_id == "ctx-1"
    assert result.trace_id == ""


async def test_run_generates_context_id_when_absent() -> None:
    engine, _ = build_engine()

    result = await engine.run(input={"some": "mapping"})

    assert result.context_id
    assert result.context_id != ""


async def test_run_threads_context_id_into_graph_config() -> None:
    engine, graph = build_engine()

    await engine.run(input={"some": "mapping"}, context_id="ctx-42")

    assert graph.last_config["configurable"]["thread_id"] == "test-agent:ctx-42"


async def test_run_rejects_non_mapping_input() -> None:
    engine, _ = build_engine()

    with pytest.raises(InvalidAgentInputError):
        await engine.run(input="not a mapping")
