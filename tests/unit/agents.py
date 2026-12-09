"""Run: python -m tests.unit.agents

Tests the agents without any server: the chat model is replaced by a scripted fake, so no URL,
API key or loaded model is needed. The fake records every prompt it receives, which lets the
tests check what each agent sends and what it does with the answer.
"""

import json
from typing import Any
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool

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
from script.backend.agents.response import DEFAULT_MODEL
from script.backend.agents.prompts.file import get_prompts, render_prompt
from script.backend.exceptions import ResponseError
from script.backend.agents.manage import MAX_JSON_ATTEMPTS

REAL_LOAD_LOCAL = Response._load_local  # before any test replaces it with a fake

ROWS = [
    {"categoria": "Eletronicos", "regiao": "Norte", "vendas": 100, "mes": "2024-01-10"},
    {"categoria": "Eletronicos", "regiao": "Sul", "vendas": 200, "mes": "2024-02-10"},
    {"categoria": "Livros", "regiao": "Norte", "vendas": 50, "mes": "2024-01-15"},
    {"categoria": "Livros", "regiao": "Sul", "vendas": 70, "mes": "2024-03-15"},
    {"categoria": "Roupas", "regiao": "Norte", "vendas": 30, "mes": "2024-02-20"},
    {"categoria": "Roupas", "regiao": "Sul", "vendas": 90, "mes": "2024-03-25"},
]
HISTORY = [{"role": "user", "content": "Olá"}, {"role": "assistant", "content": "Olá! Como posso ajudar?"}]
CHART = {"title": "Vendas por categoria", "operation": "groupby", "data": [{"categoria": "Eletronicos", "vendas": 300}]}
PLAN = {"dataset_type": "vendas", "analysis_type": "general", "charts": [CHART]}
SCHEMA = {"columns": ["categoria", "regiao", "vendas", "mes"], "numeric_columns": ["vendas"]}
SALES_BY_CATEGORY = {"operation": "groupby", "group_by": ["categoria"], "metric": ["vendas"], "aggregation": ["sum"]}
DASHBOARD_PLAN = {"dataset_type": "vendas", "charts": [SALES_BY_CATEGORY, {"operation": "count", "group_by": ["regiao"]}]}


class FakeChat(BaseChatModel):
    """A chat model that answers from a script instead of calling a server."""

    model_name: str = "fake"
    script: Any = None
    seen: Any = None
    tools_bound: bool = False

    @property
    def _llm_type(self) -> str:
        return "fake"

    def bind_tools(self, tools, **kwargs):
        return self.model_copy(update={"tools_bound": True})

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        self.seen.append(list(messages))
        if not self.script:
            raise RuntimeError("the fake model has no more answers")
        answer = self.script.pop(0)
        if isinstance(answer, Exception):
            raise answer
        message = answer if isinstance(answer, AIMessage) else AIMessage(content=answer)
        return ChatResult(generations=[ChatGeneration(message=message)])


def tool_call(arguments: dict, name: str = "analyze_data", call_id: str = "call-1") -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": arguments, "id": call_id, "type": "tool_call"}])


def prompt_text(messages: list) -> str:
    return "\n".join(str(message.content) for message in messages)


class FakeModelCase(unittest.IsolatedAsyncioTestCase):
    """Replaces the model of every agent with a FakeChat that answers with `self.say(...)`."""

    def setUp(self) -> None:
        self.script: list = []
        self.seen: list = []
        patcher = mock.patch(
            "script.backend.agents.response.ChatOpenAI",
            lambda **options: FakeChat(model_name=options["model"], script=self.script, seen=self.seen),
        )
        patcher.start()
        self.addCleanup(patcher.stop)
        # no base url means a local model: the load is replaced by the same fake
        local = mock.patch.object(
            Response,
            "_load_local",
            lambda response: FakeChat(model_name=response.model, script=self.script, seen=self.seen),
        )
        local.start()
        self.addCleanup(local.stop)

    def say(self, *answers) -> None:
        self.script.extend(answers)

    def sent(self, call: int = -1) -> str:
        return prompt_text(self.seen[call])


