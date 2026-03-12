"""Microsoft Fabric platform adapter.

In Fabric Spark notebooks, the SparkSession is pre-created and available
as ``spark``. Fabric uses OneLake paths (abfss:// backed by ADLS Gen2).

Usage from a Fabric notebook:

    from openspark.platform.fabric import FabricPlatform
    platform = FabricPlatform()
    spark = platform.get_session()

To use openspark library code in Fabric:
  1. Build a wheel: ``python -m build``
  2. Upload the .whl to your Fabric lakehouse Files section
  3. Install in a notebook cell: ``%pip install /lakehouse/default/Files/openspark-0.1.0-py3-none-any.whl``
  4. Or attach it to the Spark environment via Fabric workspace settings
"""

from __future__ import annotations

from pyspark.sql import SparkSession

from openspark.platform.base import PlatformAdapter


class FabricPlatform(PlatformAdapter):
    """Adapter for Microsoft Fabric Spark environments."""

    def get_session(self) -> SparkSession:
        session = SparkSession.getActiveSession()
        if session is None:
            raise RuntimeError(
                "No active SparkSession found. "
                "FabricPlatform must be used inside a Fabric Spark runtime."
            )
        return session

    def resolve_path(self, relative_path: str, base: str = "input") -> str:
        """Fabric paths typically follow OneLake conventions.

        Example base paths (set via settings / environment variables):
          - abfss://<container>@onelake.dfs.fabric.microsoft.com/<workspace>/<lakehouse>/...
          - /lakehouse/default/Files/...  (shorthand inside notebooks)
        """
        return super().resolve_path(relative_path, base)
