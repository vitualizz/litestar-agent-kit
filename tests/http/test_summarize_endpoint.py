"""End-to-end HTTP tests through a real Litestar app wired with the fake LLM."""

from litestar.testing import TestClient

from adapters.agents.fake.canned_outputs import FAKE_SUMMARIZE_OUTPUT
from adapters.http.guards import API_KEY_HEADER

# Mirrors the key wired into the `client` fixture in conftest.py.
TEST_API_KEY = "test-secret-key"

SUMMARIZE_PATH = "/summarize"
MAX_DOCUMENT_LENGTH = 20000

HTTP_OK = 200
HTTP_UNAUTHORIZED = 401
HTTP_UNPROCESSABLE = 422


def test_valid_key_and_fake_llm_returns_summary(client: TestClient) -> None:
    response = client.post(
        SUMMARIZE_PATH,
        json={"document": "some long document to summarize"},
        headers={API_KEY_HEADER: TEST_API_KEY},
    )

    assert response.status_code == HTTP_OK
    body = response.json()
    assert body["document_id"]
    assert body["summary"] == FAKE_SUMMARIZE_OUTPUT["summary"]
    assert "trace_id" in body


def test_missing_key_is_unauthorized(client: TestClient) -> None:
    response = client.post(SUMMARIZE_PATH, json={"document": "a document"})

    assert response.status_code == HTTP_UNAUTHORIZED


def test_over_length_document_is_rejected_before_the_handler(client: TestClient) -> None:
    response = client.post(
        SUMMARIZE_PATH,
        json={"document": "x" * (MAX_DOCUMENT_LENGTH + 1)},
        headers={API_KEY_HEADER: TEST_API_KEY},
    )

    assert response.status_code == HTTP_UNPROCESSABLE
