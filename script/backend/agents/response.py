"""Talks to a chat model through LangChain.

With a base_url it uses an OpenAI-compatible server (Qwen by default). Without one the model
runs inside this process with Hugging Face transformers (`requirements.txt`)."""

import asyncio
import threading
from collections.abc import Sequence
from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI

from script.backend.exceptions import ResponseError
from script.backend.logs import logger

DEFAULT_MODEL = "qwen-plus"
LOCAL_MAX_NEW_TOKENS = 1024

# Local weights are loaded once per model id and shared by every Response (the manager has one per
# agent); only the small generation pipeline around them is made per Response.
_WEIGHTS: dict[str, tuple[Any, Any]] = {}
_WEIGHTS_LOCK = threading.Lock()


def _local_weights(model_id: str) -> tuple[Any, Any]:
    """(model, tokenizer) of a Hugging Face model; blocking: downloads the first time."""
    with _WEIGHTS_LOCK:
        if model_id not in _WEIGHTS:
            from transformers import AutoModelForCausalLM, AutoTokenizer

            logger.info(f"Loading local model '{model_id}' (this can take a while)...")
            tokenizer = AutoTokenizer.from_pretrained(model_id)
            model = AutoModelForCausalLM.from_pretrained(model_id, device_map="auto", torch_dtype="auto")
            _WEIGHTS[model_id] = (model, tokenizer)
        return _WEIGHTS[model_id]


class Response:
    """base_url, api_key and model are optional.

    model=None uses DEFAULT_MODEL ("qwen-plus"), with or without a base_url.
    With a base_url the model is served by an OpenAI-compatible server (api_key=None falls back
    to OPENAI_API_KEY). Without a base_url `model` is a Hugging Face id that runs in this process. It is loaded on the first call, not at start-up, so the server starts fast
    and without the local libraries; the local model does not see images."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        temperature: float = 0.2,
    ) -> None:
        self.local = not (base_url or "").strip()
        self.model = model or DEFAULT_MODEL
        self._temperature = temperature
        self._llm_model: BaseChatModel | None = None
        self._load_lock = asyncio.Lock()
        self._tools: list[BaseTool] = []
        self._runnable: Any = None

        if self.local:
            logger.info(f"No base url; '{self.model}' will run locally with transformers on first use")
            return
        try:
            self._llm_model = ChatOpenAI(
                model=self.model,
                base_url=base_url,
                api_key=api_key,
                temperature=temperature,
            )
        except Exception as error:
            logger.error(f"Failed to set up the model '{self.model}' ({type(error).__name__})")
            raise ResponseError("set up the model", "check the api key and the base url") from error
        self._runnable = self._llm_model
        logger.info(f"Model ready: {self.model}")

    @property
    def _llm(self) -> BaseChatModel:
        if self._llm_model is None:
            raise ResponseError("use the model", "the local model is not loaded yet")
        return self._llm_model

    def _load_local(self) -> BaseChatModel:
        """Downloads (first time) and loads the model in memory; blocking, run it in a thread."""
        try:
            from langchain_huggingface import ChatHuggingFace, HuggingFacePipeline
        except ImportError as error:
            logger.error("Local model libraries are not installed")
            raise ResponseError(
                "load the local model", "install the libraries with: pip install -r requirements.txt"
            ) from error
        try:
            from transformers import pipeline as make_pipeline

            model, tokenizer = _local_weights(self.model)
            generator = make_pipeline("text-generation", model=model, tokenizer=tokenizer)
            llm = HuggingFacePipeline(
                pipeline=generator,
                pipeline_kwargs={
                    "max_new_tokens": LOCAL_MAX_NEW_TOKENS,
                    "do_sample": self._temperature > 0,
                    **({"temperature": self._temperature} if self._temperature > 0 else {}),
                    "return_full_text": False,
                },
            )
            chat = ChatHuggingFace(llm=llm, model_id=self.model)
        except Exception as error:
            logger.error(f"Failed to load the local model '{self.model}' ({type(error).__name__})")
            raise ResponseError("load the local model", "check the model id, the memory and the disk") from error
        logger.success(f"Local model ready: {self.model}")
        return chat

    async def _ready(self) -> Any:
        """The runnable to call; the local model is loaded here, once."""
        if self._runnable is None:
            async with self._load_lock:
                if self._runnable is None:
                    self._llm_model = await asyncio.to_thread(self._load_local)
                    self._runnable = self._bind(self._tools) if self._tools else self._llm_model
        return self._runnable

    def _bind(self, tools: list[BaseTool]) -> Any:
        try:
            return self._llm.bind_tools(tools)
        except Exception as error:
            logger.error(f"Failed to add tools ({type(error).__name__})")
            raise ResponseError("add the tools", "the model rejected them") from error

    async def aclose(self) -> None:
        """Closes the HTTP client of the model; safe to call more than once."""
        client = getattr(self._llm_model, "root_async_client", None)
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
        if self._llm_model is not None:  # a local model not loaded yet gets its tools when it loads
            self._runnable = self._bind(merged)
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
            runnable = await self._ready()
            if self.local:
                # HuggingFacePipeline has no async generation: run the sync call in a thread
                answer = await asyncio.to_thread(runnable.invoke, messages)
            else:
                answer = await runnable.ainvoke(messages)
        except ResponseError:
            raise
        except Exception as error:
            logger.error(f"Failed to get a response from '{self.model}' ({type(error).__name__})")
            raise ResponseError("get a response", "the model call failed") from error
        logger.info(f"Response received from '{self.model}' ({len(answer.tool_calls)} tool calls)")
        return answer
