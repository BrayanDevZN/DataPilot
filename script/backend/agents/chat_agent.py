"""General conversational agent."""

from typing import Any

from langchain_core.messages import HumanMessage

from script.backend.agents.prompts.file import get_prompts, render_prompt
from script.backend.agents.response import Response


class ChatAgent(Response):
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.7,
    ) -> None:
        super().__init__(base_url, api_key, model, temperature)
        self.prompt = get_prompts()["generator_chat"]

    async def run(
        self,
        question: str,
        *,
        history: list[dict[str, Any]] | None = None,
        images: list[str] | None = None,
    ) -> str:
        """`images` are data URLs of pictures the user attached; the model (it must see images) looks at them."""
        prompt = render_prompt(
            self.prompt,
            QUESTION=question,
            HISTORY=history or [],
        )
        if not images:
            return (await self.response(prompt)).text

        content: list[str | dict[str, Any]] = [{"type": "text", "text": prompt}]
        content += [{"type": "image_url", "image_url": {"url": image}} for image in images]
        return (await self.response([HumanMessage(content=content)])).text
