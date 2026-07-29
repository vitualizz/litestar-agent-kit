"""HTTP controllers exposing the chat and health endpoints."""

from litestar import Controller, get, post
from litestar.status_codes import HTTP_200_OK

from adapters.chat.schemas import ChatRequest, ChatResponse
from adapters.chat.service import AgentService
from adapters.http.dependencies import make_agent_service_provider
from adapters.http.guards import api_key_guard
from adapters.http.rate_limit import make_rate_limit_guard

CHAT_AGENT_NAME = "chat"


class ChatController(Controller):
    path = "/"
    dependencies = {"service": make_agent_service_provider(CHAT_AGENT_NAME)}  # noqa: RUF012

    @post(
        "/chat",
        status_code=HTTP_200_OK,
        guards=[api_key_guard, make_rate_limit_guard(CHAT_AGENT_NAME)],
    )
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
