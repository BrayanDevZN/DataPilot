"""Talks to an OpenAI-compatible chat model (Qwen by default) through LangChain."""

from collections.abc import Sequence
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI

from script.backend.exceptions import ResponseError
from script.backend.logs import logger

DEFAULT_MODEL = "qwen-plus"


class Response:
    """base_url, api_key and model are optional.

    model=None uses a Qwen model; base_url/api_key=None fall back to the
    OPENAI_BASE_URL / OPENAI_API_KEY environment variables."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
    ) -> None:
        self.model = model or DEFAULT_MODEL
        self._llm: BaseChatModel
        try:
            self._llm = ChatOpenAI(
                model=self.model,
                base_url=base_url,
                api_key=api_key,
                temperature=temperature,
            )
        except Exception as error:
            logger.error(f"Failed to set up the model '{self.model}' ({type(error).__name__})")
            raise ResponseError("set up the model", "check the api key and the base url") from error
        self._tools: list[BaseTool] = []
        self._runnable: Any = self._llm
        logger.info(f"Model ready: {self.model}")

    async def aclose(self) -> None:
        """Closes the HTTP client of the model; safe to call more than once."""
        client = getattr(self._llm, "root_async_client", None)
        if client is None:
            return
        try:
            await client.close()
        except Exception as error:
            logger.warning(f"Failed to close the model client ({type(error).__name__})")

    async def __aenter__(self) -> "Response":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    @property
    def tools(self) -> list[BaseTool]:
        return list(self._tools)

    def add_tools(self, tools: BaseTool | Sequence[BaseTool]) -> None:
        """Adds tools the model may call; tools with an existing name are replaced."""
        if isinstance(tools, BaseTool):
            new = [tools]
        elif isinstance(tools, (list, tuple)):
            new = list(tools)
        else:
            new = []
        if not new or not all(isinstance(tool, BaseTool) for tool in new):
            logger.error("Failed to add tools (expected LangChain tools)")
            raise ResponseError("add the tools", "expected one or more LangChain tools")
        names = {tool.name for tool in new}
        merged = [tool for tool in self._tools if tool.name not in names] + new
        try:
            self._runnable = self._llm.bind_tools(merged)
        except Exception as error:
            logger.error(f"Failed to add tools ({type(error).__name__})")
            raise ResponseError("add the tools", "the model rejected them") from error
        self._tools = merged
        logger.info(f"Tools available: {', '.join(tool.name for tool in merged)}")

    async def response(self, prompt: str | Sequence[BaseMessage]) -> AIMessage:
        """One model call. With tools, the answer may carry `tool_calls` instead of text."""
        if isinstance(prompt, str):
            if not prompt.strip():
                logger.error("Failed to get a response (empty prompt)")
                raise ResponseError("get a response", "the prompt is empty")
            messages: list[BaseMessage] = [HumanMessage(prompt)]
        elif isinstance(prompt, (list, tuple)) and prompt and all(isinstance(message, BaseMessage) for message in prompt):
            messages = list(prompt)
        else:
            logger.error("Failed to get a response (invalid prompt)")
            raise ResponseError("get a response", "the prompt must be text or a list of messages")

        try:
            answer = await self._runnable.ainvoke(messages)
        except Exception as error:
            logger.error(f"Failed to get a response from '{self.model}' ({type(error).__name__})")
            raise ResponseError("get a response", "the model call failed") from error
        logger.info(f"Response received from '{self.model}' ({len(answer.tool_calls)} tool calls)")
        return answer
