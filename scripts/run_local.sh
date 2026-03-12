#!/usr/bin/env bash
# Run the sample pipeline locally with default settings.
# Usage: bash scripts/run_local.sh

set -euo pipefail

export OPENSPARK_ENV="${OPENSPARK_ENV:-local}"

echo "Running customer-orders pipeline (env=$OPENSPARK_ENV)"
uv run python -m jobs.run_customer_orders
