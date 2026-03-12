"""Azure Databricks platform adapter.

On Databricks the SparkSession is pre-configured and available as ``spark``
in the notebook/job runtime. This adapter retrieves it and applies any
extra configuration from settings.

Usage from a Databricks notebook or job:

    from openspark.platform.databricks import DatabricksPlatform
    platform = DatabricksPlatform()
    spark = platform.get_session()
"""

from __future__ import annotations

from pyspark.sql import SparkSession

from openspark.platform.base import PlatformAdapter


class DatabricksPlatform(PlatformAdapter):
    """Adapter for Azure Databricks (or any Databricks workspace)."""

    def get_session(self) -> SparkSession:
        # On Databricks, getActiveSession() returns the pre-configured session.
        session = SparkSession.getActiveSession()
        if session is None:
            raise RuntimeError(
                "No active SparkSession found. "
                "DatabricksPlatform must be used inside a Databricks runtime."
            )
        return session

    def resolve_path(self, relative_path: str, base: str = "input") -> str:
        """On Databricks, paths typically use abfss:// or dbfs:// URIs.

        The base paths are configured in settings (via environment variables
        set in the Databricks job/cluster configuration).
        """
        return super().resolve_path(relative_path, base)