class ResponseTests(FakeModelCase):
    async def test_the_default_model_is_qwen(self) -> None:
        self.assertTrue(Response(base_url="http://test/v1").model.startswith("qwen"))
        self.assertEqual(Response(base_url="http://test/v1", model="outro").model, "outro")

    async def test_without_a_base_url_the_model_is_local_and_loads_on_first_use(self) -> None:
        response = Response()
        self.assertTrue(response.local)
        self.assertEqual(response.model, DEFAULT_MODEL)
        self.assertIsNone(response._llm_model)

        self.say("Paris")
        await response.response("capital?")

        self.assertIsNotNone(response._llm_model)
        self.assertFalse(Response(base_url="http://test/v1").local)

    async def test_local_tools_are_bound_when_the_model_loads(self) -> None:
        @tool
        def soma(a: int, b: int) -> int:
            """Soma dois números."""
            return a + b

        self.say(tool_call({"a": 1, "b": 2}, name="soma"))
        response = Response()
        response.add_tools(soma)

        answer = await response.response("1 + 2")

        self.assertEqual(answer.tool_calls[0]["name"], "soma")
        self.assertTrue(response._runnable.tools_bound)

    async def test_missing_local_libraries_raise_a_clear_error(self) -> None:
        with mock.patch.object(Response, "_load_local", REAL_LOAD_LOCAL):
            with mock.patch.dict("sys.modules", {"langchain_huggingface": None}):
                with self.assertRaises(ResponseError) as context:
                    await Response().response("oi")

        self.assertIn("requirements-local", str(context.exception))

    async def test_text_prompt(self) -> None:
        self.say("Paris")

        answer = await Response().response("Qual a capital da França?")

        self.assertIsInstance(answer, AIMessage)
        self.assertEqual(answer.text, "Paris")
        self.assertIn("capital da França", self.sent())

    async def test_message_prompt(self) -> None:
        self.say("Brayan")

        answer = await Response().response([HumanMessage("Meu nome é Brayan."), AIMessage("Prazer!"), HumanMessage("Qual?")])

        self.assertEqual(answer.text, "Brayan")
        self.assertEqual(len(self.seen[0]), 3)

    async def test_invalid_prompts_raise(self) -> None:
        response = Response()
        for prompt in ("", "   ", [], None, 5, ["texto"]):
            with self.subTest(prompt=prompt), self.assertRaises(ResponseError):
                await response.response(prompt)
        self.assertEqual(self.seen, [])

    async def test_a_failing_model_raises_with_the_cause(self) -> None:
        self.say(ConnectionError("down"))

        with self.assertRaises(ResponseError) as context:
            await Response().response("oi")

        self.assertIsInstance(context.exception.__cause__, ConnectionError)

    async def test_tools_are_added_and_replaced_by_name(self) -> None:
        @tool
        def soma(a: int, b: int) -> int:
            """Soma dois números."""
            return a + b

        @tool("soma")
        def soma_nova(a: int, b: int) -> int:
            """Outra soma."""
            return a + b

        response = Response()
        self.assertEqual(response.tools, [])
        response.add_tools(soma)
        response.add_tools([soma_nova])

        self.assertEqual([item.name for item in response.tools], ["soma"])
        self.assertEqual(response.tools[0].description, "Outra soma.")

    async def test_invalid_tools_raise(self) -> None:
        for tools in (None, [], "soma", [lambda: 1], 5):
            with self.subTest(tools=tools), self.assertRaises(ResponseError):
                Response().add_tools(tools)

    async def test_tool_calls_come_back_in_the_answer(self) -> None:
        @tool
        def soma(a: int, b: int) -> int:
            """Soma dois números."""
            return a + b

        self.say(tool_call({"a": 17, "b": 25}, name="soma"))
        response = Response()
        response.add_tools(soma)

        answer = await response.response("17 + 25")

        self.assertEqual([(c["name"], c["args"]) for c in answer.tool_calls], [("soma", {"a": 17, "b": 25})])

    async def test_a_model_that_cannot_use_tools_raises(self) -> None:
        @tool
        def soma(a: int) -> int:
            """x"""
            return a

        response = Response(base_url="http://test/v1")
        with mock.patch.object(FakeChat, "bind_tools", side_effect=NotImplementedError):
            with self.assertRaises(ResponseError):
                response.add_tools(soma)

    async def test_aclose_can_be_called_twice(self) -> None:
        response = Response(base_url="http://test/v1")

        await response.aclose()
        await response.aclose()

    async def test_aclose_closes_the_client_and_survives_a_failure(self) -> None:
        for client in (mock.AsyncMock(), mock.AsyncMock(**{"close.side_effect": RuntimeError("x")})):
            with self.subTest(failing=bool(client.close.side_effect)):
                response = Response(base_url="http://test/v1")
                object.__setattr__(response._llm, "root_async_client", client)

                await response.aclose()

                client.close.assert_awaited_once()

    async def test_async_with_closes(self) -> None:
        async with Response() as response:
            self.assertIsInstance(response, Response)


