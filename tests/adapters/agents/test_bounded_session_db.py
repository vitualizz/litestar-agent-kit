"""Tests for the bounded session store's eviction and lookup semantics."""

from collections import OrderedDict

from agno.session import AgentSession

from adapters.agents.conversational.bounded_session_db import BoundedSessionDb


def _session(session_id: str) -> AgentSession:
    return AgentSession(session_id=session_id, agent_id="agent-1")


def test_overflow_evicts_exactly_the_oldest_session() -> None:
    db = BoundedSessionDb(max_entries=2)

    for session_id in ("s1", "s2", "s3"):
        db.upsert_session(_session(session_id), deserialize=False)

    assert list(db._sessions_by_id) == ["s2", "s3"]
    assert db.get_session("s1") is None
    assert db.get_session("s2", deserialize=False)["session_id"] == "s2"
    assert db.get_session("s3", deserialize=False)["session_id"] == "s3"


def test_upsert_of_existing_session_refreshes_recency_instead_of_evicting() -> None:
    db = BoundedSessionDb(max_entries=2)
    db.upsert_session(_session("s1"), deserialize=False)
    db.upsert_session(_session("s2"), deserialize=False)

    db.upsert_session(_session("s1"), deserialize=False)  # existing key: move_to_end
    db.upsert_session(_session("s3"), deserialize=False)  # new key: evicts oldest (s2)

    assert list(db._sessions_by_id) == ["s1", "s3"]
    assert db.get_session("s2") is None


def test_lookup_is_keyed_not_scanned() -> None:
    db = BoundedSessionDb(max_entries=2)
    db.upsert_session(_session("s1"), deserialize=False)

    # O(1) lookup structure: sessions live in the OrderedDict keyed by id,
    # while the parent's list storage stays deliberately empty.
    assert isinstance(db._sessions_by_id, OrderedDict)
    assert db._sessions == []
    assert db._sessions_by_id["s1"]["session_id"] == "s1"


def test_delete_session_removes_only_that_key() -> None:
    db = BoundedSessionDb(max_entries=2)
    db.upsert_session(_session("s1"), deserialize=False)
    db.upsert_session(_session("s2"), deserialize=False)

    assert db.delete_session("s1") is True
    assert db.delete_session("s1") is False
    assert list(db._sessions_by_id) == ["s2"]
