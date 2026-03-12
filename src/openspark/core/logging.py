"""Centralised logging setup.

Call ``configure_logging()`` once at application startup (e.g. in job
entrypoints). Library code should just use ``logging.getLogger(__name__)``.
"""

from __future__ import annotations

import logging
import sys


def configure_logging(level: int = logging.INFO) -> None:
    """Set up root logger with a consistent format."""
    root = logging.getLogger()
    root.setLevel(level)

    if not root.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter(
                fmt="%(asctime)s [%(levelname)-7s] %(name)s: %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
        )
        root.addHandler(handler)

    # Quiet down noisy Spark/Py4J loggers
    for noisy in ("py4j", "py4j.java_gateway", "org.apache.spark"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
