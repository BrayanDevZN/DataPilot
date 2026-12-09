"""Run: python tests/unit/tools.py

Tests the tools one by one, imported directly: PolarsTools, SparkTools and DataTools.
The same contract runs on Polars and on Spark (a local session, started once for the Spark tests).
"""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import polars as pl
from pyspark.sql import SparkSession
from pyspark.sql.types import LongType, StringType, StructField, StructType

from script.backend.agents.tools.manage import DataTools
from script.backend.agents.tools.polars import PolarsTools
from script.backend.agents.tools.spark import SparkTools
from script.backend.exceptions import DataToolError

ROWS = [
    {" cat ": "A", "region": "N", "value": 10, "other": 20, "day": "2024-01-05"},
    {" cat ": "A", "region": "S", "value": 20, "other": 40, "day": "2024-01-20"},
    {" cat ": "B", "region": "N", "value": 5, "other": 10, "day": "2024-02-05"},
    {" cat ": "B", "region": "S", "value": None, "other": 0, "day": "2024-02-10"},
    {" cat ": "C", "region": "N", "value": 7, "other": 14, "day": "2024-03-05"},
    {" cat ": "A", "region": "N", "value": 3, "other": 6, "day": "2024-03-15"},
]
SPARK_SCHEMA = StructType([
    StructField(" cat ", StringType()),
    StructField("region", StringType()),
    StructField("value", LongType()),
    StructField("other", LongType()),
    StructField("day", StringType()),
])
MISSING = [
    {"operation": "groupby", "group_by": ["nope"], "metric": ["value"]},
    {"operation": "count", "group_by": ["nope"]},
]

_spark: SparkSession | None = None


def spark_session() -> SparkSession:
    global _spark
    if _spark is None:
        _spark = (
            SparkSession.builder.master("local[1]")
            .appName("DataPilotToolsTests")
            .config("spark.ui.enabled", "false")
            .config("spark.sql.shuffle.partitions", "1")
            .config("spark.default.parallelism", "1")
            .getOrCreate()
        )
        _spark.sparkContext.setLogLevel("ERROR")
    return _spark


def tearDownModule() -> None:
    if _spark is not None:
        _spark.stop()


