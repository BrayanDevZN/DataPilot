"""Rules shared by the Polars and Spark tools: plan validation, column resolution, execute_many."""

import unicodedata
from dataclasses import dataclass, field
from typing import Any

from script.backend.exceptions import DataToolError
from script.backend.logs import logger

OPERATIONS = ("groupby", "count", "time_groupby", "scatter", "kpi", "table")
AGGREGATIONS = ("sum", "mean", "avg", "count", "max", "min", "median", "none")
FILTER_OPERATORS = ("equals", "not_equals", "contains", "in")
TIME_FREQS = ("D", "W", "M", "Q", "Y")
SORTS = ("asc", "desc", "none")

# operation -> (default limit, maximum limit)
LIMITS = {
    "count": (20, 100),
    "groupby": (20, 100),
    "time_groupby": (100, 100),
    "scatter": (100, 500),
    "table": (50, 200),
    "kpi": (1, 1),
}


@dataclass
class Filter:
    column: str
    operator: str
    values: list[str]


@dataclass
class Plan:
    operation: str
    aggregation: str = "sum"
    group_by: list[str] = field(default_factory=list)
    metric: list[str] = field(default_factory=list)
    x: str | None = None
    y: str | None = None
    time_column: str | None = None
    time_freq: str = "M"
    filters: list[Filter] = field(default_factory=list)
    limit: int = 20
    sort: str = "desc"
    title: str | None = None


