"""Bounded in-memory session store for the conversational engine.

Agno's stock `InMemoryDb` keeps sessions in an unbounded list, which is both a
memory leak under real traffic and an O(n) scan per lookup. Subclassing it (its
abstract base has ~45 methods, so a from-scratch implementation would be far
more code) and re-homing sessions into an `OrderedDict` gives O(1) lookup and
FIFO eviction: the oldest session id is dropped when a NEW id would exceed
`max_entries`, while upserting an EXISTING id refreshes its position instead of
evicting anything. All non-session storage (memories, metrics, evals, ...)
stays on the parent, whose `_sessions` list deliberately remains empty.
"""

import time
from collections import OrderedDict
from copy import deepcopy
from typing import Any

from agno.db.base import SessionType
from agno.db.in_memory import InMemoryDb
from agno.db.in_memory.utils import apply_sorting
from agno.db.utils import deserialize_session, deserialize_sessions
from agno.session import AgentSession, Session, TeamSession, WorkflowSession

DEFAULT_MAX_ENTRIES = 1000


class BoundedSessionDb(InMemoryDb):
    """`InMemoryDb` whose session storage is keyed, ordered, and capped."""

    def __init__(self, max_entries: int = DEFAULT_MAX_ENTRIES) -> None:
        super().__init__()
        if max_entries < 1:
            raise ValueError("BoundedSessionDb requires max_entries >= 1.")
        self._max_entries = max_entries
        self._sessions_by_id: OrderedDict[str, dict[str, Any]] = OrderedDict()

    # -- Session methods (signatures mirror agno.db.in_memory.in_memory_db) --

    def get_session(
        self,
        session_id: str,
        session_type: SessionType | None = None,
        user_id: str | None = None,
        deserialize: bool | None = True,
    ) -> AgentSession | TeamSession | WorkflowSession | dict[str, Any] | None:
        session_data = self._sessions_by_id.get(session_id)
        if session_data is None:
            return None
        if user_id is not None and session_data.get("user_id") != user_id:
            return None

        session_copy = deepcopy(session_data)
        if not deserialize:
            return session_copy
        return deserialize_session(session_type, session_copy)

    def get_sessions(
        self,
        session_type: SessionType | None = None,
        user_id: str | None = None,
        component_id: str | None = None,
        session_name: str | None = None,
        start_timestamp: int | None = None,
        end_timestamp: int | None = None,
        limit: int | None = None,
        page: int | None = None,
        sort_by: str | None = None,
        sort_order: str | None = None,
        deserialize: bool | None = True,
    ) -> list[Session] | tuple[list[dict[str, Any]], int]:
        filtered_sessions = [
            deepcopy(session_data)
            for session_data in self._sessions_by_id.values()
            if _session_matches(
                session_data,
                session_type=session_type,
                user_id=user_id,
                component_id=component_id,
                session_name=session_name,
                start_timestamp=start_timestamp,
                end_timestamp=end_timestamp,
            )
        ]
        total_count = len(filtered_sessions)

        filtered_sessions = apply_sorting(filtered_sessions, sort_by, sort_order)
        if limit is not None:
            start_idx = (page - 1) * limit if page is not None else 0
            filtered_sessions = filtered_sessions[start_idx : start_idx + limit]

        if not deserialize:
            return filtered_sessions, total_count
        return deserialize_sessions(session_type, filtered_sessions)

    def rename_session(
        self,
        session_id: str,
        session_type: SessionType | None,
        session_name: str,
        user_id: str | None = None,
        deserialize: bool | None = True,
    ) -> Session | dict[str, Any] | None:
        session = self._sessions_by_id.get(session_id)
        if session is None:
            return None
        if session_type is not None and session.get("session_type") != session_type.value:
            return None
        if user_id is not None and session.get("user_id") != user_id:
            return None

        if session.get("session_data") is None:
            session["session_data"] = {}
        session["session_data"]["session_name"] = session_name

        session_copy = deepcopy(session)
        if not deserialize:
            return session_copy
        return deserialize_session(session_type, session_copy)

    def upsert_session(
        self, session: Session, deserialize: bool | None = True
    ) -> Session | dict[str, Any] | None:
        session_dict = session.to_dict()
        if isinstance(session, AgentSession):
            session_dict["session_type"] = SessionType.AGENT.value
        elif isinstance(session, TeamSession):
            session_dict["session_type"] = SessionType.TEAM.value
        elif isinstance(session, WorkflowSession):
            session_dict["session_type"] = SessionType.WORKFLOW.value

        session_id = session_dict.get("session_id")
        existing = self._sessions_by_id.get(session_id)
        if existing is not None:
            existing_uid = existing.get("user_id")
            if existing_uid is not None and existing_uid != session_dict.get("user_id"):
                return None
            session_dict["updated_at"] = int(time.time())
            self._sessions_by_id[session_id] = deepcopy(session_dict)
            self._sessions_by_id.move_to_end(session_id)
        else:
            session_dict["created_at"] = session_dict.get("created_at", int(time.time()))
            session_dict["updated_at"] = session_dict.get("created_at")
            self._sessions_by_id[session_id] = deepcopy(session_dict)
            if len(self._sessions_by_id) > self._max_entries:
                self._sessions_by_id.popitem(last=False)

        session_copy = deepcopy(session_dict)
        if not deserialize:
            return session_copy
        # Mirrors the parent's return path; SessionType is a str-enum, so the
        # stored string value compares equal to the enum member.
        if session_copy["session_type"] == SessionType.AGENT:
            return AgentSession.from_dict(session_copy)
        if session_copy["session_type"] == SessionType.TEAM:
            return TeamSession.from_dict(session_copy)
        return WorkflowSession.from_dict(session_copy)

    def upsert_sessions(
        self,
        sessions: list[Session],
        deserialize: bool | None = True,
        preserve_updated_at: bool = False,
    ) -> list[Session | dict[str, Any]]:
        if not sessions:
            return []
        results = []
        for session in sessions:
            if session is None:
                continue
            result = self.upsert_session(session, deserialize=deserialize)
            if result is not None:
                results.append(result)
        return results

    def delete_session(self, session_id: str, user_id: str | None = None) -> bool:
        session = self._sessions_by_id.get(session_id)
        if session is None:
            return False
        if user_id is not None and session.get("user_id") != user_id:
            return False
        del self._sessions_by_id[session_id]
        return True

    def delete_sessions(self, session_ids: list[str], user_id: str | None = None) -> None:
        for session_id in session_ids:
            self.delete_session(session_id, user_id=user_id)


