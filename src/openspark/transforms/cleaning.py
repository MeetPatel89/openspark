"""Data cleaning transformations.

Pure functions: DataFrame in, DataFrame out. No IO, no side effects.
"""

from __future__ import annotations

from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def normalize_email(df: DataFrame, col_name: str = "email") -> DataFrame:
    """Lowercase and trim email addresses."""
    return df.withColumn(col_name, F.lower(F.trim(F.col(col_name))))


def extract_email_domain(
    df: DataFrame,
    source_col: str = "email",
    target_col: str = "email_domain",
) -> DataFrame:
    """Extract the domain part from an email column.

    Returns None for null or malformed emails.
    """
    return df.withColumn(
        target_col,
        F.when(
            F.col(source_col).contains("@"),
            F.split(F.col(source_col), "@").getItem(1),
        ),
    )


def normalize_country(df: DataFrame, col_name: str = "country") -> DataFrame:
    """Uppercase and trim country codes."""
    return df.withColumn(col_name, F.upper(F.trim(F.col(col_name))))


def drop_duplicates_by_key(df: DataFrame, key_columns: list[str]) -> DataFrame:
    """Drop duplicate rows based on the given key columns."""
    return df.dropDuplicates(key_columns)


def trim_string_columns(df: DataFrame) -> DataFrame:
    """Trim whitespace from all string columns."""
    for field in df.schema.fields:
        if str(field.dataType) == "StringType":
            df = df.withColumn(field.name, F.trim(F.col(field.name)))
    return df
