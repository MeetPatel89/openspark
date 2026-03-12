"""Local development platform adapter."""

from __future__ import annotations

from pyspark.sql import SparkSession

from openspark.core.session import create_session
from openspark.platform.base import PlatformAdapter


class LocalPlatform(PlatformAdapter):
    """Runs Spark locally - for development and testing."""

    def get_session(self) -> SparkSession:
        return create_session(self.settings)
