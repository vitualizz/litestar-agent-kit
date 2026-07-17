# Task runner recipes. Run `just <recipe>`.

# Start the app locally (the Python app is NOT containerized).
run:
    uv run litestar --app app.asgi:app run --host 127.0.0.1 --port 8000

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
