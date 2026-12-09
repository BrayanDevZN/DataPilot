"""Runs the agents in the project's standard order."""

import asyncio
import json
from typing import Any

from script.backend.agents.analysis_agent import AnalysisAgent
from script.backend.agents.chat_agent import ChatAgent
from script.backend.agents.chat_intent_agent import ChatIntentAgent
from script.backend.agents.dashboard_general_agent import DashboardGeneralAgent
from script.backend.agents.dashboard_multi_general_agent import DashboardMultiGeneralAgent
from script.backend.agents.dashboard_multi_specific_agent import DashboardMultiSpecificAgent
from script.backend.agents.dashboard_planner_agent import DashboardPlannerAgent
from script.backend.agents.dashboard_specific_agent import DashboardSpecificAgent
from script.backend.agents.data_agent import DataAgent
from script.backend.agents.multi_analysis_agent import MultiAnalysisAgent
from script.backend.agents.tools.module import DataTools
from script.backend.exceptions import ResponseError
from script.backend.logs import logger

MAX_CHARTS = 100
MAX_JSON_ATTEMPTS = 3  # the planner may answer invalid JSON; it is asked again with the last answer and the error
MAX_ECHO = 2000
MAX_PLAN_ROUNDS = 3  # the planner is asked again when its charts come back without data
FENCE = "`" * 3


class AgentManager:
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        spark_threshold: int = 100_000,
    ) -> None:
        self._options = {"base_url": base_url, "api_key": api_key, "model": model}
        self.spark_threshold = spark_threshold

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

    async def chat(
        self, question: str, history: list[dict[str, Any]] | None = None, images: list[str] | None = None
    ) -> str:
        return await self.chat_agent.run(question, history=history, images=images)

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

    # ----- dashboard: planner -> tools (deterministic) -----

    async def dashboard(self, dataset: Any, prompt: str | None = None) -> dict[str, Any]:
        """Plans and builds the charts. The result is also the context `analysis` talks about;
        keeping it somewhere is up to the caller."""
        tools = await asyncio.to_thread(DataTools, dataset, spark_threshold=self.spark_threshold)
        schema = await asyncio.to_thread(tools.dataset_schema)

        plan, charts = await self._charts(tools, prompt, schema)

        logger.info(f"Dashboard generated ({len(charts)} charts)")
        return {
            "user_order": prompt,
            "plan": plan,
            "schema": schema,
            "charts": charts,
            "engine": tools.engine,
        }

    async def analysis(
        self,
        context: dict[str, Any],
        question: str | None = None,
        history: list[dict[str, Any]] | None = None,
    ) -> str:
        """Talks about a dashboard; `context` is what `dashboard` returned."""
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

    async def _charts(self, tools: DataTools, prompt: str | None, schema: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """Plans and runs the charts. Charts that return no data go back to the planner with the reasons,
        up to MAX_PLAN_ROUNDS; the ones that never work are dropped. Raises when none has data."""
        previous: str | None = None
        error: str | None = None
        best: tuple[dict[str, Any], list[dict[str, Any]]] | None = None

        for round_ in range(1, MAX_PLAN_ROUNDS + 1):
            plan = await self._plan(prompt, schema, previous, error)
            charts = await asyncio.to_thread(tools.execute_many, plan["charts"])
            good = [chart for chart in charts if chart["data"]]
            if best is None or len(good) > len(best[1]):
                best = (plan, good)
            failed = [chart for chart in charts if not chart["data"]]
            if not failed:
                break
            reasons = "; ".join(f"chart {chart['id']}: {chart['reason']}" for chart in failed)
            logger.warning(f"{len(failed)}/{len(charts)} charts had no data (round {round_}/{MAX_PLAN_ROUNDS}): {reasons}")
            previous = json.dumps(plan, ensure_ascii=False)[:MAX_ECHO]
            error = f"these charts returned no data: {reasons}. Use only columns that exist in the schema and valid operations"

        plan, charts = best  # type: ignore[misc]
        if not charts:
            logger.error("No chart of the plan returned data")
            raise ResponseError("build the dashboard", "no chart of the plan returned data")
        return plan, charts

    async def _plan(
        self, prompt: str | None, schema: dict[str, Any], previous: str | None = None, error: str | None = None
    ) -> dict[str, Any]:
        """Asks the planner for the plan. On invalid JSON it asks again, showing the last answer and the
        error so the model writes it another way; gives up after MAX_JSON_ATTEMPTS."""
        for attempt in range(1, MAX_JSON_ATTEMPTS + 1):
            output = await self.planner_agent.run(prompt, schema, previous=previous, error=error)
            try:
                return self._parse_plan(output)
            except json.JSONDecodeError as problem:
                previous, error = str(output)[:MAX_ECHO], f"it is not valid JSON ({problem})"
                logger.warning(f"The dashboard planner returned invalid JSON (attempt {attempt}/{MAX_JSON_ATTEMPTS})")

        logger.error("The dashboard planner kept returning invalid JSON")
        raise ResponseError("read the dashboard plan", "the planner returned invalid JSON")

    @staticmethod
    def _parse_plan(output: str) -> dict[str, Any]:
        """Raises json.JSONDecodeError when the output is not JSON."""
        text = str(output or "").strip()
        if text.startswith(FENCE):
            lines = text.splitlines()[1:]
            if lines and lines[-1].strip() == FENCE:
                lines = lines[:-1]
            text = "\n".join(lines).strip()

        plan = json.loads(text)

        charts = plan.get("charts") if isinstance(plan, dict) else None
        if not isinstance(charts, list) or not charts:
            logger.error("The dashboard planner returned no charts")
            raise ResponseError("read the dashboard plan", "the planner returned no charts")
        if len(charts) > MAX_CHARTS:
            logger.error(f"The dashboard planner returned {len(charts)} charts")
            raise ResponseError("read the dashboard plan", f"the planner returned more than {MAX_CHARTS} charts")
        return plan
