"""Dashboard planning agent: answers with the plan JSON of the prompt."""

from typing import Any

from script.backend.agents.prompts.file import get_prompts, render_prompt
from script.backend.agents.response import Response


class DashboardPlannerAgent(Response):
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
    ) -> None:
        super().__init__(base_url, api_key, model, temperature)
        self.prompt = get_prompts()["interpreter_dashboard_plan"]

    async def run(
        self,
        user_prompt: str | None,
        schema: dict[str, Any],
    ) -> str:
        message = await self.response(render_prompt(
            self.prompt,
            USER_PROMPT=user_prompt or "",
            SCHEMA=schema,
        ))
        return message.text
