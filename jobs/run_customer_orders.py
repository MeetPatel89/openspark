"""Job entrypoint: Customer-Orders pipeline.

This is a thin "wiring" layer that:
  1. Configures logging
  2. Loads settings for the current environment
  3. Creates the SparkSession via the platform adapter
  4. Wires up IO (readers / writers) for this environment
  5. Delegates to the pipeline function

Run locally:
    python -m jobs.run_customer_orders

Run via CLI:
    openspark customer-orders --env local

Run in Docker:
    docker compose run --rm spark-app python -m jobs.run_customer_orders
"""

from __future__ import annotations

import logging
import os

from openspark.config.settings import Settings
from openspark.core.logging import configure_logging
from openspark.io.readers import CsvReader
from openspark.io.writers import ParquetWriter
from openspark.pipelines.customer_orders import CustomerOrdersIO, run
from openspark.platform.local import LocalPlatform

logger = logging.getLogger(__name__)


def run_job() -> None:
    """Wire up and execute the customer-orders pipeline."""
    configure_logging()
    settings = Settings()

    # Platform adapter controls session creation and path resolution
    platform = LocalPlatform(settings)
    spark = platform.get_session()

    # Wire IO for this environment
    io = CustomerOrdersIO(
        customers_reader=CsvReader(
            path=platform.resolve_path("customers.csv"),
            header=True,
            infer_schema=True,
        ),
        orders_reader=CsvReader(
            path=platform.resolve_path("orders.csv"),
            header=True,
            infer_schema=True,
        ),
        output_writer=ParquetWriter(
            path=platform.resolve_path("customer_orders", base="output"),
            mode="overwrite",
        ),
    )

    try:
        result = run(spark, io)
        logger.info("Pipeline succeeded. Output rows: %d", result.count())
    except Exception:
        logger.exception("Pipeline failed")
        raise
    finally:
        spark.stop()


if __name__ == "__main__":
    os.environ.setdefault("OPENSPARK_ENV", "local")
    run_job()
