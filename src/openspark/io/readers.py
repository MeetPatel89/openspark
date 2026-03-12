"""Concrete reader implementations."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql.types import StructType

from openspark.io.base import DataReader

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CsvReader(DataReader):
    """Read a CSV file or directory."""

    path: str
    header: bool = True
    infer_schema: bool = True
    schema: StructType | None = None
    options: dict[str, str] = field(default_factory=dict)

    def read(self, spark: SparkSession) -> DataFrame:
        logger.info("Reading CSV from %s", self.path)
        reader = spark.read.options(**self.options).option("header", str(self.header))
        if self.schema is not None:
            reader = reader.schema(self.schema)
        elif self.infer_schema:
            reader = reader.option("inferSchema", "true")
        return reader.csv(self.path)


@dataclass(frozen=True)
class ParquetReader(DataReader):
    """Read Parquet files."""

    path: str
    options: dict[str, str] = field(default_factory=dict)

    def read(self, spark: SparkSession) -> DataFrame:
        logger.info("Reading Parquet from %s", self.path)
        return spark.read.options(**self.options).parquet(self.path)


@dataclass(frozen=True)
class DeltaReader(DataReader):
    """Read a Delta Lake table (requires delta-spark on the classpath)."""

    path: str
    options: dict[str, str] = field(default_factory=dict)

    def read(self, spark: SparkSession) -> DataFrame:
        logger.info("Reading Delta from %s", self.path)
        return spark.read.format("delta").options(**self.options).load(self.path)