class PromptTests(unittest.TestCase):
    def test_every_prompt_is_loaded(self) -> None:
        self.assertEqual(len(get_prompts()), 10)

    def test_render_replaces_text_as_is_and_the_rest_as_json(self) -> None:
        text = render_prompt("Q={{QUESTION}} D={{DATA}}", QUESTION="olá", DATA={"a": 1})

        self.assertEqual(text, 'Q=olá D={"a": 1}')

    def test_render_does_not_expand_placeholders_inside_values(self) -> None:
        self.assertEqual(render_prompt("{{A}} {{B}}", A="{{B}}", B="x"), "{{B}} x")

    def test_a_missing_or_extra_value_raises(self) -> None:
        with self.assertRaises(ResponseError):
            render_prompt("{{A}}")
        with self.assertRaises(ResponseError):
            render_prompt("{{A}}", A=1, B=2)


class AgentsTests(FakeModelCase):
    async def test_chat(self) -> None:
        self.say("Margem bruta é lucro sobre vendas.")

        output = await ChatAgent().run("O que é margem bruta?", history=HISTORY)

        self.assertEqual(output, "Margem bruta é lucro sobre vendas.")
        self.assertIn("O que é margem bruta?", self.sent())
        self.assertIn("Como posso ajudar?", self.sent())

    async def test_chat_intent(self) -> None:
        self.say('{"intent": "chat"}')

        self.assertEqual(await ChatIntentAgent().run("Oi", history=HISTORY), '{"intent": "chat"}')
        self.assertIn("Oi", self.sent())

    async def test_planner(self) -> None:
        self.say(json.dumps(DASHBOARD_PLAN))

        output = await DashboardPlannerAgent().run("Vendas por categoria", SCHEMA)

        self.assertEqual(json.loads(output), DASHBOARD_PLAN)
        self.assertIn("Vendas por categoria", self.sent())
        self.assertIn("numeric_columns", self.sent())

    async def test_planner_without_a_user_prompt(self) -> None:
        self.say("{}")

        self.assertEqual(await DashboardPlannerAgent().run(None, SCHEMA), "{}")

    async def test_analysis_agents(self) -> None:
        self.say("um", "dois")

        single = await AnalysisAgent().run(question="Qual vendeu mais?", chart=CHART, interpretation=PLAN, history=HISTORY)
        multi = await MultiAnalysisAgent().run(question="Qual vendeu mais?", charts=[CHART], interpretation=PLAN, history=HISTORY)

        self.assertEqual((single, multi), ("um", "dois"))
        for call in (0, 1):
            self.assertIn("Qual vendeu mais?", self.sent(call))
            self.assertIn("Eletronicos", self.sent(call))

    async def test_analysis_without_a_question(self) -> None:
        self.say("ok")

        self.assertEqual(await AnalysisAgent().run(question=None, chart=None), "ok")

    async def test_narrative_agents(self) -> None:
        self.say("a", "b", "c", "d")

        outputs = [
            await DashboardGeneralAgent().run(plan=PLAN, schema=SCHEMA, metrics=[CHART]),
            await DashboardSpecificAgent().run(user_prompt="Foque em eletrônicos", plan=PLAN, schema=SCHEMA, metrics=[CHART]),
            await DashboardMultiGeneralAgent().run(plan=PLAN, schema=SCHEMA, charts=[CHART]),
            await DashboardMultiSpecificAgent().run(user_prompt="Foque em eletrônicos", plan=PLAN, schema=SCHEMA, charts=[CHART]),
        ]

        self.assertEqual(outputs, ["a", "b", "c", "d"])
        self.assertIn("Foque em eletrônicos", self.sent(1))
        self.assertIn("Foque em eletrônicos", self.sent(3))

    async def test_each_agent_uses_its_own_temperature_default(self) -> None:
        self.assertEqual(ChatAgent().prompt, get_prompts()["generator_chat"])
        self.assertEqual(ChatIntentAgent().prompt, get_prompts()["interpreter_chat"])
        self.assertEqual(DashboardPlannerAgent().prompt, get_prompts()["interpreter_dashboard_plan"])


