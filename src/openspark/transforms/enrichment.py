"""Enrichment transformations - add derived columns and join datasets."""

from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def add_line_total(
    df: DataFrame,
    quantity_col: str = "quantity",
    price_col: str = "unit_price",
    target_col: str = "line_total",
) -> DataFrame:
    """Compute ``quantity * unit_price`` and add as a new column."""
    return df.withColumn(
        target_col,
        F.round(F.col(quantity_col).cast("double") * F.col(price_col).cast("double"), 2),
    )


def join_customers_orders(
    customers: DataFrame,
    orders: DataFrame,
    join_col: str = "customer_id",
) -> DataFrame:
    """Inner-join customers and orders on the customer key.

    Drops the duplicate join column from the right side.
    """
    return customers.join(orders, on=join_col, how="inner")


def add_order_age_days(
    df: DataFrame,
    date_col: str = "order_date",
    target_col: str = "order_age_days",
) -> DataFrame:
    """Add a column with the number of days between the order date and today."""
    return df.withColumn(target_col, F.datediff(F.current_date(), F.col(date_col)))
