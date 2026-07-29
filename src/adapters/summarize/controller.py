"""HTTP controller exposing the summarize endpoint."""

from litestar import Controller, post
from litestar.status_codes import HTTP_200_OK

from adapters.http.dependencies import make_agent_service_provider
from adapters.http.guards import api_key_guard
from adapters.http.rate_limit import make_rate_limit_guard
from adapters.summarize.schemas import SummarizeRequest, SummarizeResponse
from adapters.summarize.service import SummarizeService

SUMMARIZE_AGENT_NAME = "summarize"


class SummarizeController(Controller):
    path = "/"
    dependencies = {"service": make_agent_service_provider(SUMMARIZE_AGENT_NAME)}  # noqa: RUF012

    @post(
        "/summarize",
        status_code=HTTP_200_OK,
        guards=[api_key_guard, make_rate_limit_guard(SUMMARIZE_AGENT_NAME)],
    )
    async def summarize(
        self, data: SummarizeRequest, service: SummarizeService
    ) -> SummarizeResponse:
        result = await service.run(document=data.document, document_id=data.document_id)
        return SummarizeResponse(
            document_id=result.document_id,
            summary=result.summary,
            trace_id=result.trace_id or "",
        )
