# litestar-agent-kit

A starting point for LLM agent services that are traced from the first run:
[Litestar](https://litestar.dev) at the HTTP edge, two interchangeable agent
engines behind one port — [Pydantic AI](https://ai.pydantic.dev) for
transactional (single-shot) agents and [Agno](https://docs.agno.com) for
conversational (multi-turn) ones — and [Langfuse](https://langfuse.com) for
observability. Each of those sits behind a port, so none of them leaks into the
core and any one of them can be replaced without touching your agents.

Two worked agents ship with it: `/chat` (conversational) and `/triage`
(transactional). It runs offline, with no credentials and no Docker, so you can
prove your clone works before you spend a cent.

This repo is meant to be **forked and taken away** — rename it, keep what you
need, delete the rest. It is **not** production-hardened as shipped; read
[Security](#security) before it leaves your laptop.

## Prerequisites

- [`uv`](https://docs.astral.sh/uv/) for the Python app.
- **Docker**, only for the Langfuse half. The app itself is not containerized
  by default: `compose.yaml` brings up Langfuse's infrastructure and nothing
  else, and you run the app on the host with `uv`. Running the app in a
  container is opt-in — see the end of the Quickstart.
- Optionally [`just`](https://github.com/casey/just) for the task recipes. The
  commands below use it; each recipe is a one-liner you can read in `justfile`.

## Quickstart

Three steps, in this order. Each one is worth stopping at.

### 1. Prove it runs, with nothing else installed

No Docker, no credentials, no network. This is the cheapest signal that your
clone is sound, and it is worth doing before anything else.

```bash
cp .env.example .env
uv sync --extra dev
just check                                   # layering contracts, lint, tests

USE_FAKE_LLM=true AUTH_ENABLED=false just run
curl http://127.0.0.1:8000/health            # {"status":"ok"}
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Hello"}'                   # canned reply, no LLM involved
```

`USE_FAKE_LLM=true` swaps every agent for a deterministic offline stand-in, so
nothing leaves your machine and no key is needed.

### 2. Add a real model

Put your `OPENAI_API_KEY` in `.env`, drop `USE_FAKE_LLM`, and run `just run`.
The same `curl` now answers from the model. Tracing is still off — that is the
next step, not a failure.

### 3. Turn on tracing

```bash
just langfuse-up          # docker compose up -d
docker compose ps         # wait until EVERY service reports healthy
```

No browser step: `.env.example` ships the `LANGFUSE_INIT_*` variables, so on its
first boot Langfuse provisions an organization, a project, a login and the API
key pair — and that pair is the `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY`
the app already reads. Restart the app and traces flow. The trade is visible on
purpose: `.env.example` now carries a **working** Langfuse credential pair
instead of an inert one, the same class of local-dev secret as the Postgres,
ClickHouse, MinIO and NextAuth passwords already in it.

To confirm the loop actually closes, call `/chat`, copy the `trace_id` from the
response, and find it in the UI at <http://localhost:3000> — sign in with the
`LANGFUSE_INIT_USER_EMAIL` / `LANGFUSE_INIT_USER_PASSWORD` from your `.env`. A
`trace_id` in the response only means an id was minted locally; seeing it in the
UI is what proves the export works.

**Prefer to onboard by hand**, or pointing at a Langfuse you already run? Clear
the `LANGFUSE_INIT_*` lines before the first `langfuse-up`, then sign up at
<http://localhost:3000>, create an organization and a project, generate an API
key pair, and put the two values in `.env` as `LANGFUSE_PUBLIC_KEY` and
`LANGFUSE_SECRET_KEY`. Without them the app starts fine and traces silently go
nowhere, because the tracer falls back to a no-op rather than failing.

Shut the stack down with `just langfuse-down`.

### Optional: run the app in a container

If you'd rather not install the Python toolchain, `uv sync` and `just run` can
be replaced by:

```bash
docker compose --profile app watch    # or: just app-watch
```

That joins the app to the Langfuse network (tracing then points at
`http://langfuse-web:3000` on its own), publishes the same
`http://127.0.0.1:8000` on loopback only, and re-syncs `src/` into the
container on every edit. It's an alternative, not the default: the host
`uv run` path stays the primary way to work here, and it's the one CI and the
quality gates assume. The [wiki][wiki] explains its two deliberate differences
from a "just make it run" container.

## Calling the agents

The Quickstart disabled auth to keep the first run frictionless. With
`AUTH_ENABLED=true` — the default — every agent endpoint wants the `API_KEY`
from your `.env`, sent as `X-API-Key`:

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: local-dev-api-key-change-me" \
  -d '{"message": "Hello there"}'
```

The response carries `session_id`, `reply`, and `trace_id`.

The transactional agent lives at `/triage`, same header:

```bash
curl -X POST http://127.0.0.1:8000/triage \
  -H "Content-Type: application/json" \
  -H "X-API-Key: local-dev-api-key-change-me" \
  -d '{"ticket": "The app crashes every time I try to log in."}'
```

Its response carries `ticket_id`, `category`, `severity`, `summary`, and
`trace_id`.

> **`API_KEY` and `OPENAI_API_KEY` are not the same key**, and the names invite
> mixing them up. `API_KEY` guards the door *into* this service and is a value
> you make up; `OPENAI_API_KEY` opens the door *out* to the provider and comes
> from OpenAI. Neither can stand in for the other.

## Configuration

Every variable has a working local-dev default in `.env.example`, so the
Quickstart needs no edits. The app reads its own settings in
`src/app/config.py`; `compose.yaml` reads the Langfuse infrastructure ones. The
full annotated table is in the [wiki][wiki].

## Making it yours

Don't `git clone` this the normal way — that keeps this repo's history and
points `origin` back here. Use GitHub's "Use this template" button, or a
shallow clone you re-init:

```bash
git clone --depth=1 https://github.com/vitualizz/litestar-agent-kit.git my-agent
cd my-agent && rm -rf .git && git init && git add -A
git commit -m "Initial commit from litestar-agent-kit"
```

Then rename the project in `pyproject.toml`, generate real values for the
placeholder secrets, and decide what happens to the two example agents — they
are worked examples, not required dependencies. The full checklist is in the
[wiki][wiki].

## Security

Safe to clone and run locally as-is; **not** safe to expose or ship without
work. A STRIDE + OWASP review found five must-fix gaps — among them
cross-session access to conversations, publicly-known placeholder secrets, and
a single shared API key with no rotation. None of them bite you on localhost;
all of them bite you in production. The full findings, with file references,
are in the [wiki][wiki], and `compose.prod.yaml` is the skeleton overlay that
closes part of the secrets gap.

## More documentation

The [wiki][wiki] holds everything that isn't a first-day concern:

- **Architecture** — the ports, the one direction of dependency, and how the
  tracing seam works.
- **Project layout** — annotated file tree.
- **Configuration reference** — every environment variable and what it does.
- **Picking an engine** — transactional vs. conversational, and how to choose.
- **Adding an agent** — the slice/controller/registry recipe.
- **Template checklist** — what to change before you build on this.
- **Security posture** — the full finding list.
- **Beyond local dev** — `compose.prod.yaml` and the production caveats.

## Tests

```bash
just check   # import-linter + ruff + pytest
just test    # pytest only
```

The suite runs entirely on deterministic in-process stubs — **no web server, no
Docker, no credentials, no network** — and CI runs the same gates.

[wiki]: https://github.com/vitualizz/litestar-agent-kit/wiki
