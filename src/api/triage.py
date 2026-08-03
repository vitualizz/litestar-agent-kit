"""HTTP controller exposing the triage endpoint."""

from litestar import Controller, post
from litestar.status_codes import HTTP_200_OK

from api.dependencies import make_agent_service_provider
from api.guards import api_key_guard
from api.rate_limit import make_rate_limit_guard
from core_agents.triage.schemas import TriageRequest, TriageResponse
from core_agents.triage.service import TriageService

TRIAGE_AGENT_NAME = "triage"


class TriageController(Controller):
    path = "/"
    dependencies = {"service": make_agent_service_provider(TRIAGE_AGENT_NAME)}  # noqa: RUF012

    @post(
        "/triage",
        status_code=HTTP_200_OK,
        guards=[api_key_guard, make_rate_limit_guard(TRIAGE_AGENT_NAME)],
    )
    async def triage(self, data: TriageRequest, service: TriageService) -> TriageResponse:
        result = await service.run(ticket=data.ticket, ticket_id=data.ticket_id)
        return TriageResponse(
            ticket_id=result.ticket_id,
            category=result.category,
            severity=result.severity,
            summary=result.summary,
            trace_id=result.trace_id or "",
        )
