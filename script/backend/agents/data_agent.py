"""Data analysis agent: answers questions by calling the `analyze_data` tool."""

import json
from typing import Any

from langchain_core.messages import BaseMessage, HumanMessage, ToolMessage

from script.backend.agents.prompts.file import get_prompts, render_prompt
from script.backend.agents.response import Response
from script.backend.agents.tools.module import DataTools, make_analyze_tool
from script.backend.exceptions import ResponseError
from script.backend.logs import logger


class DataAgent(Response):
    def __init__(
        self,
        data: Any,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
        *,
        spark_threshold: int = 100_000,
        max_tool_rounds: int = 8,
    ) -> None:
        super().__init__(base_url, api_key, model, temperature)
        self.prompt = get_prompts()["interpreter_analysis"]
        self.max_tool_rounds = max_tool_rounds
        self.data_tools = DataTools(data, spark_threshold=spark_threshold)
        self.add_tools(make_analyze_tool(self.data_tools))

    async def run(self, question: str, *, history: list[dict[str, Any]] | None = None) -> str:
        columns = self.data_tools.dataset_schema()["columns"]
        prompt = render_prompt(
            self.prompt,
            QUESTION=question,
            COLUMNS=columns,
            UNIQUE_VALUES=self.data_tools.unique_values(columns, limit=12),
            HISTORY=history or [],
        )
        messages: list[BaseMessage] = [HumanMessage(prompt)]
        tools = {tool.name: tool for tool in self.tools}

        for _ in range(self.max_tool_rounds):
            answer = await self.response(messages)
            if not answer.tool_calls:
                return answer.text
            messages.append(answer)
            for call in answer.tool_calls:
                tool = tools.get(call["name"])
                if tool is None:
                    content = json.dumps({"error": f"unknown tool '{call['name']}'"})
                    messages.append(ToolMessage(content, tool_call_id=call["id"]))
                    continue
                messages.append(await tool.ainvoke(call))

        logger.error(f"The agent used more than {self.max_tool_rounds} tool rounds")
        raise ResponseError("answer the question", "too many tool rounds")
