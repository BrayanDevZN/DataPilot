"""The `analyze_data` tool the model calls to run deterministic operations on the dataset."""

import asyncio
from typing import Any, Literal

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, ConfigDict, Field

from script.backend.exceptions import DataToolError

from .manage import DataTools


class FilterInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    column: str
    operator: Literal["equals", "not_equals", "contains", "in"]
    value: Any


class AnalyzeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    operation: Literal["groupby", "count", "time_groupby", "scatter", "kpi", "table"] = Field(
        description="Operação analítica a executar."
    )
    group_by: list[str] = Field(default_factory=list, description="Colunas usadas para agrupamento.")
    metric: list[str] = Field(default_factory=list, description="Colunas numéricas usadas como métricas.")
    aggregation: list[Literal["sum", "mean", "avg", "count", "max", "min", "median", "none"]] = Field(
        default_factory=list, description="Agregação aplicada às métricas."
    )
    x: str | None = Field(default=None, description="Coluna do eixo X quando aplicável.")
    y: str | None = Field(default=None, description="Coluna do eixo Y quando aplicável.")
    time_column: str | None = Field(default=None, description="Coluna temporal usada em time_groupby.")
    time_freq: Literal["D", "W", "M", "Q", "Y"] = Field(default="M", description="Frequência temporal.")
    filters: list[FilterInput] = Field(default_factory=list, description="Filtros aplicados antes da operação.")
    limit: int | None = Field(default=None, ge=1, le=500, description="Limite máximo de linhas retornadas.")
    sort: Literal["asc", "desc", "none"] = Field(default="desc", description="Ordenação do resultado.")
    title: str | None = Field(default=None, description="Título opcional para identificar o resultado.")


DESCRIPTION = (
    "Executa uma operação analítica determinística sobre o dataset atual. "
    "Use esta tool para contagem, agrupamento, série temporal, scatter, KPI, "
    "tabela, filtros e agregações. Use somente colunas existentes no dataset."
)


def _validation_message(error: Exception) -> str:
    details = getattr(error, "errors", lambda **_: [])(include_url=False, include_input=False)
    return "Invalid arguments: " + "; ".join(f"{'.'.join(map(str, d['loc']))}: {d['msg']}" for d in details)


def make_analyze_tool(data_tools: DataTools) -> StructuredTool:
    """Builds the tool for one dataset; the model never sees the data, only the results."""

    async def analyze_data(**arguments: Any) -> dict[str, Any]:
        plan = {key: value for key, value in arguments.items() if value is not None}
        plan["filters"] = [item.model_dump() for item in plan.get("filters", [])]
        try:
            rows = await asyncio.to_thread(data_tools.execute, plan)
        except DataToolError as error:
            return {"error": error.reason}  # goes back to the model so it can fix the call
        return {"rows": rows}

    return StructuredTool.from_function(
        coroutine=analyze_data,
        name="analyze_data",
        description=DESCRIPTION,
        args_schema=AnalyzeInput,
        handle_validation_error=_validation_message,
    )
