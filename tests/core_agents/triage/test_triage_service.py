"""Unit tests for the triage service over the fake agent port.

Three DISTINCT extraction failures — an invalid category, an out-of-range
severity, and a missing summary — none of which chat's single-field
`_extract_reply` can raise, proving triage exercises genuinely different
failure modes.
"""

import pytest

from core_agents.triage.service import TriageService
from engine.errors import LLMUpstreamError
from engine.runners.fake import FakeAgentAdapter
from engine.tracing.noop_observability import NoopObservability


async def test_run_returns_triage_fields_and_preserves_ticket_id() -> None:
    service = TriageService(
        FakeAgentAdapter(
            {"category": "bug", "severity": 3, "summary": "Login crash."},
            NoopObservability(),
        )
    )

    result = await service.run(ticket="the app crashes on login", ticket_id="t-1")

    assert result.ticket_id == "t-1"
    assert result.category == "bug"
    assert result.severity == 3
    assert result.summary == "Login crash."
    assert result.trace_id == ""


async def test_invalid_category_is_an_upstream_error() -> None:
    service = TriageService(
        FakeAgentAdapter(
            {"category": "not-a-real-category", "severity": 3, "summary": "Something broke."},
            NoopObservability(),
        )
    )

    with pytest.raises(LLMUpstreamError):
        await service.run(ticket="hello", ticket_id=None)


async def test_out_of_range_severity_is_an_upstream_error() -> None:
    service = TriageService(
        FakeAgentAdapter(
            {"category": "bug", "severity": 9, "summary": "Something broke."},
            NoopObservability(),
        )
    )

    with pytest.raises(LLMUpstreamError):
        await service.run(ticket="hello", ticket_id=None)


async def test_missing_summary_is_an_upstream_error() -> None:
    service = TriageService(
        FakeAgentAdapter(
            {"category": "bug", "severity": 3, "summary": ""},
            NoopObservability(),
        )
    )

    with pytest.raises(LLMUpstreamError):
        await service.run(ticket="hello", ticket_id=None)
