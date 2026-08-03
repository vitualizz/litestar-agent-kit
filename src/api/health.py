"""HTTP controller exposing the health endpoint.

Owned by no agent: it is registered by `app.plugin.AppPlugin` OUTSIDE the
`for definition in AGENTS` loop, so it stays reachable even if the agent
registry is empty or every agent fails to wire. Imports nothing from `app` or
`core_agents` — the layer order (`app > api > core_agents > engine`) forbids
`api` from importing upward.
"""

from litestar import Controller, get


class HealthController(Controller):
    path = "/"

    @get("/health", exclude_from_auth=True, guards=[])
    async def health(self) -> dict[str, str]:
        return {"status": "ok"}
