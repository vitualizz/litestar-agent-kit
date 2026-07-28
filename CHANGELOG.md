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

### Added

- **`AgentEngine` (`domain.engine`)** — the generic, chat-free agent core. It runs any compiled LangGraph over a `Mapping`-shaped state, attaches tracing, and returns an `AgentResult` (`context_id`, `output`, `trace_id`). `AgentService` is now a thin chat wrapper over it, and other adapters can wrap it the same way.
- **Per-run trace `metadata`** on `AgentEngine.run` / `ObservabilityPort.start_trace`. The Langfuse adapter sanitizes it (redacts keys containing `password`/`secret`/`token`/`key`/`email`/`auth`, coerces non-JSON values to strings) and protects the reserved `langfuse_*` keys.
- **`InvalidAgentInputError`** — raised when `AgentEngine.run` receives a non-mapping input; mapped to HTTP 400 in the composition root.