class DataAgentTests(FakeModelCase):
    async def test_the_agent_runs_the_tool_and_answers_with_its_result(self) -> None:
        self.say(tool_call(SALES_BY_CATEGORY), "Eletrônicos vendeu 300.")
        agent = DataAgent(ROWS, temperature=0)

        answer = await agent.run("Qual o total de vendas de Eletronicos?")

        self.assertEqual(answer, "Eletrônicos vendeu 300.")
        returned = [m for m in self.seen[1] if isinstance(m, ToolMessage)]
        self.assertEqual(len(returned), 1)
        self.assertEqual(json.loads(returned[0].content)["rows"][0], {"categoria": "Eletronicos", "vendas": 300})

    async def test_the_prompt_carries_the_columns_and_the_question(self) -> None:
        self.say("ok")

        await DataAgent(ROWS).run("Quantas linhas?", history=HISTORY)

        for text in ("Quantas linhas?", "categoria", "regiao", "Como posso ajudar?"):
            self.assertIn(text, self.sent(0))

    async def test_an_answer_without_tool_calls_is_returned_as_is(self) -> None:
        self.say("Seis linhas.")

        self.assertEqual(await DataAgent(ROWS).run("Quantas linhas?"), "Seis linhas.")
        self.assertEqual(len(self.seen), 1)

    async def test_tool_arguments_with_invalid_json_go_back_with_the_last_format(self) -> None:
        broken = AIMessage(
            content="",
            invalid_tool_calls=[{"name": "analyze_data", "args": "{'operation': 'count'", "id": "c1", "error": "bad json", "type": "invalid_tool_call"}],
        )
        self.say(broken, tool_call(SALES_BY_CATEGORY), "Eletrônicos vendeu 300.")

        answer = await DataAgent(ROWS).run("Vendas por categoria")

        self.assertEqual(answer, "Eletrônicos vendeu 300.")
        feedback = [m for m in self.seen[1] if isinstance(m, ToolMessage)]
        self.assertIn("{'operation': 'count'", feedback[0].content)  # what it sent
        self.assertIn("not valid JSON", feedback[0].content)

    async def test_a_bad_plan_goes_back_to_the_model_as_an_error(self) -> None:
        self.say(tool_call({**SALES_BY_CATEGORY, "group_by": ["nope"]}), "Corrigi.")

        answer = await DataAgent(ROWS).run("Vendas por categoria")

        self.assertEqual(answer, "Corrigi.")
        content = json.loads(next(m for m in self.seen[1] if isinstance(m, ToolMessage)).content)
        self.assertIn("nope", content["error"])
        self.assertIn("categoria", content["error"])

    async def test_invalid_arguments_go_back_as_an_error(self) -> None:
        self.say(tool_call({"operation": "dance"}), "Ok.")

        await DataAgent(ROWS).run("Faça algo")

        content = next(m for m in self.seen[1] if isinstance(m, ToolMessage)).content
        self.assertIn("Invalid arguments", content)  # the tool answers with plain text, not JSON

    async def test_an_unknown_tool_goes_back_as_an_error(self) -> None:
        self.say(tool_call({}, name="hack"), "Ok.")

        await DataAgent(ROWS).run("Faça algo")

        content = json.loads(next(m for m in self.seen[1] if isinstance(m, ToolMessage)).content)
        self.assertIn("unknown tool", content["error"])

    async def test_too_many_tool_rounds_raise(self) -> None:
        self.say(*[tool_call(SALES_BY_CATEGORY, call_id=f"c{i}") for i in range(5)])

        with self.assertRaises(ResponseError):
            await DataAgent(ROWS, max_tool_rounds=3).run("Vendas")

        self.assertEqual(len(self.seen), 3)

    async def test_a_spark_threshold_changes_the_engine(self) -> None:
        self.assertEqual(DataAgent(ROWS).data_tools.engine, "polars")


