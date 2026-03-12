"""Abstract reader / writer contracts.

The IO layer isolates all side-effectful read/write operations behind a thin
interface so that:
* Transformation logic never touches storage directly.
* Readers/writers can be swapped per environment (local files, ABFSS, JDBC …).
* Tests can supply in-memory DataFrames without touching the filesystem.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from pyspark.sql import DataFrame, SparkSession


class DataReader(ABC):
    """Read a DataFrame from an external source."""

    @abstractmethod
    def read(self, spark: SparkSession) -> DataFrame: ...


class DataWriter(ABC):
    """Write a DataFrame to an external sink."""

    @abstractmethod
    def write(self, df: DataFrame) -> None: ...
