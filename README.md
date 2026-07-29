# Litestar + LangGraph + Langfuse Boilerplate

A batteries-included starting point for a traced LLM chat service, built with a
strict **hexagonal architecture**: [Litestar](https://litestar.dev) at the HTTP
edge, [LangGraph](https://langchain-ai.github.io/langgraph/) for the agent, and
[Langfuse](https://langfuse.com) for observability — each kept behind a port so
none of them leaks into the core.

It clones and runs with two commands (`docker compose up -d`, `uv run ...`), no
external accounts required. It is **not** production-hardened as shipped — see
[Security posture](#security-posture) before exposing it to anyone but yourself.

## Architecture

Three layers, one direction of dependency (`app > adapters > domain`):

- **`src/domain/`** — the core. Errors, models, ports (interfaces), and the
  generic `AgentEngine` — a chat-free orchestrator that runs any compiled
  LangGraph over a mapping-shaped state and returns a plain `AgentResult`. It
  imports only stdlib, `langgraph`, and `langchain_core`, and holds **zero**
  chat-specific types. It never imports Litestar or Langfuse — that rule is
  enforced by import-linter (`.importlinter`).
- **`src/adapters/`** — concrete implementations of the domain's ports: LLM
  providers (`openai`, `fake`), the in-memory checkpointer, the observability
  adapters (`langfuse`, `noop`), cross-cutting HTTP concerns in `http/`
  (guards, dependency factories, rate limiting), and one vertical slice per
  agent — `chat/` (schemas, graph, service, controller) and `summarize/`,
  built on top of `AgentEngine` as worked examples other agents can mirror.
- **`src/app/`** — the single composition root. `app/agents.py` declares the
  `AGENTS` registry (one `AgentDefinition` per agent) and per-agent
  `RATE_LIMITS` overrides; `app/providers.py` resolves each agent's LLM
  provider; `AppPlugin` reads settings, runs startup guards, and loops over
  `AGENTS` to build every adapter, compile each graph once, construct each
  singleton service, and wire routes/guards/dependencies into Litestar.
  Nothing else constructs adapters or reads the environment.

The one clever seam: observability metadata (and the Langfuse callback object)
travels through the domain as an opaque `TraceHandle`, so the graph can be traced
without the domain ever importing Langfuse.

## Project layout

```
.
├── compose.yaml            # Langfuse infra only (dev defaults) — see "Running Langfuse"
├── compose.prod.yaml       # skeleton overlay — see "Beyond local dev"
├── .env.example            # copy to .env; every value is a safe local placeholder
├── .importlinter           # hexagonal layering + domain-purity contracts
├── justfile                # uv run / docker compose / check task recipes
├── pyproject.toml          # pinned deps, ruff config, pytest config
├── .github/workflows/ci.yml
├── src/
│   ├── domain/              # framework-free core
│   ├── adapters/            # llm/, checkpoint/, tracing/, http/, chat/, summarize/
│   └── app/                 # composition root: config.py, agents.py, providers.py, plugin.py, asgi.py
└── tests/
    ├── domain/               # zero web server, zero Docker
    ├── adapters/
    └── http/                 # Litestar TestClient, fake LLM + noop tracer
```

## Prerequisites

- [`uv`](https://docs.astral.sh/uv/) for the Python app.
- **Docker** — for the Langfuse half **only**. The Python app itself is **NOT
  containerized**; `compose.yaml` runs Langfuse's infrastructure and
  nothing else.
- Optionally [`just`](https://github.com/casey/just) for the task recipes.

## Using this as a template

This repo is meant to be the starting point for *your* project, not something
you stay attached to. Don't `git clone` it the normal way — that keeps this
repo's full commit history and its `origin` remote pointed back here, which
you don't want.

**Option A — GitHub's "Use this template" button** (if enabled on this repo):
click it on the repo page, name your new repo, and GitHub hands you a fresh
repository with a single commit and zero shared history. This is the
cleanest path when it's available.

**Option B — shallow clone + reinit** (always works, no button required):

```bash
git clone --depth=1 https://github.com/vitualizz/litestar-agent-kit.git my-agent
cd my-agent
rm -rf .git
git init
git add -A
git commit -m "Initial commit from litestar-agent-kit"
```

`--depth=1` skips downloading this repo's history in the first place;
`rm -rf .git && git init` then detaches you from its remote entirely, so
`git push` never tries to send your project back here.

### Things to check before you start building

- **Rename the project.** `pyproject.toml`'s `[project].name`/`description`,
  and this README's title, still say "litestar-agent-kit" — update them so
  errors, lockfiles, and package metadata reflect your project, not this one.
- **Never reuse the committed secrets.** Every value in `.env.example` and the
  `${VAR:-default}` fallbacks in `compose.yaml` is a fixed, publicly-known
  placeholder — fine for `cp .env.example .env` on your laptop, not fine
  anywhere another person or process can reach. Generate real values before
  this leaves your machine (see [Beyond local dev](#beyond-local-dev)).
- **`compose.yaml`'s top-level `name:`** is what Docker uses to namespace
  containers/networks/volumes. If you keep more than one project cloned from
  this template running locally at once, give each a distinct name or they'll
  collide.
- **Decide what happens to `src/adapters/chat/`.** It's the worked example,
  not a required dependency — keep it if you're building a chat agent, or
  replace it with your own adapter following the same pattern (see
  [Building a non-chat agent](#building-a-non-chat-agent)).
- **Reset `CHANGELOG.md`.** It currently documents *this template's* breaking
  changes, not your project's history — clear it out and start your own.
- **Read [Security posture](#security-posture) before this leaves your
  laptop.** Nothing in this template is hardened for real traffic by default.

## Quickstart

```bash
# 1. Create your local config from the template.
cp .env.example .env

# 2. Bring up the Langfuse infrastructure stack.
docker compose up -d

# 3. Wait until every service reports healthy.
docker compose ps

# 4. Install the Python dependencies.
uv sync --extra dev

# 5. Run the app (NOT in Docker — it runs on the host).
uv run litestar --app app.asgi:app run
```

Then call the chat endpoint (the `X-API-Key` value is the `API_KEY` from `.env`):

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: local-dev-api-key-change-me" \
  -d '{"message": "Hello there"}'
```

The response carries `session_id`, `reply`, and `trace_id`.

The boilerplate also ships a second, non-conversational agent at `/summarize`:

```bash
curl -X POST http://127.0.0.1:8000/summarize \
  -H "Content-Type: application/json" \
  -H "X-API-Key: local-dev-api-key-change-me" \
  -d '{"document": "A long document to summarize..."}'
```

The response carries `document_id`, `summary`, and `trace_id`.

## Configuration

Every variable below has a working local-dev default in `.env.example` — you
don't need to change anything to run the quickstart above.

**Application** (`src/app/config.py`, read from `.env`):

| Variable | Default | Purpose |
|---|---|---|
| `AUTH_ENABLED` | `true` | Requires `X-API-Key` on every agent endpoint when true. Refuses to start if true with no `API_KEY` set. |
| `API_KEY` | — | The shared key clients must send. |
| `LLM_MODEL` | `gpt-4o-mini` | Global fallback model, used by any agent whose `AgentDefinition.model` is unset. Provider selection is per agent — see [Swapping the LLM provider](#swapping-the-llm-provider). |
| `OPENAI_API_KEY` | — | Required unless `USE_FAKE_LLM=true`. |
| `USE_FAKE_LLM` | `false` | Runs the deterministic offline provider for every agent — no credentials, no network. |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` / `LANGFUSE_BASE_URL` | — | Tracing client config. Missing/unreachable → falls back to a no-op tracer, every agent keeps working. |
| `RATE_LIMIT_MAX_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | `30` / `60` | In-memory, per-client-IP sliding window, the default for any agent with no entry in `RATE_LIMITS` (`src/app/agents.py`) — currently only `/chat` uses the default; `/summarize` overrides it to a tighter limit. See [Security posture](#security-posture) for the limiter's limits. |
| `WORKERS` | `1` | Refuses to start with `>1` unless the checkpointer is persistent (the shipped one isn't). |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Where the app itself listens. |

**Langfuse infrastructure** (`compose.yaml`, read from `.env`): database/cache/object-storage
credentials for the self-hosted stack, plus `LANGFUSE_INIT_*` — headless bootstrap
variables that auto-create an org, project, admin user, and matching API keypair
on first `docker compose up`, so there's no manual sign-up step. Full list and
defaults are in `.env.example`.

## Viewing traces

Open <http://localhost:3000> and sign in with the placeholder credentials from
`.env.example` (`LANGFUSE_INIT_USER_EMAIL` / `LANGFUSE_INIT_USER_PASSWORD`). Your
chat calls appear under the bootstrapped project. If Langfuse is not configured,
the app falls back to a no-op tracer and chat keeps working — `trace_id` is then
an empty string.

## Swapping the LLM provider

Providers implement `LLMProviderPort` (see `src/domain/ports.py`) and live in
`src/adapters/llm/`. To add one, write a class with `get_model()` returning a
`BaseChatModel`, then register a factory for it under a new key in `PROVIDERS`
(`src/app/providers.py`). Each agent then selects its provider independently
via the `provider` field on its `AgentDefinition` (`src/app/agents.py`) — an
agent declaring a `provider` key not present in `PROVIDERS` fails startup
closed with a clear error naming the agent, the bad key, and the known keys.
Set `USE_FAKE_LLM=true` to run the deterministic offline provider for every
agent, with no credentials.

## Building a non-chat agent

The core is generic: `AgentService` is just the chat-shaped wrapper the
boilerplate ships. Underneath sits `AgentEngine` (`src/domain/engine.py`), which
runs *any* compiled LangGraph over a mapping-shaped state and returns an
`AgentResult` (`context_id`, `output`, `trace_id`). Use this decision tree to
pick your layer:

- **Q1 — Is your agent a conversational chatbot (message in, reply out, turn
  history)?** **Yes →** use `AgentService` (the chat wrapper) as-is. **No →** Q2.
- **Q2 — Is your input structured, non-chat data (documents, records, tool
  params)?** **Yes →** use `AgentEngine` directly with `input={...}` shaped to
  your graph's state.
- **Q3 — Do you need conversation-shaped state (accumulating messages, thread
  persistence)?** **Yes →** run `AgentEngine` with a `context_id` as the thread
  key and `add_messages` in your state; wire a checkpointer. **No →** run
  single-shot with no checkpointer.
- **Q4 — Do you need per-call trace metadata (doc id, tenant)?** **Yes →** pass
  `metadata={...}` to `engine.run` — it merges into the trace; reserved
  `langfuse_*` keys are protected and sensitive-looking keys are redacted.
  Per-engine tags go in the `AgentEngine.for_agent(tags=...)` classmethod —
  it is the only supported construction path outside `domain/engine.py`.

| | **AgentService** (chat) | **AgentEngine** (generic) |
|---|---|---|
| Input | `message: str` | raw graph state `dict` |
| Output | `reply: str` via `_extract_reply` | raw graph state `dict` (`result.output`) |
| Tags | fixed `"chat"` | your `tags=(...)` |
| Persistence | thread by `session_id`/`context_id` | your `context_id` + your checkpointer |
| Errors | chat reply extraction on top | `DomainError` passthrough |
| `trace_id` under noop | `""` | `""` |

The chat adapter (`src/adapters/chat/`) is the reference wiring. A non-chat
agent — say, a document summarizer — wraps `AgentEngine` the same way. The
boilerplate ships exactly this as `src/adapters/summarize/` (`POST
/summarize`), registered in `AGENTS` (`src/app/agents.py`) alongside chat:

```python
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from domain.engine import AgentEngine


class SummarizeState(TypedDict):
    document: str
    summary: str


def build_summarize_graph(model, checkpointer) -> CompiledStateGraph:
    def summarize(state: SummarizeState) -> dict:
        result = model.invoke(f"Summarize:\n\n{state['document']}")
        return {"summary": result.content}

    builder = StateGraph(SummarizeState)
    builder.add_node("summarize", summarize)
    builder.add_edge(START, "summarize")
    builder.add_edge("summarize", END)
    return builder.compile(checkpointer=checkpointer)


async def summarize_document(engine: AgentEngine, doc_id: str, text: str) -> str:
    result = await engine.run(
        input={"document": text},
        context_id=doc_id,
        metadata={"doc_id": doc_id, "kind": "summary"},
    )
    return result.output["summary"]
```

## Running tests and checks

```bash
just check   # import-linter + ruff + pytest
just test    # pytest only
```

The test suite runs entirely on the fake provider and no-op tracer — **no web
server, no Docker, no credentials**. CI (`.github/workflows/ci.yml`) runs the
same gates and never starts the Langfuse stack.

## Security posture

This boilerplate went through a full STRIDE + OWASP Top 10 review. Read it as:
**safe to clone and run locally as-is; not safe to expose or fork into a real
product without closing the gaps below.**

Five findings are flagged **must-fix before anything beyond local dev**:

| Finding | Gap | Where |
|---|---|---|
| Cross-session IDOR | A client-supplied `session_id` has no ownership check — any holder of the shared API key can read or continue anyone else's conversation. | `src/adapters/chat/controller.py`, `src/adapters/chat/service.py` |
| Placeholder secrets | `compose.yaml` ships fixed dev secrets (including an all-zeros Langfuse `ENCRYPTION_KEY`) with silent fallback, and no TLS anywhere. | `compose.yaml` |
| Rate limiter is weak | Per-process, per-IP only, unbounded memory growth, and every allowed request is a billed LLM call — a distributed source set defeats it and inflates your bill. | `src/adapters/http/rate_limit.py` |
| `langfuse-web` publicly bound | Published on `0.0.0.0:3000` by default; combined with placeholder admin creds, anyone who can reach the port can log in. | `compose.yaml` |
| Single shared API key | The entire auth model is one static key: no per-caller identity, no rotation, no revocation. | `src/adapters/http/guards.py`, `src/app/config.py` |

`compose.prod.yaml` (see below) closes part of the secrets gap. The rest — rate
limiting design, per-caller auth, TLS — are architectural changes, not config
flags; treat this list as a checklist before this code handles real traffic or
real users.

Lower-severity items (dependency/CVE scanning in CI, near-total absence of
security event logging, mutable-tag GitHub Actions) are documented but not
blocking for local use.

## Beyond local dev

`compose.yaml` is a dev-only base — placeholder secrets, no TLS, published on
every network interface. `compose.prod.yaml` is a **skeleton** overlay that
turns those placeholders into required values you must set yourself, using a
**separate** env file (never your dev `.env` — see the file's own header for why):

```bash
docker compose --env-file .env.production -f compose.yaml -f compose.prod.yaml up -d
```

It's a starting point, not a finished production config — it does not add TLS
termination or change the app's own auth model. Put a reverse proxy in front of
`langfuse-web` and work through the [Security posture](#security-posture) list
before this serves anyone but you.
