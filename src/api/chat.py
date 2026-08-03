"""HTTP controller exposing the chat endpoint."""

from litestar import Controller, post
from litestar.status_codes import HTTP_200_OK

from api.dependencies import make_agent_service_provider
from api.guards import api_key_guard
from api.rate_limit import make_rate_limit_guard
from core_agents.chat.schemas import ChatRequest, ChatResponse
from core_agents.chat.service import AgentService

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
