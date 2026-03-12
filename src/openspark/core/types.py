"""Shared type aliases used across the codebase."""

from __future__ import annotations

from collections.abc import Callable

from pyspark.sql import DataFrame

# A transformation is any function that takes a DataFrame and returns a DataFrame.
# This is the fundamental building block for composable pipelines.
TransformFn = Callable[[DataFrame], DataFrame]