class ToolsContract:
    """Every tool must pass these, whatever the engine."""

    engine = ""

    def make_tool(self):
        raise NotImplementedError

    def make_frame(self):
        """The dataset as the engine's own frame, before `prepare`."""
        raise NotImplementedError

    def setUp(self) -> None:
        self.tool = self.make_tool()
        self.df = self.tool.prepare(self.make_frame())

    def run_plan(self, **plan) -> list[dict]:
        return self.tool.execute(self.df, plan)

    # ----- prepare / describe / unique_values -----

    def test_engine_name(self) -> None:
        self.assertEqual(self.tool.engine, self.engine)

    def test_prepare_strips_column_names(self) -> None:
        self.assertEqual(self.tool._columns(self.df), ["cat", "region", "value", "other", "day"])

    def test_describe(self) -> None:
        described = self.tool.describe(self.df)

        self.assertEqual(described["columns"], ["cat", "region", "value", "other", "day"])
        self.assertEqual(described["numeric_columns"], ["value", "other"])
        self.assertEqual(described["categorical_columns"], ["cat", "region", "day"])
        self.assertEqual(described["datetime_columns"], [])
        self.assertEqual(set(described["dtypes"]), set(described["columns"]))
        self.assertEqual(sorted(described["unique_values"]["region"]), ["N", "S"])
        self.assertEqual(sorted(described["unique_values"]["cat"]), ["A", "B", "C"])

    def test_unique_values(self) -> None:
        values = self.tool.unique_values(self.df, ["region", "cat"])

        self.assertEqual({k: sorted(v) for k, v in values.items()}, {"region": ["N", "S"], "cat": ["A", "B", "C"]})

    def test_unique_values_limit(self) -> None:
        values = self.tool.unique_values(self.df, ["cat"], limit=2)["cat"]

        self.assertEqual(len(values), 2)
        self.assertTrue(set(values) <= {"A", "B", "C"})

    def test_unique_values_without_columns_skips_the_numeric_ones(self) -> None:
        self.assertEqual(set(self.tool.unique_values(self.df)), {"cat", "region", "day"})

    # ----- operations -----

    def test_groupby_sum_sorted_desc_by_default(self) -> None:
        rows = self.run_plan(operation="groupby", group_by=["cat"], metric=["value"], aggregation=["sum"])

        self.assertEqual(rows, [{"cat": "A", "value": 33.0}, {"cat": "C", "value": 7.0}, {"cat": "B", "value": 5.0}])

    def test_groupby_sort_asc_and_limit(self) -> None:
        rows = self.run_plan(operation="groupby", group_by=["cat"], metric=["value"], sort="asc", limit=2)

        self.assertEqual([row["cat"] for row in rows], ["B", "C"])

    def test_groupby_aggregations(self) -> None:
        expected = {"sum": 33.0, "mean": 11.0, "avg": 11.0, "max": 20.0, "min": 3.0, "median": 10.0, "none": 33.0}
        for aggregation, value in expected.items():
            with self.subTest(aggregation=aggregation):
                rows = self.run_plan(operation="groupby", group_by=["cat"], metric=["value"], aggregation=[aggregation])
                self.assertEqual(next(r for r in rows if r["cat"] == "A")["value"], value)

    def test_groupby_with_several_metrics(self) -> None:
        rows = self.run_plan(operation="groupby", group_by=["cat"], metric=["value", "other"])

        self.assertEqual(rows[0], {"cat": "A", "value": 33.0, "other": 66.0})

    def test_groupby_with_several_columns(self) -> None:
        rows = self.run_plan(operation="groupby", group_by=["cat", "region"], metric=["value"])

        self.assertEqual({(r["cat"], r["region"]): r["value"] for r in rows}, {
            ("A", "N"): 13.0, ("A", "S"): 20.0, ("B", "N"): 5.0, ("C", "N"): 7.0,
        })

    def test_groupby_with_count_aggregation_counts_rows(self) -> None:
        rows = self.run_plan(operation="groupby", group_by=["region"], metric=["value"], aggregation=["count"])

        self.assertEqual({r["region"]: r["Quantidade"] for r in rows}, {"N": 4, "S": 2})

    def test_count(self) -> None:
        rows = self.run_plan(operation="count", group_by=["region"])

        self.assertEqual(rows, [{"region": "N", "Quantidade": 4}, {"region": "S", "Quantidade": 2}])

    def test_x_and_y_are_used_when_group_by_and_metric_are_missing(self) -> None:
        self.assertEqual(self.run_plan(operation="groupby", x="cat", y="value")[0], {"cat": "A", "value": 33.0})

    def test_column_names_ignore_case_and_underscores(self) -> None:
        self.assertEqual(self.run_plan(operation="groupby", group_by=["CAT"], metric=["Value"])[0]["cat"], "A")

    def test_kpi(self) -> None:
        expected = {"sum": 45.0, "mean": 9.0, "max": 20.0, "min": 3.0, "median": 7.0, "count": 5}
        for aggregation, value in expected.items():
            with self.subTest(aggregation=aggregation):
                rows = self.run_plan(operation="kpi", metric=["value"], aggregation=[aggregation])
                self.assertEqual(rows, [{"label": "value", "value": value}])

    def test_kpi_uses_the_title_as_label(self) -> None:
        self.assertEqual(self.run_plan(operation="kpi", metric=["value"], title="Total")[0]["label"], "Total")

    def test_time_groupby_by_month(self) -> None:
        rows = self.run_plan(operation="time_groupby", time_column="day", metric=["value"], time_freq="M")

        self.assertEqual([(r["Periodo"], r["value"]) for r in rows], [("2024-01", 30.0), ("2024-02", 5.0), ("2024-03", 10.0)])
        self.assertEqual(rows[0]["label"], "2024-01")

    def test_time_groupby_frequencies(self) -> None:
        expected = {"D": 6, "W": 5, "M": 3, "Q": 1, "Y": 1}
        for freq, periods in expected.items():
            with self.subTest(freq=freq):
                rows = self.run_plan(operation="time_groupby", time_column="day", aggregation=["count"], time_freq=freq)
                self.assertEqual(len(rows), periods)
                self.assertEqual(sum(r["Quantidade"] for r in rows), 6)

    def test_time_groupby_period_formats(self) -> None:
        expected = {"D": "2024-01-05", "M": "2024-01", "Q": "2024-Q1", "Y": "2024"}
        for freq, first in expected.items():
            with self.subTest(freq=freq):
                rows = self.run_plan(operation="time_groupby", time_column="day", aggregation=["count"], time_freq=freq)
                self.assertEqual(rows[0]["Periodo"], first)

    def test_time_groupby_with_an_extra_group(self) -> None:
        rows = self.run_plan(
            operation="time_groupby", time_column="day", aggregation=["count"], group_by=["cat"], time_freq="Q"
        )

        self.assertEqual({r["label"]: r["Quantidade"] for r in rows}, {"2024-Q1 | A": 3, "2024-Q1 | B": 2, "2024-Q1 | C": 1})

    def test_time_groupby_uses_x_as_time_column(self) -> None:
        rows = self.run_plan(operation="time_groupby", x="day", aggregation=["count"], time_freq="Y")

        self.assertEqual(rows[0]["Periodo"], "2024")

    def test_scatter_drops_rows_without_numbers(self) -> None:
        rows = self.run_plan(operation="scatter", x="value", y="other")

        self.assertEqual(len(rows), 5)
        self.assertEqual(set(rows[0]), {"value", "other"})

    def test_table_and_limits(self) -> None:
        self.assertEqual(len(self.run_plan(operation="table")), 6)
        self.assertEqual(len(self.run_plan(operation="table", limit=2)), 2)
        self.assertEqual(len(self.run_plan(operation="table", limit=1000)), 6)

    def test_limit_below_one_becomes_one(self) -> None:
        self.assertEqual(len(self.run_plan(operation="table", limit=0)), 1)

    def test_filters(self) -> None:
        base = {"operation": "groupby", "group_by": ["cat"], "metric": ["value"], "sort": "asc"}
        cases = {
            "in": ({"column": "region", "operator": "in", "value": ["N"]}, {"A": 13.0, "B": 5.0, "C": 7.0}),
            "equals": ({"column": "region", "operator": "equals", "value": "S"}, {"A": 20.0}),
            "not_equals": ({"column": "region", "operator": "not_equals", "value": "N"}, {"A": 20.0}),
        }
        for name, (filter_, expected) in cases.items():
            with self.subTest(operator=name):
                rows = self.tool.execute(self.df, base | {"filters": [filter_]})
                self.assertEqual({r["cat"]: r["value"] for r in rows}, expected)

    def test_several_filters_are_combined(self) -> None:
        rows = self.run_plan(
            operation="count", group_by=["cat"],
            filters=[
                {"column": "region", "operator": "equals", "value": "N"},
                {"column": "cat", "operator": "not_equals", "value": "C"},
            ],
        )

        self.assertEqual({r["cat"]: r["Quantidade"] for r in rows}, {"A": 2, "B": 1})

    def test_contains_filter_ignores_case(self) -> None:
        rows = self.run_plan(operation="count", group_by=["cat"], filters=[{"column": "cat", "operator": "contains", "value": "a"}])

        self.assertEqual(rows, [{"cat": "A", "Quantidade": 3}])

    def test_contains_filter_treats_the_value_as_text_not_regex(self) -> None:
        rows = self.run_plan(operation="table", filters=[{"column": "cat", "operator": "contains", "value": ".*"}])

        self.assertEqual(rows, [])

    def test_filter_with_empty_value_is_ignored(self) -> None:
        rows = self.run_plan(operation="count", group_by=["region"], filters=[{"column": "region", "operator": "in", "value": []}])

        self.assertEqual(sum(r["Quantidade"] for r in rows), 6)

    def test_filter_that_matches_nothing_returns_no_rows(self) -> None:
        rows = self.run_plan(operation="table", filters=[{"column": "cat", "operator": "equals", "value": "Z"}])

        self.assertEqual(rows, [])

    # ----- errors -----

    def test_invalid_plans_raise(self) -> None:
        cases = {
            "not a dict": "x",
            "unknown operation": {"operation": "x"},
            "unknown column": {"operation": "groupby", "group_by": ["nope"], "metric": ["value"]},
            "unknown metric": {"operation": "groupby", "group_by": ["cat"], "metric": ["nope"]},
            "no group_by": {"operation": "count"},
            "no metric": {"operation": "groupby", "group_by": ["cat"]},
            "kpi without metric": {"operation": "kpi"},
            "scatter without y": {"operation": "scatter", "x": "value"},
            "time without column": {"operation": "time_groupby", "metric": ["value"]},
            "time without metric": {"operation": "time_groupby", "time_column": "day"},
            "bad aggregation": {"operation": "kpi", "metric": ["value"], "aggregation": ["foo"]},
            "bad time_freq": {"operation": "time_groupby", "time_column": "day", "metric": ["value"], "time_freq": "X"},
            "bad sort": {"operation": "table", "sort": "up"},
            "bad limit": {"operation": "table", "limit": "a"},
            "bool limit": {"operation": "table", "limit": True},
            "bad filter operator": {"operation": "table", "filters": [{"column": "cat", "operator": "like", "value": "a"}]},
            "filter column": {"operation": "table", "filters": [{"column": "nope", "operator": "in", "value": "a"}]},
            "filter not object": {"operation": "table", "filters": ["x"]},
        }
        for name, plan in cases.items():
            with self.subTest(case=name):
                with self.assertRaises(DataToolError):
                    self.tool.execute(self.df, plan)

    def test_error_has_operation_and_reason(self) -> None:
        with self.assertRaises(DataToolError) as context:
            self.run_plan(operation="count", group_by=["nope"])

        self.assertEqual(context.exception.operation, "count")
        self.assertIn("nope", context.exception.reason)

    def test_unknown_column_error_lists_the_available_ones(self) -> None:
        with self.assertRaises(DataToolError) as context:
            self.run_plan(operation="count", group_by=["nope"])

        self.assertIn("cat, region, value", context.exception.reason)

    def test_error_never_contains_data_values(self) -> None:
        with self.assertRaises(DataToolError) as context:
            self.run_plan(operation="count", group_by=["nope"])

        self.assertNotIn("2024-01-05", str(context.exception))

    # ----- execute_many -----

    def test_execute_many_isolates_failures(self) -> None:
        plans = [
            {"title": "Por cat", "chart_type": "bar", "operation": "groupby", "group_by": ["cat"], "metric": ["value"]},
            {"title": "Ruim", "operation": "groupby", "group_by": ["nope"], "metric": ["value"]},
            {"operation": "count", "group_by": ["region"]},
        ]

        results = self.tool.execute_many(self.df, plans)

        self.assertEqual([r["id"] for r in results], ["chart_1", "chart_2", "chart_3"])
        self.assertEqual(results[0]["chart_type"], "bar")
        self.assertEqual(results[0]["title"], "Por cat")
        self.assertEqual(results[0]["data"][0], {"cat": "A", "value": 33.0})
        self.assertEqual(results[1]["chart_type"], "none")
        self.assertIn("nope", results[1]["reason"])
        self.assertEqual(results[1]["data"], [])
        self.assertEqual(results[2]["chart_type"], "bar")
        self.assertEqual(results[2]["title"], "Grafico 3")

    def test_execute_many_without_data_explains_why(self) -> None:
        results = self.tool.execute_many(self.df, [
            {"operation": "table", "filters": [{"column": "cat", "operator": "equals", "value": "Z"}]}
        ])

        self.assertEqual(results[0]["chart_type"], "none")
        self.assertTrue(results[0]["reason"])

    def test_execute_many_accepts_empty_and_garbage(self) -> None:
        self.assertEqual(self.tool.execute_many(self.df, []), [])
        self.assertEqual(self.tool.execute_many(self.df, None), [])
        self.assertEqual(self.tool.execute_many(self.df, ["x"])[0]["chart_type"], "none")


