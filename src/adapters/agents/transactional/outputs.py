"""Structured output schemas for the transactional engine.

Each field name here IS the key services read from `AgentResult.output`
(`SummaryOutput.summary` -> `output["summary"]`), so renaming a field is an API
change for the service layer, not a private refactor.
"""

from pydantic import BaseModel


class SummaryOutput(BaseModel):
    """The summarize agent's structured result."""

    summary: str
