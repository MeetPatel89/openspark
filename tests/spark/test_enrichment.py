"""Tests for enrichment transformations."""

from __future__ import annotations

import pytest
from pyspark.sql import SparkSession

from openspark.transforms.enrichment import add_line_total, join_customers_orders


@pytest.mark.spark
class TestAddLineTotal:
    def test_computes_quantity_times_price(self, spark: SparkSession) -> None:
        df = spark.createDataFrame(
            [(1, 3, 10.0), (2, 2, 25.50)],
            ["order_id", "quantity", "unit_price"],
        )
        result = add_line_total(df)
        totals = [row["line_total"] for row in result.orderBy("order_id").collect()]
        assert totals == [30.0, 51.0]

    def test_handles_zero_quantity(self, spark: SparkSession) -> None:
        df = spark.createDataFrame([(1, 0, 10.0)], ["order_id", "quantity", "unit_price"])
        result = add_line_total(df)
        assert result.collect()[0]["line_total"] == 0.0


@pytest.mark.spark
class TestJoinCustomersOrders:
    def test_inner_join(self, spark: SparkSession) -> None:
        customers = spark.createDataFrame(
            [(1, "Alice"), (2, "Bob"), (3, "Charlie")],
            ["customer_id", "name"],
        )
        orders = spark.createDataFrame(
            [(101, 1, "Widget"), (102, 2, "Gadget")],
            ["order_id", "customer_id", "product"],
        )
        result = join_customers_orders(customers, orders)

        # Inner join: Charlie has no orders, so should be excluded
        assert result.count() == 2

        # Verify no duplicate customer_id column
        assert result.columns.count("customer_id") == 1

    def test_join_produces_expected_schema(self, spark: SparkSession) -> None:
        customers = spark.createDataFrame([(1, "Alice")], ["customer_id", "name"])
        orders = spark.createDataFrame([(101, 1, "Widget")], ["order_id", "customer_id", "product"])
        result = join_customers_orders(customers, orders)
        assert set(result.columns) == {"customer_id", "name", "order_id", "product"}
