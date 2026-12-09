"""Chat intent interpreter agent: answers with the intent JSON of the prompt."""

from typing import Any

from script.backend.agents.prompts.file import get_prompts, render_prompt
from script.backend.agents.response import Response


class ChatIntentAgent(Response):
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.0,
    ) -> None:
        super().__init__(base_url, api_key, model, temperature)
        self.prompt = get_prompts()["interpreter_chat"]

    async def run(
        self,
        question: str,
        *,
        history: list[dict[str, Any]] | None = None,
    ) -> str:
        message = await self.response(render_prompt(
            self.prompt,
            QUESTION=question,
            HISTORY=history or [],
        ))
        return message.text
