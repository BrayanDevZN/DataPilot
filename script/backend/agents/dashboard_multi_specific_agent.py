"""Specific multi-chart dashboard narrative agent."""

from typing import Any

from script.backend.agents.prompts.file import get_prompts, render_prompt
from script.backend.agents.response import Response


class DashboardMultiSpecificAgent(Response):
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.4,
    ) -> None:
        super().__init__(base_url, api_key, model, temperature)
        self.prompt = get_prompts()["generator_dashboard_multi_specific"]

    async def run(
        self,
        *,
        user_prompt: str,
        plan: dict[str, Any],
        schema: dict[str, Any],
        charts: list[dict[str, Any]],
    ) -> str:
        message = await self.response(render_prompt(
            self.prompt,
            USER_PROMPT=user_prompt,
            PLAN=plan,
            SCHEMA=schema,
            CHARTS=charts,
        ))
        return message.text
