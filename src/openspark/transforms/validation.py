"""Data validation helpers.

These functions check business rules and data quality constraints. They
return the validated DataFrame (optionally with a ``_validation_errors``
column) or raise on fatal violations.
"""

from __future__ import annotations

import logging

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Raised when a critical data quality check fails."""


def require_no_nulls(df: DataFrame, columns: list[str]) -> DataFrame:
    """Raise ``ValidationError`` if any of the specified columns contain nulls."""
    for col_name in columns:
        null_count = df.where(F.col(col_name).isNull()).count()
        if null_count > 0:
            raise ValidationError(f"Column '{col_name}' has {null_count} null value(s)")
    return df


def require_positive(df: DataFrame, columns: list[str]) -> DataFrame:
    """Raise ``ValidationError`` if any numeric column has non-positive values."""
    for col_name in columns:
        bad_count = df.where(F.col(col_name) <= 0).count()
        if bad_count > 0:
            raise ValidationError(f"Column '{col_name}' has {bad_count} non-positive value(s)")
    return df


def require_unique(df: DataFrame, key_columns: list[str]) -> DataFrame:
    """Raise ``ValidationError`` if the key columns are not unique."""
    total = df.count()
    distinct = df.select(key_columns).distinct().count()
    if total != distinct:
        raise ValidationError(
            f"Duplicate rows detected on key {key_columns}: {total} total vs {distinct} distinct"
        )
    return df


def flag_invalid_emails(
    df: DataFrame,
    col_name: str = "email",
    flag_col: str = "_invalid_email",
) -> DataFrame:
    """Add a boolean flag column for rows with invalid email format."""
    email_regex = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return df.withColumn(
        flag_col,
        ~F.col(col_name).rlike(email_regex) | F.col(col_name).isNull(),
    )


def filter_valid_rows(df: DataFrame, flag_col: str = "_invalid_email") -> DataFrame:
    """Keep only rows where the flag column is False, then drop the flag."""
    return df.where(~F.col(flag_col)).drop(flag_col)


def log_row_counts(df: DataFrame, label: str) -> DataFrame:
    """Log the row count of a DataFrame. Useful as a pipeline checkpoint."""
    count = df.count()
    logger.info("[%s] row count: %d", label, count)
    return df
