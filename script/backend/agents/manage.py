"""Runs the agents in the project's standard order."""

import asyncio
import json
from typing import Any
from uuid import uuid4

from script.backend.agents.module import (
    AnalysisAgent,
    ChatAgent,
    ChatIntentAgent,
    DashboardGeneralAgent,
    DashboardMultiGeneralAgent,
    DashboardMultiSpecificAgent,
    DashboardPlannerAgent,
    DashboardSpecificAgent,
    DataAgent,
    MultiAnalysisAgent,
)
from script.backend.agents.tools.module import DataTools
from script.backend.exceptions import CacheOperationError, ResponseError
from script.backend.logs import logger
from script.backend.repository.cache.manage import CacheManager

CONTEXT_TTL = 30 * 60
MAX_CHARTS = 100
FENCE = "`" * 3


class AgentManager:
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        cache: CacheManager | None = None,
        spark_threshold: int = 100_000,
    ) -> None:
        self._options = {"base_url": base_url, "api_key": api_key, "model": model}
        self.spark_threshold = spark_threshold
        self.cache = cache or CacheManager()

        self.chat_agent = ChatAgent(**self._options)
        self.intent_agent = ChatIntentAgent(**self._options)
        self.planner_agent = DashboardPlannerAgent(**self._options)
        self.analysis_agent = AnalysisAgent(**self._options)
        self.multi_analysis_agent = MultiAnalysisAgent(**self._options)
        self.general_agent = DashboardGeneralAgent(**self._options)
        self.specific_agent = DashboardSpecificAgent(**self._options)
        self.multi_general_agent = DashboardMultiGeneralAgent(**self._options)
        self.multi_specific_agent = DashboardMultiSpecificAgent(**self._options)
        logger.info("Agents ready")

    def _agents(self) -> list[Any]:
        return [value for name, value in vars(self).items() if name.endswith("_agent")]

    async def aclose(self) -> None:
        """Closes the HTTP clients of every agent."""
        await asyncio.gather(*(agent.aclose() for agent in self._agents()))

    async def __aenter__(self) -> "AgentManager":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    # ----- conversation -----

    async def chat(self, question: str, history: list[dict[str, Any]] | None = None) -> str:
        return await self.chat_agent.run(question, history=history)

    async def intent(self, question: str, history: list[dict[str, Any]] | None = None) -> str:
        return await self.intent_agent.run(question, history=history)

    # ----- data question: the agent calls the data tools by itself -----

    async def data(self, dataset: Any, question: str, history: list[dict[str, Any]] | None = None) -> str:
        agent = await asyncio.to_thread(
            DataAgent, dataset, **self._options, spark_threshold=self.spark_threshold
        )
        try:
            return await agent.run(question, history=history)
        finally:
            await agent.aclose()

    # ----- dashboard: planner -> tools (deterministic) -> saved context -----

    async def dashboard(self, dataset: Any, user_id: int, prompt: str | None = None) -> dict[str, Any]:
        tools = await asyncio.to_thread(DataTools, dataset, spark_threshold=self.spark_threshold)
        schema = await asyncio.to_thread(tools.dataset_schema)

        plan = self._parse_plan(await self.planner_agent.run(prompt, schema))
        charts = await asyncio.to_thread(tools.execute_many, plan["charts"])

        analysis_id = await self._save_context({
            "user_id": user_id,
            "user_order": prompt,
            "plan": plan,
            "schema": schema,
            "charts": charts,
            "engine": tools.engine,
        })
        logger.info(f"Dashboard generated ({len(charts)} charts)")
        return {
            "analysis_id": analysis_id,
            "charts": charts,
            "user_order": prompt,
            "engine": tools.engine,
            "analysis_expires_in": CONTEXT_TTL,
        }

    async def analysis(
        self,
        analysis_id: str,
        user_id: int,
        question: str | None = None,
        history: list[dict[str, Any]] | None = None,
    ) -> str | None:
        """Talks about a generated dashboard; None when the context expired or is not the user's."""
        context = await self._load_context(analysis_id, user_id)
        if context is None:
            return None

        charts = context.get("charts") or []
        interpretation = {key: context.get(key) for key in ("plan", "schema", "user_order", "engine")}
        if len(charts) == 1:
            return await self.analysis_agent.run(
                question=question, chart=charts[0], interpretation=interpretation, history=history
            )
        return await self.multi_analysis_agent.run(
            question=question, charts=charts, interpretation=interpretation, history=history
        )

    async def multi_analysis(
        self,
        question: str | None,
        charts: list[dict[str, Any]],
        interpretation: dict[str, Any] | None = None,
        history: list[dict[str, Any]] | None = None,
    ) -> str:
        return await self.multi_analysis_agent.run(
            question=question, charts=charts, interpretation=interpretation, history=history
        )

    async def narrative(
        self,
        plan: dict[str, Any],
        schema: dict[str, Any],
        charts: list[dict[str, Any]],
        user_prompt: str | None = None,
    ) -> str:
        """Text about a dashboard: specific when the user asked for something, general otherwise;
        the single-chart prompts for one chart and the multi-chart prompts for more."""
        if len(charts) > 1:
            if user_prompt:
                return await self.multi_specific_agent.run(
                    user_prompt=user_prompt, plan=plan, schema=schema, charts=charts
                )
            return await self.multi_general_agent.run(plan=plan, schema=schema, charts=charts)
        if user_prompt:
            return await self.specific_agent.run(
                user_prompt=user_prompt, plan=plan, schema=schema, metrics=charts
            )
        return await self.general_agent.run(plan=plan, schema=schema, metrics=charts)

    # ----- plan -----

    @staticmethod
    def _parse_plan(output: str) -> dict[str, Any]:
        text = str(output or "").strip()
        if text.startswith(FENCE):
            lines = text.splitlines()[1:]
            if lines and lines[-1].strip() == FENCE:
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        try:
            plan = json.loads(text)
        except json.JSONDecodeError as error:
            logger.error("The dashboard planner returned invalid JSON")
            raise ResponseError("read the dashboard plan", "the planner returned invalid JSON") from error

        charts = plan.get("charts") if isinstance(plan, dict) else None
        if not isinstance(charts, list) or not charts:
            logger.error("The dashboard planner returned no charts")
            raise ResponseError("read the dashboard plan", "the planner returned no charts")
        if len(charts) > MAX_CHARTS:
            logger.error(f"The dashboard planner returned {len(charts)} charts")
            raise ResponseError("read the dashboard plan", f"the planner returned more than {MAX_CHARTS} charts")
        return plan

    # ----- context of a generated dashboard (cache, 30 min) -----

    @staticmethod
    def _context_key(analysis_id: str) -> str:
        return f"dashboard_analysis:{analysis_id}"

    async def _save_context(self, context: dict[str, Any]) -> str | None:
        analysis_id = str(uuid4())
        try:
            await self.cache.operations.set_key(
                self._context_key(analysis_id),
                json.dumps(context, ensure_ascii=False, default=str),
                ex=CONTEXT_TTL,
            )
        except CacheOperationError:
            logger.warning("Dashboard context not saved; it cannot be analyzed later")
            return None
        return analysis_id

    async def _load_context(self, analysis_id: str, user_id: int) -> dict[str, Any] | None:
        try:
            raw = await self.cache.operations.get_key(self._context_key(analysis_id))
        except CacheOperationError:
            logger.warning("Dashboard context not read")
            return None
        if raw is None:
            logger.info("Dashboard context not found or expired")
            return None
        try:
            context = json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            logger.error("Dashboard context is corrupted")
            return None
        if context.get("user_id") != user_id:
            logger.warning("Dashboard context belongs to another user")
            return None
        return context
