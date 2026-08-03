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

A "screaming architecture" tree, one direction of dependency
(`app > api > core_agents > engine`):

- **`src/engine/`** — the core. `ports.py` (interfaces — the central one is
  `AgentPort`, a single async seam: `run(AgentRequest) -> AgentResult` — that
  every agent engine implements), `models.py`, and `errors.py` import **only
  the standard library**: no web framework, no agent SDK, no tracing SDK, no
  pydantic. That rule is enforced by import-linter (`.importlinter`) and
  ruff's banned-imports check. `engine/runners/` holds the generic port
  builders — `pydantic_ai.py` (transactional), `agno.py` (conversational),
  `fake.py` (deterministic offline adapter) — plus `credentials.py`;
  `engine/db/` holds the bounded in-memory session store; `engine/tracing/`
  holds the observability adapters (`langfuse`, `noop`). Nothing under
  `engine` ever imports a concrete agent's schema — `build_pydantic_ai_port`
  takes `output_type` and `instructions` as keyword arguments instead.
- **`src/api/`** — HTTP controllers, grouped by route, plus cross-cutting
  concerns: `guards.py`, `rate_limit.py`, `dependencies.py`, and one module per
  agent (`chat.py`, `triage.py`) plus a standalone `health.py` owned by no
  agent.
