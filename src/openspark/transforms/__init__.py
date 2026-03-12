"""Reusable, composable DataFrame transformation functions.

Every public function in this package follows the same signature convention:

    def transform_name(df: DataFrame, ...) -> DataFrame

This makes transformations:
  - Easy to test (input DataFrame in, output DataFrame out)
  - Easy to compose (chain with .transform() or functional piping)
  - Platform-agnostic (no IO, no session creation, no side effects)
"""