class PolarsToolsTests(ToolsContract, unittest.TestCase):
    engine = "polars"

    def make_tool(self) -> PolarsTools:
        return PolarsTools()

    def make_frame(self) -> pl.LazyFrame:
        return pl.DataFrame(ROWS).lazy()

    def test_prepare_returns_the_same_frame_when_there_is_nothing_to_strip(self) -> None:
        frame = pl.DataFrame({"a": [1]}).lazy()

        self.assertIs(self.tool.prepare(frame), frame)

    def test_execute_does_not_run_anything_until_the_end(self) -> None:
        self.assertIsInstance(self.df, pl.LazyFrame)
        self.assertIsInstance(self.tool._filter(self.df, []), pl.LazyFrame)

    def test_datetime_columns_are_detected(self) -> None:
        frame = pl.DataFrame({"d": ["2024-01-01"], "n": [1], "t": ["x"]}).with_columns(pl.col("d").str.to_date()).lazy()

        described = self.tool.describe(frame)

        self.assertEqual(described["datetime_columns"], ["d"])
        self.assertEqual(described["numeric_columns"], ["n"])
        self.assertEqual(described["categorical_columns"], ["t"])

    def test_time_column_that_is_already_a_date(self) -> None:
        frame = pl.DataFrame({"d": ["2024-01-05", "2024-02-05"], "v": [1, 2]}).with_columns(pl.col("d").str.to_date()).lazy()

        rows = self.tool.execute(frame, {"operation": "time_groupby", "time_column": "d", "metric": ["v"]})

        self.assertEqual([(r["Periodo"], r["v"]) for r in rows], [("2024-01", 1.0), ("2024-02", 2.0)])

    def test_numbers_stored_as_text_are_summed(self) -> None:
        frame = pl.DataFrame({"c": ["a", "a"], "v": ["1.5", "2"]}).lazy()

        rows = self.tool.execute(frame, {"operation": "groupby", "group_by": ["c"], "metric": ["v"]})

        self.assertEqual(rows, [{"c": "a", "v": 3.5}])

    def test_text_in_a_numeric_column_is_dropped(self) -> None:
        frame = pl.DataFrame({"c": ["a", "a", "a"], "v": ["1", "oops", "2"]}).lazy()

        rows = self.tool.execute(frame, {"operation": "groupby", "group_by": ["c"], "metric": ["v"]})

        self.assertEqual(rows, [{"c": "a", "v": 3.0}])

    def test_empty_frame(self) -> None:
        frame = pl.DataFrame({"c": [], "v": []}, schema={"c": pl.Utf8, "v": pl.Int64}).lazy()

        self.assertEqual(self.tool.execute(frame, {"operation": "groupby", "group_by": ["c"], "metric": ["v"]}), [])
        self.assertEqual(self.tool.execute(frame, {"operation": "table"}), [])


