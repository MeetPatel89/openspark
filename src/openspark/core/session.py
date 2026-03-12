"""Spark session factory.

This is the **only** place in the library that creates SparkSession objects.
All other code receives a session via dependency injection (function argument).

The factory applies environment-specific Spark configuration from the config
system, and handles classpath, proxy, and CA certificate concerns so that
Spark's Ivy resolver works behind corporate proxies.
"""

from __future__ import annotations

import glob
import logging
import os
import platform as stdlib_platform
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from pyspark.sql import SparkSession

from openspark.config.settings import Settings

logger = logging.getLogger(__name__)


def create_session(settings: Settings | None = None) -> SparkSession:
    """Build a SparkSession from the given settings.

    Parameters
    ----------
    settings:
        Application settings. If *None*, loads from the current environment.
    """
    if settings is None:
        settings = Settings()

    # Set JAVA_HOME before anything touches the JVM
    if settings.java_home:
        os.environ["JAVA_HOME"] = settings.java_home
        logger.info("JAVA_HOME set to %s", settings.java_home)

    builder = SparkSession.builder.appName(settings.app_name).master(settings.spark_master)

    # Apply any extra Spark config from settings
    for key, value in settings.spark_config.items():
        builder = builder.config(key, value)

    # ── JAR resolution (two complementary mechanisms) ──────────────────
    #
    # 1. spark.jars.packages: Maven coordinates resolved at runtime via
    #    Spark's Ivy resolver. Best for local dev and CI.
    #
    # 2. spark.jars: Pre-downloaded .jar files from docker/jars/. Best for
    #    Docker images and air-gapped environments. Populated by
    #    scripts/fetch_jars.py from the declarative jars/manifest.yaml.
    #
    # Both can be active at the same time. Spark merges them.

    if settings.spark_jars_packages:
        packages_csv = ",".join(settings.spark_jars_packages)
        builder = builder.config("spark.jars.packages", packages_csv)
        logger.info("Maven packages: %s", packages_csv)

    local_jars = _collect_jars(settings.spark_jars_dir)
    if local_jars:
        builder = builder.config("spark.jars", ",".join(local_jars))
        logger.info("Local jars: %d file(s) from %s", len(local_jars), settings.spark_jars_dir)

    # ── Corporate network: proxy, CA, Maven mirror, Ivy cache ────────
    builder = _apply_corporate_config(builder, settings)

    # ── Disk / temp directory overrides ───────────────────────────────
    builder = _apply_local_dir_config(builder, settings)

    session = builder.getOrCreate()

    # Set log level on the JVM side
    session.sparkContext.setLogLevel(settings.spark_log_level)

    logger.info(
        "SparkSession created: app=%s, master=%s, env=%s",
        settings.app_name,
        settings.spark_master,
        settings.env,
    )
    return session


def _apply_corporate_config(
    builder: SparkSession.Builder,
    settings: Settings,
) -> SparkSession.Builder:
    """Inject proxy, CA trust, and Maven mirror settings into Spark config.

    These are needed for Spark's Ivy resolver to reach Maven repos behind
    corporate proxies with SSL interception.
    """
    extra_java_opts: list[str] = []

    # Proxy: Spark's Ivy resolver uses Java's HTTP client, so proxy must
    # be configured as JVM system properties.
    proxy_url = settings.https_proxy or settings.http_proxy
    if proxy_url:
        parsed = urlparse(proxy_url)
        host = parsed.hostname or ""
        port = str(parsed.port or 8080)
        extra_java_opts += [
            f"-Dhttp.proxyHost={host}",
            f"-Dhttp.proxyPort={port}",
            f"-Dhttps.proxyHost={host}",
            f"-Dhttps.proxyPort={port}",
        ]
        if settings.no_proxy:
            # Java expects pipe-separated, but Spark also accepts comma
            no_proxy_java = settings.no_proxy.replace(",", "|")
            extra_java_opts.append(f"-Dhttp.nonProxyHosts={no_proxy_java}")
        logger.info("Spark JVM proxy configured via %s:%s", host, port)

    # SSL/TLS: If the corporate CA is imported into a custom Java keystore,
    # point the JVM's trust store at it.
    if settings.java_cacerts_path:
        extra_java_opts += [
            f"-Djavax.net.ssl.trustStore={settings.java_cacerts_path}",
            "-Djavax.net.ssl.trustStorePassword=changeit",
        ]
        logger.info("Spark JVM trust store: %s", settings.java_cacerts_path)

    # Merge with any existing extraJavaOptions from spark_config
    if extra_java_opts:
        existing = settings.spark_config.get("spark.driver.extraJavaOptions", "")
        merged = (existing + " " + " ".join(extra_java_opts)).strip()
        builder = builder.config("spark.driver.extraJavaOptions", merged)

    # Maven mirror: redirect Ivy resolution to an internal Artifactory/Nexus
    if settings.maven_repo_url:
        builder = builder.config("spark.jars.repositories", settings.maven_repo_url)
        logger.info("Maven repository: %s", settings.maven_repo_url)

    # Ivy cache: move off network home directories to a local path
    if settings.ivy_cache_dir:
        builder = builder.config("spark.jars.ivy", settings.ivy_cache_dir)
        logger.info("Ivy cache: %s", settings.ivy_cache_dir)

    return builder


def _apply_local_dir_config(
    builder: SparkSession.Builder,
    settings: Settings,
) -> SparkSession.Builder:
    """Set Spark temp/warehouse dirs to avoid network drives and disk quotas."""
    if settings.spark_local_dir:
        builder = builder.config("spark.local.dir", settings.spark_local_dir)

    # On Windows, redirect Derby metastore to a temp dir to avoid
    # permission errors on network-mounted home directories.
    if stdlib_platform.system() == "Windows":
        derby_dir = os.path.join(tempfile.gettempdir(), "openspark-derby")
        warehouse_dir = os.path.join(tempfile.gettempdir(), "openspark-warehouse")
        builder = builder.config(
            "spark.driver.extraJavaOptions",
            builder._options.get("spark.driver.extraJavaOptions", "")
            + f" -Dderby.system.home={derby_dir}",
        )
        builder = builder.config("spark.sql.warehouse.dir", warehouse_dir)

    return builder


def _collect_jars(jars_dir: str | None) -> list[str]:
    """Discover .jar files in the given directory."""
    if not jars_dir:
        return []
    jar_path = Path(jars_dir)
    if not jar_path.is_dir():
        return []
    return sorted(glob.glob(str(jar_path / "*.jar")))
