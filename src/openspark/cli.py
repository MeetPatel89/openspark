"""Minimal CLI entrypoint.

This provides a ``openspark`` console script for quick local runs.
For production deployments, use the job entrypoints in the ``jobs/`` directory
or submit via spark-submit.
"""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="openspark",
        description="Run openspark pipelines locally.",
    )
    parser.add_argument(
        "pipeline",
        choices=["customer-orders"],
        help="Name of the pipeline to run.",
    )
    parser.add_argument(
        "--env",
        default="local",
        help="Environment name (default: local). Maps to conf/<env>.yaml.",
    )
    args = parser.parse_args(argv)

    # Lazy imports so the CLI starts fast and only loads Spark when needed.
    import os

    os.environ.setdefault("OPENSPARK_ENV", args.env)

    from openspark.core.logging import configure_logging

    configure_logging()

    if args.pipeline == "customer-orders":
        from jobs.run_customer_orders import run_job

        run_job()
    else:
        print(f"Unknown pipeline: {args.pipeline}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
