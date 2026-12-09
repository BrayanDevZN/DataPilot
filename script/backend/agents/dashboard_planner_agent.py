"""Dashboard planning agent: answers with the plan JSON of the prompt."""

from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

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
        *,
        previous: str | None = None,
        error: str | None = None,
    ) -> str:
        """`previous` and `error` are the last answer that could not be used and why (invalid JSON, charts
        that returned no data): the model sees them and is asked to answer again in another way."""
        messages: list[BaseMessage] = [
            HumanMessage(render_prompt(self.prompt, USER_PROMPT=user_prompt or "", SCHEMA=schema))
        ]
        if previous is not None:
            messages += [
                AIMessage(previous),
                HumanMessage(
                    f"Your last answer could not be used: {error}. Answer again with ONLY the JSON object of the plan: "
                    "no text before or after, no code fences, double quotes on every key and string, no trailing commas, "
                    "no comments. Write it in a different format from the last answer."
                ),
            ]
        return (await self.response(messages)).text
