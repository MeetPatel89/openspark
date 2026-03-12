"""Unit tests for validation helpers."""

from __future__ import annotations

import pytest
from pyspark.sql import SparkSession

from openspark.transforms.validation import (
    ValidationError,
    flag_invalid_emails,
    require_no_nulls,
    require_positive,
    require_unique,
)


@pytest.mark.spark
class TestRequireNoNulls:
    def test_passes_when_no_nulls(self, spark: SparkSession) -> None:
        df = spark.createDataFrame([(1, "a"), (2, "b")], ["id", "name"])
        result = require_no_nulls(df, columns=["id", "name"])
        assert result.count() == 2

    def test_raises_on_null(self, spark: SparkSession) -> None:
        df = spark.createDataFrame([(1, "a"), (2, None)], ["id", "name"])
        with pytest.raises(ValidationError, match="name"):
            require_no_nulls(df, columns=["name"])


@pytest.mark.spark
class TestRequirePositive:
    def test_passes_when_all_positive(self, spark: SparkSession) -> None:
        df = spark.createDataFrame([(1, 10.0), (2, 5.5)], ["id", "amount"])
        result = require_positive(df, columns=["amount"])
        assert result.count() == 2

    def test_raises_on_zero(self, spark: SparkSession) -> None:
        df = spark.createDataFrame([(1, 0.0)], ["id", "amount"])
        with pytest.raises(ValidationError, match="amount"):
            require_positive(df, columns=["amount"])

    def test_raises_on_negative(self, spark: SparkSession) -> None:
        df = spark.createDataFrame([(1, -5.0)], ["id", "amount"])
        with pytest.raises(ValidationError, match="amount"):
            require_positive(df, columns=["amount"])


@pytest.mark.spark
class TestRequireUnique:
    def test_passes_when_unique(self, spark: SparkSession) -> None:
        df = spark.createDataFrame([(1,), (2,), (3,)], ["id"])
        result = require_unique(df, key_columns=["id"])
        assert result.count() == 3

    def test_raises_on_duplicates(self, spark: SparkSession) -> None:
        df = spark.createDataFrame([(1,), (1,), (2,)], ["id"])
        with pytest.raises(ValidationError, match="Duplicate"):
            require_unique(df, key_columns=["id"])


@pytest.mark.spark
class TestFlagInvalidEmails:
    def test_flags_invalid(self, spark: SparkSession) -> None:
        df = spark.createDataFrame(
            [("good@test.com",), ("bad-email",), (None,)],
            ["email"],
        )
        result = flag_invalid_emails(df)
        flags = [row["_invalid_email"] for row in result.orderBy("email").collect()]
        # null sorts first, then "bad-email", then "good@test.com"
        assert flags == [True, True, False]
