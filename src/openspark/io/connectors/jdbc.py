"""JDBC reader / writer.

Requires the appropriate JDBC driver .jar to be on the Spark classpath.
Place driver jars in ``docker/jars/`` and they will be added automatically
by the session factory.

Common drivers:
  - PostgreSQL: postgresql-42.7.3.jar
  - SQL Server:  mssql-jdbc-12.6.1.jre11.jar
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from pyspark.sql import DataFrame, SparkSession

from openspark.io.base import DataReader, DataWriter

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class JdbcReader(DataReader):
    """Read a table or query via JDBC."""

    url: str
    table: str  # can also be a subquery: "(SELECT ... ) AS t"
    user: str | None = None
    password: str | None = None
    driver: str = "org.postgresql.Driver"
    options: dict[str, str] = field(default_factory=dict)

    def read(self, spark: SparkSession) -> DataFrame:
        logger.info("Reading JDBC table=%s from %s", self.table, self.url)
        reader = (
            spark.read.format("jdbc")
            .option("url", self.url)
            .option("dbtable", self.table)
            .option("driver", self.driver)
        )
        if self.user:
            reader = reader.option("user", self.user)
        if self.password:
            reader = reader.option("password", self.password)
        for k, v in self.options.items():
            reader = reader.option(k, v)
        return reader.load()


@dataclass(frozen=True)
class JdbcWriter(DataWriter):
    """Write a DataFrame to a JDBC table."""

    url: str
    table: str
    mode: str = "append"
    user: str | None = None
    password: str | None = None
    driver: str = "org.postgresql.Driver"
    options: dict[str, str] = field(default_factory=dict)

    def write(self, df: DataFrame) -> None:
        logger.info("Writing JDBC table=%s to %s (mode=%s)", self.table, self.url, self.mode)
        writer = (
            df.write.format("jdbc")
            .option("url", self.url)
            .option("dbtable", self.table)
            .option("driver", self.driver)
            .mode(self.mode)
        )
        if self.user:
            writer = writer.option("user", self.user)
        if self.password:
            writer = writer.option("password", self.password)
        for k, v in self.options.items():
            writer = writer.option(k, v)
        writer.save()
