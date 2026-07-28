"""HTTP controllers exposing the chat and health endpoints."""

from litestar import Controller, get, post
from litestar.status_codes import HTTP_200_OK

from adapters.chat.service import AgentService
from adapters.http.dependencies import provide_agent_service
from adapters.http.guards import api_key_guard
from adapters.http.rate_limit import rate_limit_guard
from adapters.http.schemas import ChatRequest, ChatResponse


class ChatController(Controller):
    path = "/"
    dependencies = {"service": provide_agent_service}  # noqa: RUF012

    @post("/chat", status_code=HTTP_200_OK, guards=[api_key_guard, rate_limit_guard])
    async def chat(self, data: ChatRequest, service: AgentService) -> ChatResponse:
        result = await service.run(message=data.message, session_id=data.session_id)
        return ChatResponse(
            session_id=result.session_id,
            reply=result.reply,
            trace_id=result.trace_id or "",
        )

    @get("/health", exclude_from_auth=True, guards=[])
    async def health(self) -> dict[str, str]:
        return {"status": "ok"}
