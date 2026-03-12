"""Platform adapter interface.

A platform adapter encapsulates the differences between runtime environments:
  - How a SparkSession is obtained
  - Where data lives (local paths vs cloud storage URIs)
  - What Spark configuration is needed

Job entrypoints use an adapter to stay portable.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from pyspark.sql import SparkSession

from openspark.config.settings import Settings


class PlatformAdapter(ABC):
    """Base class for platform-specific Spark setup."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or Settings()

    @abstractmethod
    def get_session(self) -> SparkSession:
        """Return a SparkSession appropriate for this platform."""
        ...

    def resolve_path(self, relative_path: str, base: str = "input") -> str:
        """Resolve a logical path to a platform-specific URI.

        Override this in subclasses that need to map local relative paths
        to cloud storage URIs (abfss://, dbfs://, etc.).
        """
        if base == "output":
            return f"{self.settings.output_base_path}/{relative_path}"
        return f"{self.settings.input_base_path}/{relative_path}"
