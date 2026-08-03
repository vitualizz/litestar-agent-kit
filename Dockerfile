# Optional DEV image for the Python app. The app is not containerized by
# default — `uv run` / `just run` on the host stays the documented path. This
# image exists so `docker compose --profile app watch` can run the app beside
# the Langfuse stack, on the same network, with live source sync.
#
# Deliberately dev-shaped: it installs the `dev` extra and carries a full
# package manager. Harden it further (multi-stage build, no dev extra, read-only
# root filesystem) before it goes anywhere beyond a laptop. The stage is named
# so a fork can append that hardened stage and select it with `build.target:`,
# instead of having to rewrite this file to get a second variant.
FROM python:3.12-slim AS dev

# uv straight from its own published image — no pip bootstrap layer, and the
# binary is the one Astral ships rather than whatever pip happens to resolve.
# Pinned to an exact version, not `:latest`: this binary IS the entrypoint (see
# CMD), so a mutable tag means a re-tagged upstream image can change what runs
# at every container start — the very thing `--frozen` refuses to tolerate for
# dependencies. Bump it deliberately, and pin by digest if your threat model
# needs more than a version tag.
COPY --from=ghcr.io/astral-sh/uv:0.9.14 /uv /uvx /bin/

# Nothing in this image needs root: the project is never installed into system
# site-packages (see PYTHONPATH below), so there is no privileged step to keep.
# python:3.12-slim ships no usable non-root account, hence creating one with a
# fixed uid — stable ownership across rebuilds and hosts is what keeps a bind
# mount or a synced file from suddenly being unreadable.
RUN useradd --create-home --uid 10001 app && mkdir -p /app && chown app:app /app

# Docker does not reliably export HOME for a USER set at build time, and uv puts
# its cache under it; leaving it unset makes uv fall back to a path this user
# cannot write.
ENV HOME=/home/app

WORKDIR /app
USER app

# Everything below is built AS `app`, so `/app` — virtualenv and sources alike —
# ends up owned by the runtime user. That is a Compose Watch requirement, not
# just hygiene: Watch syncs by extracting a tar inside the container as this
# user, so a root-owned `/app/src` would make edits stop arriving.
#
# Dependencies in their own layer, before the source: they only re-resolve when
# the lock file changes, so editing `src/` never pays for a full sync.
COPY --chown=app:app pyproject.toml uv.lock ./
RUN uv sync --frozen --extra dev --no-install-project

COPY --chown=app:app src ./src

# The project itself is never installed (`--no-install-project` above). Not a
# compromise: the editable install it replaces is a plain path append to `src`,
# so PYTHONPATH is exactly equivalent — and it means a synced source file is
# live immediately, with no reinstall step for Compose Watch to wait on.
ENV PYTHONPATH=/app/src

# `uv run` re-syncs the environment before every command by default, which here
# would undo the layer above: it would try to install the project (pulling a
# build backend over the network at container start) and prune the `dev` extra
# the build already installed. The environment is final once the image is built.
ENV UV_NO_SYNC=1

EXPOSE 8000

# `--host 0.0.0.0` is mandatory here: the app's own HOST default is 127.0.0.1,
# which accepts nothing from outside the container, so the published port would
# answer with a connection reset. No `--reload`: Compose Watch already restarts
# the container on a source change, and two reload mechanisms racing each other
# is how you get phantom "it didn't pick up my edit" bugs.
CMD ["uv", "run", "litestar", "--app", "app.asgi:app", "run", "--host", "0.0.0.0", "--port", "8000"]