class SparkToolsTests(ToolsContract, unittest.TestCase):
    engine = "spark"

    def make_tool(self) -> SparkTools:
        return SparkTools(spark_session())

    def make_frame(self):
        return spark_session().createDataFrame(
            [tuple(row.values()) for row in ROWS], schema=SPARK_SCHEMA
        )

    def test_it_needs_a_spark_session(self) -> None:
        for bad in (None, "spark", 1, object()):
            with self.subTest(spark=bad):
                with self.assertRaises(DataToolError):
                    SparkTools(bad)

    def test_prepare_keeps_the_data(self) -> None:
        self.assertEqual(self.df.count(), 6)

    def test_prepare_returns_the_same_frame_when_there_is_nothing_to_strip(self) -> None:
        frame = spark_session().createDataFrame([(1,)], schema="a long")

        self.assertIs(self.tool.prepare(frame), frame)

    def test_datetime_columns_are_detected(self) -> None:
        frame = spark_session().sql("SELECT DATE'2024-01-01' AS d, 1 AS n, 'x' AS t")

        described = self.tool.describe(frame)

        self.assertEqual(described["datetime_columns"], ["d"])
        self.assertEqual(described["numeric_columns"], ["n"])
        self.assertEqual(described["categorical_columns"], ["t"])

    def test_time_column_that_is_already_a_timestamp(self) -> None:
        frame = spark_session().sql(
            "SELECT TIMESTAMP'2024-01-05 10:00:00' AS d, 1 AS v UNION ALL SELECT TIMESTAMP'2024-02-05 10:00:00', 2"
        )

        rows = self.tool.execute(frame, {"operation": "time_groupby", "time_column": "d", "metric": ["v"]})

        self.assertEqual([(r["Periodo"], r["v"]) for r in rows], [("2024-01", 1.0), ("2024-02", 2.0)])

    def test_numbers_stored_as_text_are_summed(self) -> None:
        frame = spark_session().createDataFrame([("a", "1.5"), ("a", "2")], schema="c string, v string")

        rows = self.tool.execute(frame, {"operation": "groupby", "group_by": ["c"], "metric": ["v"]})

        self.assertEqual(rows, [{"c": "a", "v": 3.5}])

    def test_text_in_a_numeric_column_is_dropped(self) -> None:
        frame = spark_session().createDataFrame([("a", "1"), ("a", "oops"), ("a", "2")], schema="c string, v string")

        rows = self.tool.execute(frame, {"operation": "groupby", "group_by": ["c"], "metric": ["v"]})

        self.assertEqual(rows, [{"c": "a", "v": 3.0}])

    def test_empty_frame(self) -> None:
        frame = spark_session().createDataFrame([], schema="c string, v long")

        self.assertEqual(self.tool.execute(frame, {"operation": "groupby", "group_by": ["c"], "metric": ["v"]}), [])
        self.assertEqual(self.tool.execute(frame, {"operation": "table"}), [])


