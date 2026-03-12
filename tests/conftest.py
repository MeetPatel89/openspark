"""Root conftest - shared fixtures available to all test modules."""

from __future__ import annotations

import os

import pytest
from pyspark.sql import SparkSession

# Force test environment for all tests
os.environ["OPENSPARK_ENV"] = "test"


@pytest.fixture(scope="session")
def spark() -> SparkSession:
    """Session-scoped local SparkSession for tests.

    Using session scope avoids the overhead of starting a new JVM for every
    test. The session is shared across all tests, which is safe as long as
    tests do not mutate global Spark state.
    """
    session = (
        SparkSession.builder.master("local[2]")
        .appName("openspark-tests")
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.ui.enabled", "false")
        .config("spark.driver.host", "localhost")
        .getOrCreate()
    )
    session.sparkContext.setLogLevel("ERROR")
    yield session
    session.stop()
