"""Deterministic tools on PySpark DataFrames."""

import re

from pyspark.sql import Column, DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.types import DateType, NumericType, TimestampType

from script.backend.exceptions import DataToolError
from script.backend.logs import logger

from .base import BaseTools, Filter, Plan


class SparkTools(BaseTools):
    engine = "spark"

    def __init__(self, spark: SparkSession) -> None:
        if not isinstance(spark, SparkSession):
            logger.error("SparkTools needs a SparkSession")
            raise DataToolError("init", "SparkTools needs a SparkSession")
        self.spark = spark

    def prepare(self, df: DataFrame) -> DataFrame:
        for name in df.columns:
            if name.strip() != name:
                df = df.withColumnRenamed(name, name.strip())
        return df

    def _columns(self, df: DataFrame) -> list[str]:
        return df.columns

    def _fields(self, df: DataFrame) -> list[tuple[str, str, str]]:
        fields = []
        for field in df.schema.fields:
            if isinstance(field.dataType, NumericType):
                kind = "numeric"
            elif isinstance(field.dataType, (DateType, TimestampType)):
                kind = "datetime"
            else:
                kind = "categorical"
            fields.append((field.name, field.dataType.simpleString(), kind))
        return fields

    def unique_values(self, df: DataFrame, columns: list[str] | None = None, limit: int = 30) -> dict[str, list]:
        names = columns if columns is not None else [n for n, _, kind in self._fields(df) if kind != "numeric"]
        result = {}
        for name in names:
            rows = (
                df.select(F.trim(F.col(name).cast("string")).alias(name))
                .where(F.col(name).isNotNull() & (F.col(name) != ""))
                .dropDuplicates([name])
                .limit(limit)
                .collect()
            )
            result[name] = [row[name] for row in rows]
        return result

    def _filter(self, df: DataFrame, filters: list[Filter]) -> DataFrame:
        for item in filters:
            text = F.trim(F.coalesce(F.col(item.column).cast("string"), F.lit("")))
            if item.operator in ("equals", "in"):
                df = df.filter(text.isin(item.values))
            elif item.operator == "not_equals":
                df = df.filter(~text.isin(item.values))
            else:
                pattern = "|".join(re.escape(value) for value in item.values)
                df = df.filter(text.rlike(f"(?i){pattern}"))
        return df

    @staticmethod
    def _numeric(df: DataFrame, columns: list[str]) -> DataFrame:
        for column in columns:
            df = df.withColumn(column, F.col(column).try_cast("double"))
        return df.dropna(subset=columns)

    @staticmethod
    def _agg(column: str, aggregation: str) -> Column:
        if aggregation == "mean":
            return F.avg(column)
        if aggregation == "max":
            return F.max(column)
        if aggregation == "min":
            return F.min(column)
        if aggregation == "median":
            return F.percentile_approx(column, 0.5)
        return F.sum(column)

    @staticmethod
    def _order(df: DataFrame, column: str, plan: Plan) -> DataFrame:
        if plan.sort == "asc":
            df = df.orderBy(F.col(column).asc_nulls_last())
        elif plan.sort == "desc":
            df = df.orderBy(F.col(column).desc_nulls_last())
        return df.limit(plan.limit)

    @staticmethod
    def _collect(df: DataFrame) -> list[dict]:
        return [row.asDict(recursive=True) for row in df.collect()]

    def _count(self, df: DataFrame, plan: Plan) -> list[dict]:
        result = df.groupBy(*plan.group_by).agg(F.count(F.lit(1)).alias("Quantidade"))
        return self._collect(self._order(result, "Quantidade", plan))

    def _groupby(self, df: DataFrame, plan: Plan) -> list[dict]:
        if plan.aggregation == "count":
            return self._count(df, plan)
        aggs = [self._agg(c, plan.aggregation).alias(c) for c in plan.metric]
        result = self._numeric(df, plan.metric).groupBy(*plan.group_by).agg(*aggs)
        return self._collect(self._order(result, plan.metric[0], plan))

    @staticmethod
    def _period(freq: str) -> Column:
        if freq == "D":
            return F.date_format("__time", "yyyy-MM-dd")
        if freq == "W":
            return F.date_format(F.date_trunc("week", "__time"), "yyyy-MM-dd")
        if freq == "Q":
            return F.concat(F.year("__time").cast("string"), F.lit("-Q"), F.quarter("__time").cast("string"))
        if freq == "Y":
            return F.date_format("__time", "yyyy")
        return F.date_format("__time", "yyyy-MM")

    def _time_groupby(self, df: DataFrame, plan: Plan) -> list[dict]:
        column = plan.time_column
        moment = F.coalesce(
            F.col(column).try_cast("timestamp"),
            F.try_to_timestamp(F.col(column).cast("string")),
            F.try_to_timestamp(F.col(column).cast("string"), F.lit("yyyy-MM-dd")),
        )
        data = df.withColumn("__time", moment).dropna(subset=["__time"]).withColumn(
            "Periodo", self._period(plan.time_freq)
        )
        groups = ["Periodo"] + [c for c in plan.group_by if c not in (column, "Periodo")]
        if plan.aggregation == "count":
            result = data.groupBy(*groups).agg(F.count(F.lit(1)).alias("Quantidade"))
        else:
            aggs = [self._agg(c, plan.aggregation).alias(c) for c in plan.metric]
            result = self._numeric(data, plan.metric).groupBy(*groups).agg(*aggs)
        label = F.concat_ws(" | ", *[F.coalesce(F.col(c).cast("string"), F.lit("")) for c in groups])
        result = result.orderBy(F.col("Periodo").asc()).limit(plan.limit).withColumn("label", label)
        return self._collect(result)

    def _scatter(self, df: DataFrame, plan: Plan) -> list[dict]:
        return self._collect(self._numeric(df, [plan.x, plan.y]).select(plan.x, plan.y).limit(plan.limit))

    def _kpi(self, df: DataFrame, plan: Plan) -> list[dict]:
        column = plan.metric[0]
        expr = F.count(column) if plan.aggregation == "count" else self._agg(column, plan.aggregation)
        value = self._numeric(df, [column]).select(expr.alias("value")).first()["value"]
        return [{"label": plan.title or column, column: value}]

    def _table(self, df: DataFrame, plan: Plan) -> list[dict]:
        return self._collect(df.limit(plan.limit))
