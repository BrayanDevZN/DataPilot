"""Run: python tests/integration/agents.py

Talks to the local LM Studio server with the Qwen model that is loaded there.
Needs LM Studio running (local server on) with the model loaded.

A test fails only on a real error (an exception, a server that cannot be reached, a context
that was not saved). What the model says or does is never asserted: a small model that answers
badly, or does not call a tool, is only reported as a note on stderr.
Override with LMSTUDIO_URL and LMSTUDIO_MODEL.
"""

import json
import os
import sys
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import fakeredis
from langchain_core.messages import AIMessage

from script.backend.agents.module import (
    AgentManager,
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
    Response,
)
from script.backend.repository.cache.operations.redis import RedisOperations
from script.backend.exceptions import ResponseError

BASE_URL = os.environ.get("LMSTUDIO_URL", "http://localhost:1234/v1")
MODEL = os.environ.get("LMSTUDIO_MODEL", "qwen2.5-vl-3b-instruct")
OPTIONS = {"base_url": BASE_URL, "api_key": "lm-studio", "model": MODEL}

ROWS = [
    {"categoria": "Eletronicos", "regiao": "Norte", "vendas": 100, "mes": "2024-01-10"},
    {"categoria": "Eletronicos", "regiao": "Sul", "vendas": 200, "mes": "2024-02-10"},
    {"categoria": "Livros", "regiao": "Norte", "vendas": 50, "mes": "2024-01-15"},
    {"categoria": "Livros", "regiao": "Sul", "vendas": 70, "mes": "2024-03-15"},
    {"categoria": "Roupas", "regiao": "Norte", "vendas": 30, "mes": "2024-02-20"},
    {"categoria": "Roupas", "regiao": "Sul", "vendas": 90, "mes": "2024-03-25"},
]
HISTORY = [{"role": "user", "content": "Olá"}, {"role": "assistant", "content": "Olá! Como posso ajudar?"}]
CHART = {
    "title": "Vendas por categoria",
    "operation": "groupby",
    "data": [{"categoria": "Eletronicos", "vendas": 300}, {"categoria": "Livros", "vendas": 120}, {"categoria": "Roupas", "vendas": 120}],
}
PLAN = {"dataset_type": "vendas", "analysis_type": "general", "charts": [CHART]}
SCHEMA = {"columns": ["categoria", "regiao", "vendas", "mes"], "numeric_columns": ["vendas"]}


def setUpModule() -> None:
    """Fails (does not skip) when LM Studio is not running or the model is not loaded."""
    try:
        with urllib.request.urlopen(f"{BASE_URL}/models", timeout=5) as reply:
            loaded = [item["id"] for item in json.load(reply)["data"]]
    except Exception as error:
        raise RuntimeError(f"LM Studio is not reachable at {BASE_URL} ({type(error).__name__})") from error
    if MODEL not in loaded:
        raise RuntimeError(f"Model '{MODEL}' is not loaded in LM Studio; loaded: {loaded}")


def note(message: str) -> None:
    print(f"\n  [nota] {message}", file=sys.stderr)


