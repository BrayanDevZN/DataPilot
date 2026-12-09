"""Deterministic tools on Polars LazyFrames."""

import re

import polars as pl

from .base import BaseTools, Filter, Plan


class PolarsTools(BaseTools):
    engine = "polars"

    def prepare(self, df: pl.LazyFrame) -> pl.LazyFrame:
        rename = {name: name.strip() for name in self._columns(df) if name.strip() != name}
        return df.rename(rename) if rename else df

    def _columns(self, df: pl.LazyFrame) -> list[str]:
        return df.collect_schema().names()

    def _fields(self, df: pl.LazyFrame) -> list[tuple[str, str, str]]:
        fields = []
        for name, dtype in df.collect_schema().items():
            kind = "numeric" if dtype.is_numeric() else "datetime" if dtype.is_temporal() else "categorical"
            fields.append((name, str(dtype), kind))
        return fields

    def unique_values(self, df: pl.LazyFrame, columns: list[str] | None = None, limit: int = 30) -> dict[str, list]:
        names = columns if columns is not None else [n for n, _, kind in self._fields(df) if kind != "numeric"]
        return {
            name: (
                df.select(pl.col(name).drop_nulls().cast(pl.Utf8, strict=False).str.strip_chars().alias(name))
                .filter(pl.col(name) != "")
                .unique(maintain_order=True)
                .limit(limit)
                .collect()
                .to_series()
                .to_list()
            )
            for name in names
        }

    def _filter(self, df: pl.LazyFrame, filters: list[Filter]) -> pl.LazyFrame:
        for item in filters:
            text = pl.col(item.column).cast(pl.Utf8, strict=False).str.strip_chars().fill_null("")
            if item.operator in ("equals", "in"):
                df = df.filter(text.is_in(item.values))
            elif item.operator == "not_equals":
                df = df.filter(~text.is_in(item.values))
            else:
                pattern = "|".join(re.escape(value) for value in item.values)
                df = df.filter(text.str.contains(f"(?i){pattern}"))
        return df

    @staticmethod
    def _numeric(df: pl.LazyFrame, columns: list[str]) -> pl.LazyFrame:
        return df.with_columns([pl.col(c).cast(pl.Float64, strict=False) for c in columns]).drop_nulls(subset=columns)

    @staticmethod
    def _aggs(metric: list[str], aggregation: str) -> list[pl.Expr]:
        name = {"mean": "mean", "max": "max", "min": "min", "median": "median"}.get(aggregation, "sum")
        return [getattr(pl.col(c), name)().alias(c) for c in metric]

    @staticmethod
    def _order(df: pl.LazyFrame, column: str, plan: Plan) -> pl.LazyFrame:
        if plan.sort in ("asc", "desc"):
            df = df.sort(column, descending=plan.sort == "desc", nulls_last=True)
        return df.limit(plan.limit)

    @staticmethod
    def _collect(df: pl.LazyFrame) -> list[dict]:
        return df.collect().to_dicts()

    def _count(self, df: pl.LazyFrame, plan: Plan) -> list[dict]:
        result = df.group_by(plan.group_by, maintain_order=True).len(name="Quantidade")
        return self._collect(self._order(result, "Quantidade", plan))

    def _groupby(self, df: pl.LazyFrame, plan: Plan) -> list[dict]:
        if plan.aggregation == "count":
            return self._count(df, plan)
        result = self._numeric(df, plan.metric).group_by(plan.group_by, maintain_order=True).agg(
            self._aggs(plan.metric, plan.aggregation)
        )
        return self._collect(self._order(result, plan.metric[0], plan))

    @staticmethod
    def _period(freq: str) -> pl.Expr:
        value = pl.col("__time")
        if freq == "D":
            return value.dt.strftime("%Y-%m-%d")
        if freq == "W":
            return value.dt.truncate("1w").dt.strftime("%Y-%m-%d")
        if freq == "Q":
            return pl.concat_str([value.dt.year().cast(pl.Utf8), pl.lit("-Q"), value.dt.quarter().cast(pl.Utf8)])
        if freq == "Y":
            return value.dt.strftime("%Y")
        return value.dt.strftime("%Y-%m")

    def _time_groupby(self, df: pl.LazyFrame, plan: Plan) -> list[dict]:
        column = plan.time_column
        text = pl.col(column).cast(pl.Utf8, strict=False)
        moment = pl.coalesce([
            pl.col(column).cast(pl.Datetime, strict=False),
            text.str.to_datetime(strict=False),
            text.str.to_date(strict=False).cast(pl.Datetime),
        ])
        data = (
            df.with_columns(moment.alias("__time"))
            .drop_nulls(subset=["__time"])
            .with_columns(self._period(plan.time_freq).alias("Periodo"))
        )
        groups = ["Periodo"] + [c for c in plan.group_by if c not in (column, "Periodo")]
        if plan.aggregation == "count":
            result = data.group_by(groups, maintain_order=True).len(name="Quantidade")
        else:
            result = self._numeric(data, plan.metric).group_by(groups, maintain_order=True).agg(
                self._aggs(plan.metric, plan.aggregation)
            )
        label = pl.concat_str(
            [pl.col(c).cast(pl.Utf8, strict=False).fill_null("") for c in groups], separator=" | "
        )
        result = result.sort("Periodo").limit(plan.limit).with_columns(label.alias("label"))
        return self._collect(result)

    def _scatter(self, df: pl.LazyFrame, plan: Plan) -> list[dict]:
        return self._collect(self._numeric(df, [plan.x, plan.y]).select([plan.x, plan.y]).limit(plan.limit))

    def _kpi(self, df: pl.LazyFrame, plan: Plan) -> list[dict]:
        column = plan.metric[0]
        if plan.aggregation == "count":
            expr = pl.col(column).count()
        else:
            expr = self._aggs([column], plan.aggregation)[0]
        value = self._numeric(df, [column]).select(expr.alias("value")).collect().item()
        return [{"label": plan.title or column, column: value}]

    def _table(self, df: pl.LazyFrame, plan: Plan) -> list[dict]:
        return self._collect(df.limit(plan.limit))
