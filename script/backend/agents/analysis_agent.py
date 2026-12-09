"""Single-result analysis agent."""

from typing import Any

from script.backend.agents.prompts.file import get_prompts, render_prompt
from script.backend.agents.response import Response


class AnalysisAgent(Response):
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.4,
    ) -> None:
        super().__init__(base_url, api_key, model, temperature)
        self.prompt = get_prompts()["generator_analysis"]

    async def run(
        self,
        *,
        question: str | None,
        chart: dict[str, Any] | None,
        interpretation: dict[str, Any] | None = None,
        history: list[dict[str, Any]] | None = None,
    ) -> str:
        message = await self.response(render_prompt(
            self.prompt,
            QUESTION=question or "",
            CHART=chart,
            INTERPRETATION=interpretation,
            HISTORY=history or [],
        ))
        return message.text