def _session_matches(
    session_data: dict[str, Any],
    *,
    session_type: SessionType | None,
    user_id: str | None,
    component_id: str | None,
    session_name: str | None,
    start_timestamp: int | None,
    end_timestamp: int | None,
) -> bool:
    if user_id is not None and session_data.get("user_id") != user_id:
        return False
    if component_id is not None and not _component_matches(
        session_data, session_type, component_id
    ):
        return False
    if start_timestamp is not None and (session_data.get("created_at") or 0) < start_timestamp:
        return False
    if end_timestamp is not None and (session_data.get("created_at") or 0) > end_timestamp:
        return False
    if session_name is not None:
        stored_name = (session_data.get("session_data") or {}).get("session_name", "")
        if session_name.lower() not in stored_name.lower():
            return False
    if session_type is not None:
        session_type_value = (
            session_type.value if isinstance(session_type, SessionType) else session_type
        )
        if session_data.get("session_type") != session_type_value:
            return False
    return True


def _component_matches(
    session_data: dict[str, Any], session_type: SessionType | None, component_id: str
) -> bool:
    if session_type == SessionType.AGENT:
        return session_data.get("agent_id") == component_id
    if session_type == SessionType.TEAM:
        return session_data.get("team_id") == component_id
    if session_type == SessionType.WORKFLOW:
        return session_data.get("workflow_id") == component_id
    return component_id in (
        session_data.get("agent_id"),
        session_data.get("team_id"),
        session_data.get("workflow_id"),
    )
