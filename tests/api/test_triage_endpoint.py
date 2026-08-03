"""End-to-end HTTP tests through a real Litestar app wired with the fake LLM."""

from litestar.testing import TestClient

from api.guards import API_KEY_HEADER
from core_agents.chat.schemas import ChatResponse
from core_agents.triage.schemas import TriageResponse
from engine.runners.fake import FAKE_TRIAGE_OUTPUT

# Mirrors the key wired into the `client` fixture in conftest.py.
TEST_API_KEY = "test-secret-key"

TRIAGE_PATH = "/triage"
MAX_TICKET_LENGTH = 20000

HTTP_OK = 200
HTTP_UNAUTHORIZED = 401
HTTP_UNPROCESSABLE = 422


def test_valid_key_and_fake_llm_returns_triage(client: TestClient) -> None:
    response = client.post(
        TRIAGE_PATH,
        json={"ticket": "the app crashes on login"},
        headers={API_KEY_HEADER: TEST_API_KEY},
    )

    assert response.status_code == HTTP_OK
    body = response.json()
    assert body["ticket_id"]
    assert body["category"] == FAKE_TRIAGE_OUTPUT["category"]
    assert body["severity"] == FAKE_TRIAGE_OUTPUT["severity"]
    assert body["summary"] == FAKE_TRIAGE_OUTPUT["summary"]
    assert "trace_id" in body
    # AC2: TriageResponse's field set intersects ChatResponse's only at trace_id,
    # proving triage is provably not a chat twin.
    assert set(TriageResponse.__struct_fields__) & set(ChatResponse.__struct_fields__) == {
        "trace_id"
    }


def test_missing_key_is_unauthorized(client: TestClient) -> None:
    response = client.post(TRIAGE_PATH, json={"ticket": "a ticket"})

    assert response.status_code == HTTP_UNAUTHORIZED


def test_over_length_ticket_is_rejected_before_the_handler(client: TestClient) -> None:
    response = client.post(
        TRIAGE_PATH,
        json={"ticket": "x" * (MAX_TICKET_LENGTH + 1)},
        headers={API_KEY_HEADER: TEST_API_KEY},
    )

    assert response.status_code == HTTP_UNPROCESSABLE
