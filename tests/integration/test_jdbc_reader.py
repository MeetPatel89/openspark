"""Integration test example for JDBC connectivity.

These tests are skipped by default (marked ``integration``).
Run them explicitly with:  pytest -m integration

They require:
  - A running database (e.g. PostgreSQL via docker compose)
  - The JDBC driver jar on the Spark classpath
  - JDBC_URL, JDBC_USER, JDBC_PASSWORD environment variables
"""

from __future__ import annotations

import os

import pytest
from pyspark.sql import SparkSession

from openspark.io.connectors.jdbc import JdbcReader

pytestmark = pytest.mark.integration


@pytest.fixture()
def jdbc_env() -> dict[str, str]:
    """Load JDBC settings from environment; skip if not configured."""
    url = os.getenv("JDBC_URL")
    if not url:
        pytest.skip("JDBC_URL not set - skipping integration test")
    return {
        "url": url,
        "user": os.getenv("JDBC_USER", ""),
        "password": os.getenv("JDBC_PASSWORD", ""),
    }


class TestJdbcReader:
    def test_can_read_table(self, spark: SparkSession, jdbc_env: dict[str, str]) -> None:
        reader = JdbcReader(
            url=jdbc_env["url"],
            table="information_schema.tables",
            user=jdbc_env["user"],
            password=jdbc_env["password"],
        )
        df = reader.read(spark)
        assert df.count() > 0
