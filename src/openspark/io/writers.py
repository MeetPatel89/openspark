"""Concrete writer implementations."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from pyspark.sql import DataFrame

from openspark.io.base import DataWriter

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CsvWriter(DataWriter):
    """Write a DataFrame as CSV."""

    path: str
    mode: str = "overwrite"
    header: bool = True
    options: dict[str, str] = field(default_factory=dict)

    def write(self, df: DataFrame) -> None:
        logger.info("Writing CSV to %s (mode=%s)", self.path, self.mode)
        df.write.options(**self.options).option("header", str(self.header)).mode(self.mode).csv(
            self.path
        )


@dataclass(frozen=True)
class ParquetWriter(DataWriter):
    """Write a DataFrame as Parquet."""

    path: str
    mode: str = "overwrite"
    partition_by: list[str] | None = None
    options: dict[str, str] = field(default_factory=dict)

    def write(self, df: DataFrame) -> None:
        logger.info("Writing Parquet to %s (mode=%s)", self.path, self.mode)
        writer = df.write.options(**self.options).mode(self.mode)
        if self.partition_by:
            writer = writer.partitionBy(*self.partition_by)
        writer.parquet(self.path)


@dataclass(frozen=True)
class DeltaWriter(DataWriter):
    """Write a DataFrame as Delta Lake (requires delta-spark)."""

    path: str
    mode: str = "overwrite"
    partition_by: list[str] | None = None
    options: dict[str, str] = field(default_factory=dict)

    def write(self, df: DataFrame) -> None:
        logger.info("Writing Delta to %s (mode=%s)", self.path, self.mode)
        writer = df.write.format("delta").options(**self.options).mode(self.mode)
        if self.partition_by:
            writer = writer.partitionBy(*self.partition_by)
        writer.save(self.path)
