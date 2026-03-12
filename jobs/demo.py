"""Demo entrypoint: showcase the customer-orders pipeline in a venv.

Designed for quick demonstrations — prints sample input, runs the pipeline,
and displays enriched output + summary stats right in the terminal.

Run:
    uv run python -m jobs.demo
    make demo
    bash scripts/demo.sh
    pwsh scripts/demo.ps1
"""

from __future__ import annotations

import logging
import os
import sys

from openspark.config.settings import Settings
from openspark.core.logging import configure_logging
from openspark.io.readers import CsvReader
from openspark.io.writers import ParquetWriter
from openspark.pipelines.customer_orders import CustomerOrdersIO, run
from openspark.platform.local import LocalPlatform

logger = logging.getLogger(__name__)

DIVIDER = "=" * 72


def _banner(title: str) -> None:
    print(f"\n{DIVIDER}")
    print(f"  {title}")
    print(DIVIDER)


def run_demo() -> None:
    """Run the customer-orders pipeline with verbose demo output."""
    configure_logging()
    os.environ.setdefault("OPENSPARK_ENV", "local")
    settings = Settings()

    _banner("OpenSpark Demo — Customer-Orders Pipeline")
    print(f"  Environment : {settings.env}")
    print(f"  Spark master: {settings.spark_master}")
    print(f"  Input path  : {settings.input_base_path}")
    print(f"  Output path : {settings.output_base_path}")

    # ── Create session ────────────────────────────────────────────────
    _banner("Creating SparkSession")
    platform = LocalPlatform(settings)
    spark = platform.get_session()
    print(f"  Spark version: {spark.version}")
    print(f"  App name     : {spark.sparkContext.appName}")

    # ── Wire IO ───────────────────────────────────────────────────────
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
            path=platform.resolve_path("customer_orders_demo", base="output"),
            mode="overwrite",
        ),
    )

    try:
        # ── Show raw inputs ───────────────────────────────────────────
        _banner("Input: Customers (raw CSV)")
        customers_df = io.customers_reader.read(spark)
        customers_df.show(truncate=False)
        print(f"  Rows: {customers_df.count()}")

        _banner("Input: Orders (raw CSV)")
        orders_df = io.orders_reader.read(spark)
        orders_df.show(truncate=False)
        print(f"  Rows: {orders_df.count()}")

        # ── Run pipeline ──────────────────────────────────────────────
        _banner("Running Pipeline: clean -> validate -> enrich -> write")
        result = run(spark, io)

        # ── Show output ───────────────────────────────────────────────
        _banner("Output: Enriched Customer-Orders")
        result.show(truncate=False)

        # ── Summary stats ─────────────────────────────────────────────
        _banner("Summary")
        row_count = result.count()
        print(f"  Output rows       : {row_count}")
        print(f"  Unique customers  : {result.select('customer_id').distinct().count()}")
        print(f"  Unique products   : {result.select('product').distinct().count()}")

        from pyspark.sql import functions as F

        agg = result.agg(
            F.sum("line_total").alias("total_revenue"),
            F.avg("line_total").alias("avg_order_value"),
            F.min("order_date").alias("earliest_order"),
            F.max("order_date").alias("latest_order"),
        ).collect()[0]

        print(f"  Total revenue     : ${agg['total_revenue']:,.2f}")
        print(f"  Avg order value   : ${agg['avg_order_value']:,.2f}")
        print(f"  Date range        : {agg['earliest_order']} to {agg['latest_order']}")

        output_path = platform.resolve_path("customer_orders_demo", base="output")
        print(f"  Parquet written to: {output_path}")

        _banner("Demo Complete")
        print("  The pipeline ran successfully in a local Python venv.")
        print("  No Docker or cloud infrastructure required.\n")

    except Exception:
        logger.exception("Demo pipeline failed")
        sys.exit(1)
    finally:
        spark.stop()


if __name__ == "__main__":
    run_demo()