- **`src/core_agents/`** — one vertical slice per agent (`chat/`, `triage/`):
  `schemas.py`, `service.py`, and `runner_config.py` (binds the generic engine
  builder to this agent's own output type). No controllers live here — those
  are in `api/`.
- **`src/agent_tools/`, `src/agent_pipelines/`** — currently empty seams (a
  single 0-byte `__init__.py` each), reserved for shared tool implementations
  and multi-step agent pipelines as a fork grows past single-shot/conversational
  agents.
- **`src/app/`** — the single composition root. `app/agents.py` declares the
  `AGENTS` registry (one `AgentDefinition` per agent: its engine, port
  builder, service, controller, and canned fake output) plus per-agent
  `RATE_LIMITS` overrides; `AppPlugin` reads settings, runs startup guards,
  builds each agent's port (or the fake), constructs each singleton service,
  and wires routes/guards/dependencies into Litestar, deduping controller
  registration by identity so a route module can serve more than one agent.
  Nothing else constructs engines or reads the environment.

The one clever seam: tracing. The observability adapter opens one
OpenTelemetry span per agent run (`ObservabilityPort.span`), carrying
Langfuse's trace attributes; both engines are OpenTelemetry-instrumented, so
their internal spans nest under that root automatically. The engine core only
ever sees an opaque `TraceHandle`.

## Project layout

```
.
├── compose.yaml            # Langfuse infra (dev defaults) + opt-in `app` profile
├── compose.prod.yaml       # skeleton overlay — see "Beyond local dev"
├── Dockerfile              # dev-only app image, used by the `app` profile
├── .dockerignore           # keeps .env and caches out of the build context
├── .env.example            # copy to .env; every value is a safe local placeholder
├── .importlinter           # screaming layering + engine-purity contracts
├── justfile                # uv run / docker compose / check task recipes
├── pyproject.toml          # pinned deps, ruff config, pytest config
├── .github/workflows/ci.yml
├── src/
│   ├── engine/               # stdlib-only core (ports, models, errors) + runners/, db/, tracing/
│   ├── api/                  # HTTP controllers: chat.py, triage.py, health.py, guards, rate limiting
│   ├── core_agents/          # one slice per agent: chat/, triage/ (schemas, service, runner_config)
│   ├── agent_tools/          # empty seam — shared tool implementations, when a fork needs them
│   ├── agent_pipelines/      # empty seam — multi-step agent pipelines, when a fork needs them
│   └── app/                  # composition root: config.py, agents.py, plugin.py, asgi.py
└── tests/
    ├── engine/                # port contract suites, offline engine stubs
    ├── api/                   # Litestar TestClient, fake agent + noop tracer
    ├── core_agents/           # per-agent service unit tests
    └── app/                   # registry + startup guard tests
```

## Prerequisites

- [`uv`](https://docs.astral.sh/uv/) for the Python app.
- **Docker** — for the Langfuse half. The Python app itself is **not
  containerized by default**: `compose.yaml` brings up Langfuse's
  infrastructure and nothing else, and you run the app on the host with `uv`.
  Running it in a container is opt-in, behind Compose's `app` profile — see
  [Quickstart](#quickstart).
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
- **Decide what happens to `src/core_agents/chat/`.** It's the worked example,
  not a required dependency — keep it if you're building a conversational
  agent, or replace it with your own slice following the same pattern (see
  [Adding an agent](#adding-an-agent)).
- **Read [Security posture](#security-posture) before this leaves your
  laptop.** Nothing in this template is hardened for real traffic by default.

## Quickstart

### First: prove it runs, with nothing else installed

No Docker, no credentials, no network. This is the cheapest signal that your
clone is sound, and it is worth doing before anything else.

```bash
cp .env.example .env
uv sync --extra dev
just check                                   # 60 tests, layering contracts, lint

USE_FAKE_LLM=true AUTH_ENABLED=false just run
curl http://127.0.0.1:8000/health            # {"status":"ok"}
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Hello"}'                   # canned reply, no LLM involved
```

`USE_FAKE_LLM=true` swaps every agent for a deterministic offline stand-in, so
nothing leaves your machine and no key is needed.

### Then: a real model

Put your `OPENAI_API_KEY` in `.env`, drop `USE_FAKE_LLM`, and run `just run`.
The same `curl` now answers from the model. Tracing is still off — that is the
next step, not a failure.

### Finally: tracing

```bash
just langfuse-up          # docker compose up -d
docker compose ps         # wait until EVERY service reports healthy
```

**Now do the one step nothing can automate for you.** Open
<http://localhost:3000>, sign up, create an organization and a project, and
generate an API key pair. Put the two values in `.env` as
`LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY`, then restart the app.

This is where most first runs stall: without those keys the app starts fine and
traces silently go nowhere, because the tracer falls back to a no-op rather than
failing. (You can skip the clicking by filling the `LANGFUSE_INIT_*` variables
in `.env` before the first `langfuse-up` — Langfuse then bootstraps itself.)

To confirm the loop actually closes, call `/chat`, copy the `trace_id` from the
response, and find it in the Langfuse UI. A `trace_id` in the response only
means an id was minted locally; seeing it in the UI is what proves the export
works.

Shut the stack down with `just langfuse-down`.

**Optional — run the app in a container instead.** If you'd rather not install
the Python toolchain, `uv sync` and `just run` can be replaced by:

```bash
docker compose --profile app watch    # or: just app-watch
```

That builds the app image from `Dockerfile`, joins it to the Langfuse network
(so tracing points at `http://langfuse-web:3000` automatically), publishes the
same `http://127.0.0.1:8000`, and re-syncs `src/` into the container on every
edit, restarting the process. It's an alternative, not the default: the host
`uv run` path above stays the primary way to work in this repo, and it's the
one CI and the quality gates assume.

Two deliberate differences from a "just make it run" container:

- The port is published on **loopback only**, matching the app's own
  `127.0.0.1` default — a published Docker port is bound on every interface and
  bypasses most host firewalls, so the default keeps a billed LLM endpoint off
  your LAN. Set `APP_BIND` (for example `APP_BIND=0.0.0.0`) in `.env` to share
  it on purpose.
- **`API_KEY` has no fallback in `compose.yaml`.** Every other value there has a
  `${VAR:-placeholder}` default; this one does not, so a run with no `.env` and
  `AUTH_ENABLED=true` refuses to start rather than serving behind a key
  published in this repo. `.env.example` does ship a value, so
  `cp .env.example .env` still starts first time — the difference is that the
  key is then one you can see and change, not one Compose supplied silently.

The container also runs as an unprivileged user (uid `10001`), which is why
Compose Watch can still write into `/app/src`.

## Calling the agents

The Quickstart above disabled auth to keep the first run frictionless. With
`AUTH_ENABLED=true` — the default — every agent endpoint wants the `API_KEY`
from your `.env`, sent as `X-API-Key`:

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: local-dev-api-key-change-me" \
  -d '{"message": "Hello there"}'
```

The response carries `session_id`, `reply`, and `trace_id`.

The kit also ships a second, transactional agent at `/triage`:

```bash
curl -X POST http://127.0.0.1:8000/triage \
  -H "Content-Type: application/json" \
  -H "X-API-Key: local-dev-api-key-change-me" \
  -d '{"ticket": "The app crashes every time I try to log in."}'
```

The response carries `ticket_id`, `category`, `severity`, `summary`, and
`trace_id`.

## Configuration

Every variable below has a working local-dev default in `.env.example` — you
don't need to change anything to run the quickstart above.

**Application** (`src/app/config.py`, read from `.env`):

Two of these are keys pointing in opposite directions, and the names invite
mixing them up: `API_KEY` guards the door *into* this service and is a value you
make up, while `OPENAI_API_KEY` opens the door *out* to the provider and comes
from OpenAI. Neither can stand in for the other.

| Variable | Default | Purpose |
|---|---|---|
| `AUTH_ENABLED` | `true` | Requires `X-API-Key` on every agent endpoint when true. Refuses to start if true with no `API_KEY` set — a door that does not close is worse than no door, so it fails loudly instead. Set `false` for an unauthenticated local run. |
| `API_KEY` | — | **Inbound.** The shared key *your* callers send in `X-API-Key`. You invent this value; it is unrelated to `OPENAI_API_KEY`. |
| `LLM_MODEL` | `gpt-4o-mini` | Global fallback model, used by any agent whose `AgentDefinition.model` is unset. |
| `OPENAI_API_KEY` | — | **Outbound.** The key OpenAI issues you, used to call the provider — billed to your account. Required unless `USE_FAKE_LLM=true`; the app refuses to start without it. |
| `USE_FAKE_LLM` | `false` | Runs the deterministic offline fake adapter for every agent — no credentials, no network. |
| `SESSION_MAX_ENTRIES` | `1000` | Cap on the conversational agent's in-memory session store; the oldest session is evicted when a new one would exceed it. |
| `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY` / `LANGFUSE_BASE_URL` | — | Tracing client config. Missing/unreachable → falls back to a no-op tracer, every agent keeps working. |
| `RATE_LIMIT_MAX_REQUESTS` / `RATE_LIMIT_WINDOW_SECONDS` | `30` / `60` | In-memory, per-client-IP sliding window, the default for any agent with no entry in `RATE_LIMITS` (`src/app/agents.py`) — currently only `/chat` uses the default; `/triage` overrides it to a tighter limit. See [Security posture](#security-posture) for the limiter's limits. |
| `WORKERS` | `1` | Refuses to start with `>1` while any wired agent keeps session state in process memory (the shipped conversational agent does). |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Where the app itself listens. |

**Langfuse infrastructure** (`compose.yaml`, read from `.env`): database/cache/object-storage
credentials for the self-hosted stack, plus `LANGFUSE_INIT_*` — headless bootstrap
variables that auto-create an org, project, admin user, and matching API keypair
on first `docker compose up`, so there's no manual sign-up step. Full list and
defaults are in `.env.example`.

Two of those variables are read by Compose only, never by the app, and control
which interface a published port is bound to: `LANGFUSE_WEB_BIND` (default
`0.0.0.0`, tighten it to `127.0.0.1` to stop publishing Langfuse off-box) and
`APP_BIND` (default `127.0.0.1`, only used by the opt-in `app` profile).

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
| Generic engine builder | `build_pydantic_ai_port(wiring, *, output_type, instructions)` (`engine/runners/pydantic_ai.py`) | `build_agno_port(wiring)` (`engine/runners/agno.py`) |
| Per-agent wrapper | `build_triage_port` (`core_agents/triage/runner_config.py`) | `build_chat_port` (`core_agents/chat/runner_config.py`) |
| Worked example | `/triage` | `/chat` |

Ask one question: **does the agent need to remember previous turns?** No →
transactional. Yes → conversational. Both run behind the same `AgentPort`, so
services, controllers, tracing, rate limiting, and tests treat them
identically. `USE_FAKE_LLM=true` swaps EVERY agent for the fake adapter, which
returns the canned output declared on its `AgentDefinition` — offline, no
credentials, same trace lifecycle.

Note the generic engine builder never imports a concrete agent's output
schema: `output_type` and `instructions` are keyword arguments supplied by the
agent's own `runner_config.py`. This keeps `engine -> core_agents` an illegal
direction — the dependency only ever runs `core_agents -> engine`.

## Adding an agent

The chat and triage slices (`src/core_agents/chat/`, `src/core_agents/triage/`)
are the reference wiring. A new agent is:

1. **A slice** under `src/core_agents/<name>/` — `schemas.py` (msgspec
   request/response structs, plus a Pydantic output model for a transactional
   agent), `service.py` (a thin service that builds an `AgentRequest` and
   extracts its keys from `result.output`), and `runner_config.py` (a
   `build_<name>_port(wiring)` that closes over the agent's own output type
   and instructions, calling the generic engine builder).
2. **A controller** under `src/api/<name>.py` — no controllers live in
   `core_agents/`.
3. **A registry entry** — one `AgentDefinition` in `src/app/agents.py` with
   `name`, `engine` (`"transactional"` or `"conversational"`), `build_port`
   (pointing at your `core_agents/<name>/runner_config.py` wrapper, never at
   an `engine/runners/` builder directly), `build_service`, `controller`, and
   a `fake_output` mapping for offline runs. Unknown engines, duplicate
   names, and names containing `:` fail startup closed.

The composition root wires everything else identically for every entry: port
construction (or the fake), rate limiter, routes, and shutdown flush.

## Running tests and checks

```bash
just check   # import-linter + ruff + pytest
just test    # pytest only
```

The test suite runs entirely on deterministic in-process stubs — **no web
server, no Docker, no credentials, no network**. A single contract suite
(`tests/engine/runners/test_agent_port_contract.py`) runs the SAME assertions
over all three port implementations, so the engines cannot drift apart. CI
(`.github/workflows/ci.yml`) runs the same gates and never starts the Langfuse
stack.

## Security posture

This kit went through a full STRIDE + OWASP Top 10 review. Read it as:
**safe to clone and run locally as-is; not safe to expose or fork into a real
product without closing the gaps below.**

Five findings are flagged **must-fix before anything beyond local dev**:

| Finding | Gap | Where |
|---|---|---|
| Cross-session IDOR | A client-supplied `session_id` has no ownership check — any holder of the shared API key can read or continue anyone else's conversation. | `src/api/chat.py`, `src/core_agents/chat/service.py` |
| Placeholder secrets | `compose.yaml` ships fixed dev secrets (including an all-zeros Langfuse `ENCRYPTION_KEY`) with silent fallback, and no TLS anywhere. | `compose.yaml` |
| Rate limiter is weak | Per-process, per-IP only, unbounded memory growth, and every allowed request is a billed LLM call — a distributed source set defeats it and inflates your bill. | `src/api/rate_limit.py` |
| `langfuse-web` publicly bound | Published on `0.0.0.0:3000` by default; combined with placeholder admin creds, anyone who can reach the port can log in. | `compose.yaml` |
| Single shared API key | The entire auth model is one static key: no per-caller identity, no rotation, no revocation. | `src/api/guards.py`, `src/app/config.py` |

`compose.prod.yaml` (see below) closes part of the secrets gap. The rest — rate
limiting design, per-caller auth, TLS — are architectural changes, not config
flags; treat this list as a checklist before this code handles real traffic or
real users.

Lower-severity items (dependency/CVE scanning in CI, near-total absence of
security event logging, mutable-tag GitHub Actions) are documented but not
blocking for local use.

## Beyond local dev

`compose.yaml` is a dev-only base — placeholder secrets, no TLS, and Langfuse
published on every network interface. `compose.prod.yaml` is a **skeleton** overlay that
turns those placeholders into required values you must set yourself, using a
**separate** env file (never your dev `.env` — see the file's own header for why):

```bash
docker compose --env-file .env.production -f compose.yaml -f compose.prod.yaml up -d
```

It's a starting point, not a finished production config — it does not add TLS
termination or change the app's own auth model. Put a reverse proxy in front of
`langfuse-web` and work through the [Security posture](#security-posture) list
before this serves anyone but you.

**Never put `COMPOSE_PROFILES` in that env file.** The dev-only `app` container
is kept out of the production overlay by one thing: its `profiles: ["app"]`
guard, since `compose.prod.yaml` defines no `app` service to harden. Compose
reads `COMPOSE_PROFILES` from `--env-file` like any other variable, so a single
`COMPOSE_PROFILES=app` line — added by a fork for convenience, inherited from a
copied dev `.env` — silently starts the unhardened dev image with your
production secrets. If you want the app containerized in production, add a real
`app` service to `compose.prod.yaml` instead.
