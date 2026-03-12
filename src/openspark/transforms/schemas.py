"""Explicit schema definitions for known datasets.

Defining schemas up front provides:
  - Fail-fast on unexpected input shapes
  - Documentation of expected data contracts
  - Faster reads (no inferSchema pass)
"""

from pyspark.sql.types import (
    DateType,
    DoubleType,
    IntegerType,
    StringType,
    StructField,
    StructType,
)

CUSTOMERS_SCHEMA = StructType(
    [
        StructField("customer_id", IntegerType(), nullable=False),
        StructField("name", StringType(), nullable=False),
        StructField("email", StringType(), nullable=True),
        StructField("country", StringType(), nullable=True),
        StructField("signup_date", DateType(), nullable=True),
    ]
)

ORDERS_SCHEMA = StructType(
    [
        StructField("order_id", IntegerType(), nullable=False),
        StructField("customer_id", IntegerType(), nullable=False),
        StructField("product", StringType(), nullable=False),
        StructField("quantity", IntegerType(), nullable=False),
        StructField("unit_price", DoubleType(), nullable=False),
        StructField("order_date", DateType(), nullable=True),
        StructField("status", StringType(), nullable=True),
    ]
)

CUSTOMER_ORDERS_OUTPUT_SCHEMA = StructType(
    [
        StructField("customer_id", IntegerType(), nullable=False),
        StructField("name", StringType(), nullable=False),
        StructField("email_domain", StringType(), nullable=True),
        StructField("country", StringType(), nullable=True),
        StructField("order_id", IntegerType(), nullable=False),
        StructField("product", StringType(), nullable=False),
        StructField("quantity", IntegerType(), nullable=False),
        StructField("unit_price", DoubleType(), nullable=False),
        StructField("line_total", DoubleType(), nullable=False),
        StructField("order_date", DateType(), nullable=True),
        StructField("status", StringType(), nullable=True),
    ]
)