class BaseTools:
    engine = ""

    # ----- engine hooks -----

    def prepare(self, df: Any) -> Any:
        raise NotImplementedError

    def _columns(self, df: Any) -> list[str]:
        raise NotImplementedError

    def _fields(self, df: Any) -> list[tuple[str, str, str]]:
        """(name, dtype, kind) with kind in numeric, datetime, categorical."""
        raise NotImplementedError

    def unique_values(self, df: Any, columns: list[str] | None = None, limit: int = 30) -> dict[str, list]:
        raise NotImplementedError

    def _filter(self, df: Any, filters: list[Filter]) -> Any:
        raise NotImplementedError

    def _count(self, df: Any, plan: Plan) -> list[dict]:
        raise NotImplementedError

    def _groupby(self, df: Any, plan: Plan) -> list[dict]:
        raise NotImplementedError

    def _time_groupby(self, df: Any, plan: Plan) -> list[dict]:
        raise NotImplementedError

    def _scatter(self, df: Any, plan: Plan) -> list[dict]:
        raise NotImplementedError

    def _kpi(self, df: Any, plan: Plan) -> list[dict]:
        raise NotImplementedError

    def _table(self, df: Any, plan: Plan) -> list[dict]:
        raise NotImplementedError

    # ----- public -----

    def describe(self, df: Any, unique_limit: int = 12) -> dict[str, Any]:
        fields = self._fields(df)
        categorical = [name for name, _, kind in fields if kind == "categorical"]
        return {
            "columns": [name for name, _, _ in fields],
            "dtypes": {name: dtype for name, dtype, _ in fields},
            "numeric_columns": [name for name, _, kind in fields if kind == "numeric"],
            "datetime_columns": [name for name, _, kind in fields if kind == "datetime"],
            "categorical_columns": categorical,
            "unique_values": self.unique_values(df, categorical[:20], unique_limit),
        }

    def execute(self, df: Any, plan: dict) -> list[dict]:
        operation = plan.get("operation") if isinstance(plan, dict) else None
        try:
            parsed = self._parse(plan, self._columns(df))
            data = self._filter(df, parsed.filters)
            if parsed.operation == "count":
                result = self._count(data, parsed)
            elif parsed.operation == "groupby":
                result = self._groupby(data, parsed)
            elif parsed.operation == "time_groupby":
                result = self._time_groupby(data, parsed)
            elif parsed.operation == "scatter":
                result = self._scatter(data, parsed)
            elif parsed.operation == "kpi":
                result = self._kpi(data, parsed)
            else:
                result = self._table(data, parsed)
        except DataToolError:
            raise
        except Exception as error:
            logger.error(f"Data tool '{operation}' failed on {self.engine} ({type(error).__name__})")
            raise DataToolError(str(operation), f"{self.engine} execution failed") from error
        logger.info(f"Data tool '{parsed.operation}' ran on {self.engine} ({len(result)} rows)")
        return result

    def execute_many(self, df: Any, plans: list[dict]) -> list[dict]:
        """Runs every plan; one that fails comes back with chart_type 'none' and the reason."""
        results = []
        for index, plan in enumerate(plans or []):
            plan = plan if isinstance(plan, dict) else {}
            item = {
                "id": f"chart_{index + 1}",
                "title": plan.get("title", f"Grafico {index + 1}"),
                "chart_type": "none",
                "operation": plan.get("operation"),
                "x": plan.get("x"),
                "y": plan.get("y"),
                "metric": plan.get("metric"),
                "group_by": plan.get("group_by"),
                "aggregation": plan.get("aggregation"),
                "reason": "",
                "data": [],
            }
            try:
                data = self.execute(df, plan)
            except DataToolError as error:
                item["reason"] = error.reason
            else:
                if data:
                    item.update(chart_type=plan.get("chart_type", "bar"), reason=plan.get("reason", ""), data=data)
                else:
                    item["reason"] = "Nao foi possivel gerar dados para este grafico."
            results.append(item)
        return results

    # ----- plan validation -----

    def _fail(self, operation: str, reason: str) -> None:
        logger.error(f"Data tool '{operation}' rejected the plan ({reason})")
        raise DataToolError(operation, reason)

    @staticmethod
    def _norm(value: Any) -> str:
        text = unicodedata.normalize("NFKD", str(value)).encode("ascii", "ignore").decode()
        return " ".join(text.strip().lower().replace("_", " ").split())

    @staticmethod
    def _as_list(value: Any) -> list:
        if value is None:
            return []
        if isinstance(value, (list, tuple)):
            return [item for item in value if item is not None and str(item).strip()]
        return [value] if str(value).strip() else []

    def _find(self, operation: str, columns: list[str], name: Any) -> str:
        target = self._norm(name)
        for column in columns:
            if self._norm(column) == target:
                return column
        self._fail(operation, f"column '{name}' not found; available: {', '.join(columns)}")
        raise AssertionError  # unreachable

    def _find_many(self, operation: str, columns: list[str], names: Any) -> list[str]:
        found: list[str] = []
        for name in self._as_list(names):
            column = self._find(operation, columns, name)
            if column not in found:
                found.append(column)
        return found

    def _parse(self, plan: Any, columns: list[str]) -> Plan:
        if not isinstance(plan, dict):
            self._fail("unknown", "the plan must be a dict")

        operation = plan.get("operation") or "groupby"
        if operation not in OPERATIONS:
            self._fail(str(operation), f"unknown operation, use one of: {', '.join(OPERATIONS)}")

        values = self._as_list(plan.get("aggregation"))
        aggregation = str(values[0]).strip().lower() if values else "sum"
        if aggregation not in AGGREGATIONS:
            self._fail(operation, f"unknown aggregation '{aggregation}'")
        aggregation = {"avg": "mean", "none": "sum"}.get(aggregation, aggregation)

        time_freq = plan.get("time_freq") or "M"
        if time_freq not in TIME_FREQS:
            self._fail(operation, f"unknown time_freq '{time_freq}'")

        sort = plan.get("sort") or "desc"
        if sort not in SORTS:
            self._fail(operation, f"unknown sort '{sort}'")

        default_limit, maximum = LIMITS[operation]
        limit = plan.get("limit", default_limit)
        if isinstance(limit, bool) or not isinstance(limit, int):
            self._fail(operation, "limit must be an integer")
        limit = max(1, min(limit, maximum))

        x = self._find(operation, columns, plan["x"]) if plan.get("x") else None
        y = self._find(operation, columns, plan["y"]) if plan.get("y") else None
        time_column = self._find(operation, columns, plan["time_column"]) if plan.get("time_column") else x

        parsed = Plan(
            operation=operation,
            aggregation=aggregation,
            group_by=self._find_many(operation, columns, plan.get("group_by")) or ([x] if x else []),
            metric=self._find_many(operation, columns, plan.get("metric")) or ([y] if y else []),
            x=x,
            y=y,
            time_column=time_column,
            time_freq=time_freq,
            filters=self._parse_filters(operation, columns, plan.get("filters")),
            limit=limit,
            sort=sort,
            title=plan.get("title"),
        )
        self._require(parsed)
        return parsed

    def _parse_filters(self, operation: str, columns: list[str], filters: Any) -> list[Filter]:
        parsed = []
        for item in filters or []:
            if not isinstance(item, dict):
                self._fail(operation, "every filter must be an object")
            op = str(item.get("operator") or "equals").strip().lower()
            if op not in FILTER_OPERATORS:
                self._fail(operation, f"unknown filter operator '{op}'")
            values = [str(value).strip() for value in self._as_list(item.get("value"))]
            if not values:
                continue
            parsed.append(Filter(self._find(operation, columns, item.get("column")), op, values))
        return parsed

    def _require(self, plan: Plan) -> None:
        op = plan.operation
        if op in ("count", "groupby") and not plan.group_by:
            self._fail(op, "group_by is required")
        if op in ("groupby", "kpi") and not plan.metric:
            self._fail(op, "metric is required")
        if op == "scatter" and not (plan.x and plan.y):
            self._fail(op, "x and y are required")
        if op == "time_groupby":
            if not plan.time_column:
                self._fail(op, "time_column is required")
            if plan.aggregation != "count" and not plan.metric:
                self._fail(op, "metric is required unless the aggregation is count")
