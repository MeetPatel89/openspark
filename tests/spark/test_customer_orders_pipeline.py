"""End-to-end test for the customer-orders pipeline.

This test wires the pipeline with in-memory readers/writers to verify the
full transformation chain without touching the filesystem.
"""

from __future__ import annotations

import pytest
from pyspark.sql import DataFrame, SparkSession

from openspark.io.base import DataReader, DataWriter
from openspark.pipelines.customer_orders import CustomerOrdersIO, run

# ── In-memory test doubles ──────────────────────────────────────────────────


class InMemoryReader(DataReader):
    """Reader that returns a pre-built DataFrame."""

    def __init__(self, df: DataFrame) -> None:
        self._df = df

    def read(self, spark: SparkSession) -> DataFrame:
        return self._df


class InMemoryWriter(DataWriter):
    """Writer that captures the DataFrame for later assertion."""

    def __init__(self) -> None:
        self.written: DataFrame | None = None

    def write(self, df: DataFrame) -> None:
        self.written = df


# ── Tests ───────────────────────────────────────────────────────────────────


@pytest.mark.spark
class TestCustomerOrdersPipeline:
    def test_end_to_end(self, spark: SparkSession) -> None:
        customers = spark.createDataFrame(
            [
                (1, "Alice Johnson", "alice@example.com", "us", "2023-01-15"),
                (2, "Bob Smith", "bob@test.org", " GB ", "2023-02-20"),
            ],
            ["customer_id", "name", "email", "country", "signup_date"],
        )
        orders = spark.createDataFrame(
            [
                (101, 1, "Widget A", 2, 29.99, "2024-01-10", "completed"),
                (102, 1, "Widget B", 1, 49.99, "2024-01-15", "completed"),
                (103, 2, "Gadget X", 5, 9.99, "2024-01-20", "shipped"),
            ],
            [
                "order_id",
                "customer_id",
                "product",
                "quantity",
                "unit_price",
                "order_date",
                "status",
            ],
        )

        writer = InMemoryWriter()
        io = CustomerOrdersIO(
            customers_reader=InMemoryReader(customers),
            orders_reader=InMemoryReader(orders),
            output_writer=writer,
        )

        result = run(spark, io)

        # Pipeline should produce 3 output rows (all orders have matching customers)
        assert result.count() == 3

        # Writer should have received the data
        assert writer.written is not None
        assert writer.written.count() == 3

        # Verify enrichment: line_total should be quantity * unit_price
        row_101 = result.where("order_id = 101").collect()[0]
        assert row_101["line_total"] == pytest.approx(59.98)

        # Verify cleaning: country should be uppercased and trimmed
        row_103 = result.where("order_id = 103").collect()[0]
        assert row_103["country"] == "GB"

        # Verify email domain extraction
        assert row_101["email_domain"] == "example.com"

    def test_output_columns(self, spark: SparkSession) -> None:
        customers = spark.createDataFrame(
            [(1, "Alice", "a@b.com", "US", "2023-01-01")],
            ["customer_id", "name", "email", "country", "signup_date"],
        )
        orders = spark.createDataFrame(
            [(101, 1, "Widget", 1, 10.0, "2024-01-01", "completed")],
            [
                "order_id",
                "customer_id",
                "product",
                "quantity",
                "unit_price",
                "order_date",
                "status",
            ],
        )

        writer = InMemoryWriter()
        io = CustomerOrdersIO(
            customers_reader=InMemoryReader(customers),
            orders_reader=InMemoryReader(orders),
            output_writer=writer,
        )

        result = run(spark, io)

        expected_columns = [
            "customer_id",
            "name",
            "email_domain",
            "country",
            "order_id",
            "product",
            "quantity",
            "unit_price",
            "line_total",
            "order_date",
            "status",
        ]
        assert result.columns == expected_columns
