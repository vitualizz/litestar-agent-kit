# Task runner recipes. Run `just <recipe>`.

# Start the app locally on the host (the default way to run it).
# --reload keeps this on par with the container path, where Compose Watch
# restarts the process on every edit. Without it the two ways to run the app
# would behave differently for the same file change.
run:
    uv run litestar --app app.asgi:app run --host 127.0.0.1 --port 8000 --reload

# Alternative: run the app in a container next to Langfuse, re-syncing src/ on
# every edit. Opt-in via the `app` profile; foreground, Ctrl-C to stop.
app-watch:
    docker compose --profile app watch

# Bring the Langfuse infrastructure stack up in the background.
langfuse-up:
    docker compose up -d

# Tear the Langfuse infrastructure stack down.
langfuse-down:
    docker compose down

# Run every quality gate: import layering, lint, tests.
check:
    uv run lint-imports
    uv run ruff check .
    uv run pytest

# Run the test suite only.
test:
    uv run pytest