def find_json(text: str) -> dict | None:
    """The first JSON object in a model answer (models like to wrap it in code fences or prose)."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None


class StubCache:
    def __init__(self) -> None:
        self.operations = RedisOperations(fakeredis.FakeAsyncRedis(decode_responses=True))


class LiveCase(unittest.IsolatedAsyncioTestCase):
    """Closes the HTTP clients of everything created with `use` when the test ends."""

    def use(self, agent):
        self.addAsyncCleanup(agent.aclose)
        return agent

    def check_text(self, name: str, output: object) -> None:
        self.assertIsInstance(output, str)
        if not output.strip():
            note(f"{name}: the model answered with an empty text")


class ResponseTests(LiveCase):
    async def test_response_to_text(self) -> None:
        answer = await self.use(Response(temperature=0, **OPTIONS)).response("Responda em uma frase: qual a capital da França?")

        self.assertIsInstance(answer, AIMessage)
        self.check_text("response", answer.text)

    async def test_response_to_messages(self) -> None:
        from langchain_core.messages import HumanMessage

        answer = await self.use(Response(temperature=0, **OPTIONS)).response([
            HumanMessage("Meu nome é Brayan."),
            AIMessage("Prazer, Brayan!"),
            HumanMessage("Qual é o meu nome? Responda só o nome."),
        ])

        self.assertIsInstance(answer, AIMessage)
        self.check_text("response", answer.text)

    async def test_a_model_with_tools_answers(self) -> None:
        from langchain_core.tools import tool

        @tool
        def soma(a: int, b: int) -> int:
            """Soma dois números inteiros."""
            return a + b

        response = self.use(Response(temperature=0, **OPTIONS))
        response.add_tools(soma)

        answer = await response.response("Use a ferramenta soma para calcular 17 + 25.")

        self.assertIsInstance(answer, AIMessage)
        if answer.tool_calls:
            note(f"the model asked for: {[(c['name'], c['args']) for c in answer.tool_calls]}")
        else:
            note("the model did not ask for the tool (it answered with text)")

    async def test_unreachable_server_raises(self) -> None:
        from script.backend.exceptions import ResponseError

        response = self.use(Response(base_url="http://localhost:1/v1", api_key="x", model=MODEL))

        with self.assertRaises(ResponseError):
            await response.response("oi")


class AgentsTests(LiveCase):
    async def test_chat(self) -> None:
        output = await self.use(ChatAgent(**OPTIONS)).run("Explique em uma frase o que é margem bruta.", history=HISTORY)

        self.check_text("chat", output)

    async def test_chat_intent(self) -> None:
        output = await self.use(ChatIntentAgent(**OPTIONS)).run("Oi, tudo bem?", history=HISTORY)

        self.check_text("chat_intent", output)
        if find_json(output) is None:
            note("chat_intent: the answer has no JSON object")

    async def test_dashboard_planner(self) -> None:
        output = await self.use(DashboardPlannerAgent(**OPTIONS)).run("Quero ver as vendas por categoria", SCHEMA)

        self.check_text("planner", output)
        try:
            AgentManager._parse_plan(output)
        except Exception as error:
            note(f"planner: the answer is not a usable plan ({type(error).__name__})")

    async def test_analysis_agents(self) -> None:
        cases = {
            "analysis": self.use(AnalysisAgent(**OPTIONS)).run(
                question="Qual categoria vendeu mais?", chart=CHART, interpretation=PLAN, history=HISTORY
            ),
            "multi_analysis": self.use(MultiAnalysisAgent(**OPTIONS)).run(
                question="Qual categoria vendeu mais?", charts=[CHART], interpretation=PLAN, history=HISTORY
            ),
        }
        for name, call in cases.items():
            with self.subTest(agent=name):
                self.check_text(name, await call)

    async def test_dashboard_narrative_agents(self) -> None:
        cases = {
            "general": self.use(DashboardGeneralAgent(**OPTIONS)).run(plan=PLAN, schema=SCHEMA, metrics=[CHART]),
            "specific": self.use(DashboardSpecificAgent(**OPTIONS)).run(
                user_prompt="Foque em eletrônicos", plan=PLAN, schema=SCHEMA, metrics=[CHART]
            ),
            "multi_general": self.use(DashboardMultiGeneralAgent(**OPTIONS)).run(plan=PLAN, schema=SCHEMA, charts=[CHART]),
            "multi_specific": self.use(DashboardMultiSpecificAgent(**OPTIONS)).run(
                user_prompt="Foque em eletrônicos", plan=PLAN, schema=SCHEMA, charts=[CHART]
            ),
        }
        for name, call in cases.items():
            with self.subTest(agent=name):
                self.check_text(name, await call)


class DataAgentTests(LiveCase):
    async def test_the_agent_runs_with_the_tool(self) -> None:
        agent = self.use(DataAgent(ROWS, temperature=0, **OPTIONS))
        calls: list[dict] = []
        execute = agent.data_tools.execute

        def spy(plan: dict) -> list[dict]:
            calls.append(plan)
            return execute(plan)

        agent.data_tools.execute = spy

        answer = await agent.run("Qual o total de vendas da categoria Eletronicos?")

        self.check_text("data_agent", answer)
        note(f"data_agent: {len(calls)} tool call(s); the right answer is 300; answered: {answer.strip()[:120]!r}")

    async def test_the_agent_runs_with_history(self) -> None:
        agent = self.use(DataAgent(ROWS, temperature=0, **OPTIONS))

        self.check_text("data_agent", await agent.run("Quantas linhas de vendas existem?", history=HISTORY))


class ManagerTests(LiveCase):
    async def test_dashboard_then_analysis(self) -> None:
        manager = self.use(AgentManager(cache=StubCache(), **OPTIONS))

        try:
            result = await manager.dashboard(ROWS, user_id=1, prompt="Vendas por categoria")
        except ResponseError as error:
            note(f"dashboard: the model did not return a usable plan, so the analysis step was skipped ({error.reason})")
            return

        self.assertTrue(result["analysis_id"], "the dashboard context was not saved")
        if not any(chart["data"] for chart in result["charts"]):
            note("dashboard: no chart came back with data")

        output = await manager.analysis(result["analysis_id"], 1, "Qual gráfico é o mais importante?")

        self.assertIsNotNone(output, "the saved dashboard context was not found")
        self.check_text("analysis", output)

    async def test_chat_and_intent(self) -> None:
        manager = self.use(AgentManager(cache=StubCache(), **OPTIONS))

        self.check_text("chat", await manager.chat("Olá!"))
        self.check_text("intent", await manager.intent("Olá!"))

    async def test_data(self) -> None:
        manager = self.use(AgentManager(cache=StubCache(), **OPTIONS))

        self.check_text("data", await manager.data(ROWS, "Qual categoria vendeu mais?"))


if __name__ == "__main__":
    unittest.main(verbosity=2, failfast=True)