class ParityTests(unittest.TestCase):
    """The two engines must give the same answer to the same plan."""

    PLANS = [
        {"operation": "groupby", "group_by": ["cat"], "metric": ["value"], "aggregation": ["sum"]},
        {"operation": "groupby", "group_by": ["cat"], "metric": ["value", "other"], "aggregation": ["mean"], "sort": "asc"},
        {"operation": "groupby", "group_by": ["cat"], "metric": ["value"], "aggregation": ["max"]},
        {"operation": "count", "group_by": ["region"]},
        {"operation": "time_groupby", "time_column": "day", "metric": ["value"], "time_freq": "M"},
        {"operation": "time_groupby", "time_column": "day", "aggregation": ["count"], "group_by": ["cat"], "time_freq": "Q"},
        {"operation": "time_groupby", "time_column": "day", "aggregation": ["count"], "time_freq": "W"},
        {"operation": "scatter", "x": "value", "y": "other"},
        {"operation": "kpi", "metric": ["value"], "aggregation": ["median"], "title": "Mediana"},
        {"operation": "kpi", "metric": ["value"], "aggregation": ["count"]},
        {"operation": "groupby", "group_by": ["cat"], "metric": ["value"],
         "filters": [{"column": "region", "operator": "in", "value": ["N"]}]},
        {"operation": "count", "group_by": ["cat"], "filters": [{"column": "cat", "operator": "contains", "value": "a"}]},
    ]

    def setUp(self) -> None:
        self.polars, self.spark = PolarsTools(), SparkTools(spark_session())
        self.polars_df = self.polars.prepare(pl.DataFrame(ROWS).lazy())
        self.spark_df = self.spark.prepare(
            spark_session().createDataFrame([tuple(row.values()) for row in ROWS], schema=SPARK_SCHEMA)
        )

    @staticmethod
    def normal(rows: list[dict]) -> list:
        return sorted(tuple(sorted((k, round(v, 6) if isinstance(v, float) else v) for k, v in r.items())) for r in rows)

    def test_same_answers(self) -> None:
        for plan in self.PLANS:
            with self.subTest(plan=plan):
                self.assertEqual(
                    self.normal(self.polars.execute(self.polars_df, plan)),
                    self.normal(self.spark.execute(self.spark_df, plan)),
                )

    def test_same_errors(self) -> None:
        for plan in MISSING + [{"operation": "x"}, {"operation": "kpi"}, "x"]:
            with self.subTest(plan=plan):
                reasons = []
                for tool, df in ((self.polars, self.polars_df), (self.spark, self.spark_df)):
                    with self.assertRaises(DataToolError) as context:
                        tool.execute(df, plan)
                    reasons.append(context.exception.reason)
                self.assertEqual(reasons[0], reasons[1])

    def test_same_description(self) -> None:
        polars, spark = self.polars.describe(self.polars_df), self.spark.describe(self.spark_df)

        for key in ("columns", "numeric_columns", "categorical_columns", "datetime_columns"):
            self.assertEqual(polars[key], spark[key], key)


