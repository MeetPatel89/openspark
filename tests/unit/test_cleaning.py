"""Unit tests for cleaning transformations.

These tests use a real (local) SparkSession but focus on pure transformation
logic. Each test creates a small DataFrame, applies a transform, and asserts
the result.
"""

from __future__ import annotations

import pytest
from chispa.dataframe_comparer import assert_df_equality
from pyspark.sql import SparkSession

from openspark.transforms.cleaning import (
    drop_duplicates_by_key,
    extract_email_domain,
    normalize_country,
    normalize_email,
    trim_string_columns,
)


@pytest.mark.spark
class TestNormalizeEmail:
    def test_lowercases_and_trims(self, spark: SparkSession) -> None:
        df = spark.createDataFrame(
            [("  Alice@Example.COM  ",), ("bob@TEST.org",)],
            ["email"],
        )
        result = normalize_email(df)
        expected = spark.createDataFrame(
            [("alice@example.com",), ("bob@test.org",)],
            ["email"],
        )
        assert_df_equality(result, expected)

    def test_handles_nulls(self, spark: SparkSession) -> None:
        df = spark.createDataFrame([(None,)], ["email"])
        result = normalize_email(df)
        assert result.collect()[0]["email"] is None


@pytest.mark.spark
class TestExtractEmailDomain:
    def test_extracts_domain(self, spark: SparkSession) -> None:
        df = spark.createDataFrame(
            [("alice@example.com",), ("bob@test.org",)],
            ["email"],
        )
        result = extract_email_domain(df)
        domains = [row["email_domain"] for row in result.collect()]
        assert domains == ["example.com", "test.org"]

    def test_returns_none_for_invalid(self, spark: SparkSession) -> None:
        df = spark.createDataFrame(
            [("not-an-email",), (None,)],
            ["email"],
        )
        result = extract_email_domain(df)
        domains = [row["email_domain"] for row in result.collect()]
        assert domains == [None, None]


@pytest.mark.spark
class TestNormalizeCountry:
    def test_uppercases_and_trims(self, spark: SparkSession) -> None:
        df = spark.createDataFrame([(" gb ",), ("us",), ("De",)], ["country"])
        result = normalize_country(df)
        countries = [row["country"] for row in result.collect()]
        assert countries == ["GB", "US", "DE"]


@pytest.mark.spark
class TestDropDuplicatesByKey:
    def test_removes_duplicates(self, spark: SparkSession) -> None:
        df = spark.createDataFrame(
            [(1, "a"), (1, "b"), (2, "c")],
            ["id", "val"],
        )
        result = drop_duplicates_by_key(df, key_columns=["id"])
        assert result.count() == 2


@pytest.mark.spark
class TestTrimStringColumns:
    def test_trims_all_strings(self, spark: SparkSession) -> None:
        df = spark.createDataFrame(
            [("  hello  ", 1, "  world  ")],
            ["a", "b", "c"],
        )
        result = trim_string_columns(df)
        row = result.collect()[0]
        assert row["a"] == "hello"
        assert row["b"] == 1
        assert row["c"] == "world"