class ManagerTests(FakeModelCase):
    def manager(self) -> AgentManager:
        return AgentManager()

    async def dashboard(self, manager: AgentManager, plan=DASHBOARD_PLAN, prompt="Vendas por categoria") -> dict:
        self.say(f"```json\n{json.dumps(plan)}\n```")
        return await manager.dashboard(ROWS, prompt=prompt)

    async def test_dashboard_runs_the_plan_with_the_tools(self) -> None:
        result = await self.dashboard(self.manager())

        self.assertEqual(result["engine"], "polars")
        self.assertEqual(result["user_order"], "Vendas por categoria")
        self.assertEqual(result["plan"], DASHBOARD_PLAN)
        self.assertEqual(result["schema"]["columns"], ["categoria", "regiao", "vendas", "mes"])
        self.assertEqual(len(result["charts"]), 2)
        self.assertEqual(result["charts"][0]["data"][0], {"categoria": "Eletronicos", "vendas": 300})

    async def test_a_failing_chart_does_not_break_the_dashboard(self) -> None:
        plan = {"charts": [SALES_BY_CATEGORY, {**SALES_BY_CATEGORY, "group_by": ["nope"]}]}

        self.say(json.dumps(plan), json.dumps(plan), json.dumps(plan))  # asked again, it keeps failing

        result = await self.manager().dashboard(ROWS, prompt="x")

        self.assertEqual(len(result["charts"]), 1)  # the chart without data is dropped
        self.assertIn("returned no data", self.sent(1))  # and the planner was told why

    async def test_a_dashboard_where_no_chart_has_data_raises(self) -> None:
        bad = json.dumps({"charts": [{**SALES_BY_CATEGORY, "group_by": ["nope"]}]})
        self.say(bad, bad, bad)

        with self.assertRaises(ResponseError):
            await self.manager().dashboard(ROWS, prompt="x")

    async def test_analysis_of_a_dashboard(self) -> None:
        manager = self.manager()
        result = await self.dashboard(manager)
        self.say("O mais importante é o primeiro.")

        output = await manager.analysis(result, "Qual gráfico é o mais importante?")

        self.assertEqual(output, "O mais importante é o primeiro.")
        self.assertIn("Qual gráfico é o mais importante?", self.sent())
        self.assertIn("Eletronicos", self.sent())

    async def test_analysis_of_one_chart_uses_the_single_chart_agent(self) -> None:
        manager = self.manager()
        result = await self.dashboard(manager, {"charts": [SALES_BY_CATEGORY]})
        self.say("ok")

        with mock.patch.object(manager.multi_analysis_agent, "run", side_effect=AssertionError("multi")):
            self.assertEqual(await manager.analysis(result, "Resuma"), "ok")

    async def test_analysis_without_charts_uses_the_multi_chart_agent(self) -> None:
        self.say("ok")

        self.assertEqual(await self.manager().analysis({"charts": []}, "oi"), "ok")

    async def test_the_manager_does_not_know_the_cache(self) -> None:
        manager = self.manager()

        self.assertFalse(hasattr(manager, "cache"))
        with self.assertRaises(TypeError):
            AgentManager(cache=object())

    async def test_a_bad_plan_raises(self) -> None:
        manager = self.manager()
        bad_plans = {
            "not json": "isso não é json",
            "cut off": '{"charts": [{"operation": "groupby", "group_by": ["cat',
            "a list": "[1, 2]",
            "no charts": '{"charts": []}',
            "charts is not a list": '{"charts": "x"}',
            "too many": json.dumps({"charts": [{"operation": "count"}] * 101}),
        }
        for name, output in bad_plans.items():
            with self.subTest(plan=name), self.assertRaises(ResponseError):
                self.script.clear()
                self.say(*[output] * MAX_JSON_ATTEMPTS)  # invalid JSON is asked again; the rest fails at once
                await manager.dashboard(ROWS, prompt="x")

    async def test_invalid_json_from_the_planner_is_asked_again_with_the_last_answer(self) -> None:
        self.say("```json\n{charts: [oops", json.dumps(DASHBOARD_PLAN))

        result = await self.manager().dashboard(ROWS, prompt="x")

        self.assertEqual(result["plan"], DASHBOARD_PLAN)
        retry = self.sent(1)
        self.assertIn("not valid JSON", retry)
        self.assertIn("{charts: [oops", retry)  # the last format goes back to the model

    async def test_the_planner_gives_up_after_the_attempts(self) -> None:
        self.say(*["nope"] * MAX_JSON_ATTEMPTS)

        with self.assertRaises(ResponseError):
            await self.manager().dashboard(ROWS, prompt="x")
        self.assertEqual(len(self.seen), MAX_JSON_ATTEMPTS)

    async def test_plan_inside_a_code_fence_is_read(self) -> None:
        plan = AgentManager._parse_plan(f"```json\n{json.dumps(DASHBOARD_PLAN)}\n```")

        self.assertEqual(plan, DASHBOARD_PLAN)

    async def test_chat_intent_and_data(self) -> None:
        manager = self.manager()
        self.say("Olá!", '{"intent": "chat"}', tool_call(SALES_BY_CATEGORY), "Eletrônicos.")

        self.assertEqual(await manager.chat("Olá!"), "Olá!")
        self.assertEqual(await manager.intent("Olá!"), '{"intent": "chat"}')
        self.assertEqual(await manager.data(ROWS, "Qual categoria vendeu mais?"), "Eletrônicos.")

    async def test_narrative_picks_the_agent(self) -> None:
        manager = self.manager()
        two = [CHART, CHART]
        cases = [
            ((PLAN, SCHEMA, [CHART], None), "general_agent"),
            ((PLAN, SCHEMA, [CHART], "foco"), "specific_agent"),
            ((PLAN, SCHEMA, two, None), "multi_general_agent"),
            ((PLAN, SCHEMA, two, "foco"), "multi_specific_agent"),
        ]
        for arguments, name in cases:
            with self.subTest(agent=name):
                self.say("texto")
                agent = getattr(manager, name)
                with mock.patch.object(agent, "run", wraps=agent.run) as spy:
                    self.assertEqual(await manager.narrative(*arguments), "texto")
                spy.assert_awaited_once()

    async def test_multi_analysis(self) -> None:
        self.say("ok")

        self.assertEqual(await self.manager().multi_analysis("Resuma", [CHART, CHART], PLAN, HISTORY), "ok")

    async def test_aclose_closes_every_agent(self) -> None:
        manager = self.manager()
        agents = manager._agents()

        self.assertEqual(len(agents), 9)
        with mock.patch.object(Response, "aclose", new_callable=mock.AsyncMock) as close:
            await manager.aclose()

        self.assertEqual(close.await_count, 9)

    async def test_async_with_closes(self) -> None:
        with mock.patch.object(Response, "aclose", new_callable=mock.AsyncMock) as close:
            async with self.manager():
                pass

        self.assertEqual(close.await_count, 9)


if __name__ == "__main__":
    unittest.main(verbosity=2, failfast=True)