class DataToolsTests(unittest.TestCase):
    def test_small_records_go_to_polars(self) -> None:
        tools = DataTools(ROWS)

        self.assertEqual(tools.engine, "polars")
        self.assertIsInstance(tools.get_tool(), PolarsTools)
        self.assertIsInstance(tools.get_data(), pl.LazyFrame)
        self.assertEqual(tools.row_count, 6)

    def test_below_the_threshold_stays_on_polars(self) -> None:
        self.assertEqual(DataTools(ROWS, spark_threshold=7).engine, "polars")

    def test_at_the_threshold_goes_to_spark(self) -> None:
        tools = DataTools(ROWS, spark_threshold=6, spark=spark_session())

        self.assertEqual(tools.engine, "spark")
        self.assertIsInstance(tools.get_tool(), SparkTools)
        self.assertEqual(tools.row_count, 6)
        self.assertEqual(tools.execute({"operation": "count", "group_by": ["region"]})[0], {"region": "N", "Quantidade": 4})

    def test_empty_records_go_to_polars(self) -> None:
        tools = DataTools([], spark_threshold=1000)

        self.assertEqual(tools.engine, "polars")
        self.assertEqual(tools.row_count, 0)

    def test_polars_frames_stay_on_polars(self) -> None:
        for data in (pl.DataFrame(ROWS), pl.DataFrame(ROWS).lazy()):
            with self.subTest(type=type(data).__name__):
                tools = DataTools(data, spark_threshold=1)
                self.assertEqual(tools.engine, "polars")
                self.assertEqual(tools.row_count, 6)

    def test_spark_frames_stay_on_spark(self) -> None:
        frame = spark_session().createDataFrame([tuple(r.values()) for r in ROWS], schema=SPARK_SCHEMA)

        tools = DataTools(frame, spark_threshold=1_000_000)

        self.assertEqual(tools.engine, "spark")
        self.assertEqual(tools.row_count, 6)
        self.assertIn("cat", tools.get_data().columns)

    def test_objects_with_to_dict_are_read_as_records(self) -> None:
        class Frame:
            def to_dict(self, orient: str) -> list[dict]:
                assert orient == "records"
                return ROWS

        tools = DataTools(Frame())

        self.assertEqual(tools.engine, "polars")
        self.assertEqual(tools.row_count, 6)

    def test_unsupported_data_raises(self) -> None:
        for data in (123, None, "text", 1.5, {"a": 1}):
            with self.subTest(data=data):
                with self.assertRaises(DataToolError):
                    DataTools(data)

    def test_records_that_are_not_dicts_raise(self) -> None:
        for records in ([1, 2, 3], ["a"], [{"a": 1}, 2], [None], [[1, 2]]):
            with self.subTest(records=records):
                with self.assertRaises(DataToolError):
                    DataTools(records)

    def test_column_names_are_stripped(self) -> None:
        self.assertEqual(DataTools(ROWS).dataset_schema()["columns"], ["cat", "region", "value", "other", "day"])

    def test_dataset_schema(self) -> None:
        schema = DataTools(ROWS).dataset_schema()

        self.assertEqual(schema["numeric_columns"], ["value", "other"])
        self.assertEqual(schema["categorical_columns"], ["cat", "region", "day"])
        self.assertEqual(schema["row_count"], 6)
        self.assertEqual(schema["engine"], "polars")
        self.assertEqual(schema["unique_values"]["region"], ["N", "S"])

    def test_it_forwards_to_the_tool(self) -> None:
        tools = DataTools(ROWS)

        self.assertEqual(tools.unique_values(["cat"]), {"cat": ["A", "B", "C"]})
        self.assertEqual(tools.execute({"operation": "kpi", "metric": ["value"]})[0]["value"], 45.0)
        self.assertEqual(len(tools.execute_many([{"operation": "table"}, {"operation": "x"}])), 2)

    def test_errors_are_raised(self) -> None:
        with self.assertRaises(DataToolError):
            DataTools(ROWS).execute({"operation": "count", "group_by": ["nope"]})


if __name__ == "__main__":
    unittest.main(verbosity=2, failfast=True)
