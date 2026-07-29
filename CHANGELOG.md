# Changelog

## [Unreleased]

### Breaking Changes

- **`ObservabilityPort.start_trace` and `TraceHandle` renamed `session_id` to `context_id`, added a `metadata` parameter.** If you wrote a custom `ObservabilityPort` adapter, update it:

  ```python
  # Before
  def start_trace(self, *, session_id: str, user_id=None, tags=()) -> TraceHandle:
      return TraceHandle(session_id=session_id, user_id=user_id, tags=tuple(tags), raw=None)

  # After
  def start_trace(self, *, context_id: str, user_id=None, tags=(), metadata=_NO_METADATA) -> TraceHandle:
      return TraceHandle(context_id=context_id, user_id=user_id, tags=tuple(tags), metadata=metadata, raw=None)
  ```

- **`AgentService`, `build_chat_graph`, and `ChatResult` moved from `domain.service`/`domain.graph` to `adapters.chat.service`/`adapters.chat.graph`.** `domain/` now hosts only the generic `AgentEngine`. Update your imports:

  ```python
  # Before
  from domain.service import AgentService
  from domain.graph import build_chat_graph

  # After
  from adapters.chat.service import AgentService
  from adapters.chat.graph import build_chat_graph
  ```

- **HTTP controllers and schemas moved into the chat slice.** `adapters.http.controllers` -> `adapters.chat.controller`, `adapters.http.schemas` -> `adapters.chat.schemas`. `adapters/http/` now holds only cross-cutting HTTP concerns (guards, dependency factories, rate limiting).

  ```python
  # Before
  from adapters.http.controllers import ChatController
  from adapters.http.schemas import ChatRequest, ChatResponse

  # After
  from adapters.chat.controller import ChatController
  from adapters.chat.schemas import ChatRequest, ChatResponse
  ```

- **`LLM_PROVIDER` / `Settings.llm_provider` removed.** Provider selection is per agent, via the `provider` field of each `AgentDefinition` in `src/app/agents.py` (a key into `PROVIDERS`). `LLM_MODEL` remains the global fallback for agents that declare no `model`.
- **`AgentEngine.__init__` now requires `context_namespace: str` (no default).** Construct instances via `AgentEngine.for_agent(name=..., graph=..., observability=..., tags=...)` instead of calling `AgentEngine(...)` directly — that classmethod is now the only supported construction path outside `domain/engine.py`. Checkpoint thread ids are now namespaced as `"{agent_name}:{context_id}"` instead of the bare `context_id`. The in-memory checkpointer means there is no data to migrate, but any external thread id you tracked (logs, dashboards) will look different after upgrading.

  ```python
  # Before
  engine = AgentEngine(graph=graph, observability=observability, tags=("chat",))

  # After
  engine = AgentEngine.for_agent(name="chat", graph=graph, observability=observability, tags=("chat",))
  ```

### Added

- **`AgentEngine` (`domain.engine`)** — the generic, chat-free agent core. It runs any compiled LangGraph over a `Mapping`-shaped state, attaches tracing, and returns an `AgentResult` (`context_id`, `output`, `trace_id`). `AgentService` is now a thin chat wrapper over it, and other adapters can wrap it the same way.
- **Per-run trace `metadata`** on `AgentEngine.run` / `ObservabilityPort.start_trace`. The Langfuse adapter sanitizes it (redacts keys containing `password`/`secret`/`token`/`key`/`email`/`auth`, coerces non-JSON values to strings) and protects the reserved `langfuse_*` keys.
- **`InvalidAgentInputError`** — raised when `AgentEngine.run` receives a non-mapping input; mapped to HTTP 400 in the composition root.
- **`AGENTS` registry (`src/app/agents.py`)** — one `AgentDefinition` (graph builder, service constructor, controller, provider, model, tags) per agent. The composition root (`src/app/plugin.py`) loops over it to wire every agent identically; adding an agent means adding an entry here.
- **`POST /summarize`** — a second, non-conversational agent (`src/adapters/summarize/`) mirroring the chat slice, demonstrating `AgentEngine` outside a chat shape. Request: `{document, document_id?}`; response: `{document_id, summary, trace_id}`.
- **Per-agent rate limits (`RATE_LIMITS` in `src/app/agents.py`)** — an agent with no entry falls back to `RATE_LIMIT_MAX_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS`; `/summarize` ships a tighter override.
