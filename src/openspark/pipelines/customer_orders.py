"""Customer-orders pipeline.

This module defines a complete pipeline that:
1. Reads customers and orders data
2. Cleans and normalizes inputs
3. Joins and enriches the data
4. Validates business rules
5. Writes the result

The pipeline function receives its IO dependencies as arguments, making it
fully testable and platform-agnostic.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from pyspark.sql import DataFrame, SparkSession

from openspark.io.base import DataReader, DataWriter
from openspark.transforms.cleaning import (
    drop_duplicates_by_key,
    extract_email_domain,
    normalize_country,
    normalize_email,
)
from openspark.transforms.enrichment import add_line_total, join_customers_orders
from openspark.transforms.validation import (
    log_row_counts,
    require_no_nulls,
    require_positive,
)

logger = logging.getLogger(__name__)


@dataclass
class CustomerOrdersIO:
    """IO dependencies for the customer-orders pipeline.

    By grouping readers and writers in a dataclass, we make the pipeline's
    external dependencies explicit and easy to swap per environment.
    """

    customers_reader: DataReader
    orders_reader: DataReader
    output_writer: DataWriter


def run(spark: SparkSession, io: CustomerOrdersIO) -> DataFrame:
    """Execute the customer-orders pipeline end-to-end.

    Parameters
    ----------
    spark:
        Active SparkSession (injected by the job entrypoint).
    io:
        Readers and writers for this pipeline's data sources/sinks.

    Returns
    -------
    DataFrame
        The final enriched and validated output. Also written via ``io.output_writer``.
    """
    logger.info("Starting customer-orders pipeline")

    # ── Read ─────────────────────────────────────────────────────────────
    customers_raw = io.customers_reader.read(spark)
    orders_raw = io.orders_reader.read(spark)

    # ── Clean ────────────────────────────────────────────────────────────
    customers = (
        customers_raw.transform(normalize_email)
        .transform(extract_email_domain)
        .transform(normalize_country)
        .transform(drop_duplicates_by_key, key_columns=["customer_id"])
        .transform(log_row_counts, label="customers_cleaned")
    )

    orders = orders_raw.transform(drop_duplicates_by_key, key_columns=["order_id"]).transform(
        log_row_counts, label="orders_cleaned"
    )

    # ── Validate inputs ──────────────────────────────────────────────────
    customers = require_no_nulls(customers, columns=["customer_id", "name"])
    orders = require_no_nulls(orders, columns=["order_id", "customer_id", "product"])
    orders = require_positive(orders, columns=["quantity", "unit_price"])

    # ── Enrich ───────────────────────────────────────────────────────────
    enriched = join_customers_orders(customers, orders).transform(add_line_total)

    result = enriched.select(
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
    )
    result = log_row_counts(result, label="output")

    # ── Write ────────────────────────────────────────────────────────────
    io.output_writer.write(result)
    logger.info("Customer-orders pipeline complete")
    return result
