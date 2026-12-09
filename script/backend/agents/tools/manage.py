"""Picks the engine (Polars or Spark) for a dataset and runs the tools on it."""

from typing import Any

import polars as pl
from pyspark.sql import DataFrame, SparkSession

from script.backend.exceptions import DataToolError
from script.backend.logs import logger

from .base import BaseTools
from .polars import PolarsTools
from .spark import SparkTools


class DataTools:
    """Rule: a Spark DataFrame stays on Spark, a Polars frame stays on Polars, and records
    (list of dicts, pandas) go to Spark from `spark_threshold` rows on, otherwise to Polars."""

    def __init__(self, data: Any, *, spark_threshold: int = 100_000, spark: SparkSession | None = None) -> None:
        self.spark_threshold = spark_threshold
        self.spark = spark
        self.tool: BaseTools
        self.engine: str
        self.data: Any
        self.row_count: int

        if isinstance(data, DataFrame):
            self._use_spark(data.sparkSession, data)
        elif isinstance(data, pl.LazyFrame):
            self._use_polars(data)
        elif isinstance(data, pl.DataFrame):
            self._use_polars(data.lazy())
        else:
            self._from_records(self._records(data))

        self.data = self.tool.prepare(self.data)
        self.row_count = self._count()
        logger.info(f"Data tools ready on {self.engine} ({self.row_count} rows)")

    # ----- public -----

    def get_tool(self) -> BaseTools:
        return self.tool

    def get_data(self) -> Any:
        return self.data

    def dataset_schema(self) -> dict[str, Any]:
        return self.tool.describe(self.data) | {"row_count": self.row_count, "engine": self.engine}

    def unique_values(self, columns: list[str] | None = None, limit: int = 30) -> dict[str, list]:
        return self.tool.unique_values(self.data, columns, limit)

    def execute(self, plan: dict) -> list[dict]:
        return self.tool.execute(self.data, plan)

    def execute_many(self, plans: list[dict]) -> list[dict]:
        return self.tool.execute_many(self.data, plans)

    # ----- engine choice -----

    def _use_spark(self, spark: SparkSession, data: DataFrame) -> None:
        self.spark = spark
        self.tool = SparkTools(spark)
        self.engine = "spark"
        self.data = data

    def _use_polars(self, data: pl.LazyFrame) -> None:
        self.tool = PolarsTools()
        self.engine = "polars"
        self.data = data

    def _records(self, data: Any) -> list[dict]:
        if isinstance(data, list):
            return data
        if hasattr(data, "to_dict"):
            try:
                return data.to_dict(orient="records")
            except TypeError:
                pass
        logger.error(f"Unsupported data type for the data tools ({type(data).__name__})")
        raise DataToolError("init", f"unsupported data type '{type(data).__name__}'")

    def _from_records(self, records: list[dict]) -> None:
        if not all(isinstance(record, dict) for record in records):
            logger.error("The records must be a list of dicts")
            raise DataToolError("init", "the records must be a list of dicts")
        try:
            if len(records) >= self.spark_threshold:
                spark = self.spark or SparkSession.builder.appName("DataPilot").getOrCreate()
                frame = spark.createDataFrame(records) if records else spark.createDataFrame([], "value string")
                self._use_spark(spark, frame)
            else:
                frame = pl.from_dicts(records, infer_schema_length=None) if records else pl.DataFrame()
                self._use_polars(frame.lazy())
        except Exception as error:
            logger.error(f"Could not load the records ({type(error).__name__})")
            raise DataToolError("init", "could not load the records") from error

    def _count(self) -> int:
        try:
            if self.engine == "spark":
                return self.data.count()
            return self.data.select(pl.len()).collect().item()
        except Exception as error:
            logger.error(f"Could not count the rows ({type(error).__name__})")
            raise DataToolError("init", "could not count the rows") from error
