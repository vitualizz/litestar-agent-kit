# litestar-agent-kit

A batteries-included starting point for traced LLM agent services, built with a
strict **hexagonal architecture**: [Litestar](https://litestar.dev) at the HTTP
edge, two interchangeable agent engines behind one port —
[Pydantic AI](https://ai.pydantic.dev) for transactional (single-shot) agents
and [Agno](https://docs.agno.com) for conversational (multi-turn) agents — and
[Langfuse](https://langfuse.com) for observability. Each is kept behind a port
so none of them leaks into the core.

It clones and runs with two commands (`docker compose up -d`, `uv run ...`), no
external accounts required. It is **not** production-hardened as shipped — see
[Security posture](#security-posture) before exposing it to anyone but yourself.

## Architecture

Three layers, one direction of dependency (`app > adapters > domain`):

- **`src/domain/`** — the core. Errors, models, and ports (interfaces): the
  central one is `AgentPort`, a single async seam — `run(AgentRequest) ->
  AgentResult` — that every agent engine implements. The domain imports
  **only the standard library**: no web framework, no agent SDK, no tracing
  SDK. That rule is enforced by import-linter (`.importlinter`) and ruff's
  banned-imports check.
- **`src/adapters/`** — concrete implementations of the domain's ports:
  `agents/transactional/` (Pydantic AI, structured single-shot output),
  `agents/conversational/` (Agno, multi-turn sessions in a bounded in-memory
  store), `agents/fake/` (deterministic offline adapter), the observability
  adapters in `tracing/` (`langfuse`, `noop`), cross-cutting HTTP concerns in
  `http/` (guards, dependency factories, rate limiting), and one vertical
  slice per agent — `chat/` and `summarize/` (schemas, service, controller) —
  as worked examples other agents can mirror.
- **`src/app/`** — the single composition root. `app/agents.py` declares the
  `AGENTS` registry (one `AgentDefinition` per agent: its engine, port
  builder, service, controller, and canned fake output) plus per-agent
  `RATE_LIMITS` overrides; `AppPlugin` reads settings, runs startup guards,
  builds each agent's port (or the fake), constructs each singleton service,
  and wires routes/guards/dependencies into Litestar. Nothing else constructs
  adapters or reads the environment.

The one clever seam: tracing. The observability adapter opens one
OpenTelemetry span per agent run (`ObservabilityPort.span`), carrying
Langfuse's trace attributes; both engines are OpenTelemetry-instrumented, so
their internal spans nest under that root automatically. The domain only ever
sees an opaque `TraceHandle`.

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
│   ├── domain/              # stdlib-only core: errors, models, ports
│   ├── adapters/            # agents/, tracing/, http/, chat/, summarize/
│   └── app/                 # composition root: config.py, agents.py, plugin.py, asgi.py
└── tests/
    ├── adapters/             # port contract suites, offline engine stubs
    ├── app/                  # registry + startup guard tests
    └── http/                 # Litestar TestClient, fake agent + noop tracer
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
  not a required dependency — keep it if you're building a conversational
  agent, or replace it with your own slice following the same pattern (see
  [Adding an agent](#adding-an-agent)).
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

The kit also ships a second, transactional agent at `/summarize`:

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
| `LLM_MODEL` | `gpt-4o-mini` | Global fallback model, used by any agent whose `AgentDefinition.model` is unset. |
| `OPENAI_API_KEY` | — | Required unless `USE_FAKE_LLM=true`; the app refuses to start without it. |
| `USE_FAKE_LLM` | `false` | Runs the deterministic offline fake adapter for every agent — no credentials, no network. |
| `SESSION_MAX_ENTRIES` | `1000` | Cap on the conversational agent's in-memory session store; the oldest session is evicted when a new one would exceed it. |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` / `LANGFUSE_BASE_URL` | — | Tracing client config. Missing/unreachable → falls back to a no-op tracer, every agent keeps working. |
| `RATE_LIMIT_MAX_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | `30` / `60` | In-memory, per-client-IP sliding window, the default for any agent with no entry in `RATE_LIMITS` (`src/app/agents.py`) — currently only `/chat` uses the default; `/summarize` overrides it to a tighter limit. See [Security posture](#security-posture) for the limiter's limits. |
| `WORKERS` | `1` | Refuses to start with `>1` while any wired agent keeps session state in process memory (the shipped conversational agent does). |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Where the app itself listens. |

**Langfuse infrastructure** (`compose.yaml`, read from `.env`): database/cache/object-storage
credentials for the self-hosted stack, plus `LANGFUSE_INIT_*` — headless bootstrap
variables that auto-create an org, project, admin user, and matching API keypair
on first `docker compose up`, so there's no manual sign-up step. Full list and
defaults are in `.env.example`.

## Viewing traces

Open <http://localhost:3000> and sign in with the placeholder credentials from
`.env.example` (`LANGFUSE_INIT_USER_EMAIL` / `LANGFUSE_INIT_USER_PASSWORD`). Your
agent calls appear under the bootstrapped project, one trace per run with the
engine's own model/tool spans nested inside. If Langfuse is not configured, the
app falls back to a no-op tracer and every agent keeps working — `trace_id` is
then an empty string. When Langfuse IS configured, a trace id is assigned the
moment the run's span opens, so it is never silently empty.

## Picking an engine

Every agent declares its engine in the `AGENTS` registry (`src/app/agents.py`):

| | **transactional** (Pydantic AI) | **conversational** (Agno) |
|---|---|---|
| Shape | one input → one structured output | message in, reply out, turn history |
| State | none | per-session, in a bounded in-memory store |
| Output contract | a Pydantic model; its field names are the `output` keys | `{"reply": str}` |
| Builder | `build_transactional_port` (`adapters/agents/transactional/`) | `build_conversational_port` (`adapters/agents/conversational/`) |
| Worked example | `/summarize` | `/chat` |

Ask one question: **does the agent need to remember previous turns?** No →
transactional. Yes → conversational. Both run behind the same `AgentPort`, so
services, controllers, tracing, rate limiting, and tests treat them
identically. `USE_FAKE_LLM=true` swaps EVERY agent for the fake adapter, which
returns the canned output declared on its `AgentDefinition` — offline, no
credentials, same trace lifecycle.

## Adding an agent

The chat and summarize slices (`src/adapters/chat/`, `src/adapters/summarize/`)
are the reference wiring. A new agent is:

1. **A slice** under `src/adapters/<name>/` — msgspec schemas, a thin service
   that builds an `AgentRequest` and extracts its key from `result.output`,
   and a controller.
2. **An output or reply contract** — for a transactional agent, a Pydantic
   model in `adapters/agents/transactional/outputs.py` (each field name
   becomes an `output` key); conversational agents always produce `reply`.
3. **A registry entry** — one `AgentDefinition` in `src/app/agents.py` with
   `name`, `engine` (`"transactional"` or `"conversational"`), `build_port`,
   `build_service`, `controller`, and a `fake_output` mapping for offline
   runs. Unknown engines, duplicate names, and names containing `:` fail
   startup closed.

The composition root wires everything else identically for every entry: port
construction (or the fake), rate limiter, routes, and shutdown flush.

## Running tests and checks

```bash
just check   # import-linter + ruff + pytest
just test    # pytest only
```

The test suite runs entirely on deterministic in-process stubs — **no web
server, no Docker, no credentials, no network**. A single contract suite
(`tests/adapters/test_agent_port_contract.py`) runs the SAME assertions over
all three port implementations, so the engines cannot drift apart. CI
(`.github/workflows/ci.yml`) runs the same gates and never starts the Langfuse
stack.

## Security posture

This kit went through a full STRIDE + OWASP Top 10 review. Read it as:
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
