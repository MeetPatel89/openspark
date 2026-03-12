"""Application settings.

Layered configuration with these priorities (highest wins):
1. Environment variables (prefixed ``OPENSPARK_``)
2. Standard environment variables (``HTTP_PROXY``, ``JAVA_HOME``, etc.)
3. YAML config file for the active environment (``conf/<env>.yaml``)
4. Field defaults defined here

Secrets should **only** come from environment variables or a secrets manager
- never from YAML files committed to the repository.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parents[3]  # repo root


def _load_yaml_config(env: str) -> dict[str, Any]:
    """Load the YAML config file for the given environment."""
    config_path = _PROJECT_ROOT / "conf" / f"{env}.yaml"
    if config_path.is_file():
        with open(config_path) as f:
            return yaml.safe_load(f) or {}
    return {}


def _env_fallback(*keys: str) -> str | None:
    """Return the first non-empty env var from the given keys."""
    for key in keys:
        val = os.getenv(key)
        if val:
            return val
    return None


class Settings(BaseSettings):
    """Validated, typed application settings."""

    model_config = SettingsConfigDict(
        env_prefix="OPENSPARK_",
        env_nested_delimiter="__",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Identity ─────────────────────────────────────────────────────────
    env: str = Field(default="local", description="Runtime environment name")
    app_name: str = Field(default="openspark", description="Spark application name")

    # ── Spark ────────────────────────────────────────────────────────────
    spark_master: str = Field(default="local[*]", description="Spark master URL")
    spark_log_level: str = Field(default="WARN")
    spark_jars_dir: str | None = Field(
        default="docker/jars",
        description="Directory containing extra .jar files for the Spark classpath",
    )
    spark_jars_packages: list[str] = Field(
        default_factory=list,
        description=(
            "Maven coordinates for JARs resolved at runtime via Spark's Ivy resolver. "
            "Example: ['org.postgresql:postgresql:42.7.3']"
        ),
    )
    spark_config: dict[str, str] = Field(
        default_factory=dict,
        description="Arbitrary Spark configuration key-value pairs",
    )

    # ── Paths ────────────────────────────────────────────────────────────
    input_base_path: str = Field(default="data/sample")
    output_base_path: str = Field(default="data/output")

    # ── JDBC (optional) ─────────────────────────────────────────────────
    jdbc_url: str | None = None
    jdbc_user: str | None = None
    jdbc_password: str | None = None
    jdbc_driver: str = "org.postgresql.Driver"

    # ── Pipeline options ─────────────────────────────────────────────────
    pipeline_options: dict[str, Any] = Field(default_factory=dict)

    # ── Corporate / network environment ──────────────────────────────────
    # These fields fall back to standard env vars (HTTP_PROXY, JAVA_HOME,
    # etc.) so that corporate proxy and CA settings "just work" without
    # requiring OPENSPARK_-prefixed duplicates.

    http_proxy: str | None = Field(default=None, description="HTTP proxy URL")
    https_proxy: str | None = Field(default=None, description="HTTPS proxy URL")
    no_proxy: str | None = Field(default=None, description="Comma-separated proxy bypass list")

    ca_bundle_path: str | None = Field(
        default=None,
        description="Path to PEM CA bundle for Python/curl (corporate SSL interception)",
    )
    java_cacerts_path: str | None = Field(
        default=None,
        description="Path to Java cacerts keystore with corporate CA imported",
    )
    java_home: str | None = Field(default=None, description="Explicit JAVA_HOME override")

    maven_repo_url: str | None = Field(
        default=None,
        description="Internal Maven mirror (Artifactory/Nexus). Default: Maven Central",
    )
    ivy_cache_dir: str | None = Field(
        default=None,
        description="Local directory for Ivy cache (avoids ~/.ivy2 on network drives)",
    )
    spark_local_dir: str | None = Field(
        default=None,
        description="Local temp directory for Spark shuffle/spill (avoids network home)",
    )

    @model_validator(mode="before")
    @classmethod
    def _merge_yaml_and_env(cls, values: dict[str, Any]) -> dict[str, Any]:
        """Merge YAML config and standard env var fallbacks."""
        env = str(values.get("env") or os.getenv("OPENSPARK_ENV", "local"))
        yaml_values = _load_yaml_config(env)
        # YAML provides defaults; explicit values / env vars win
        merged = {**yaml_values, **{k: v for k, v in values.items() if v is not None}}

        # Fall back to standard (non-prefixed) env vars for corporate settings.
        # Only fill in if neither the OPENSPARK_ var nor config file set a value.
        _fallbacks: dict[str, tuple[str, ...]] = {
            "http_proxy": ("HTTP_PROXY", "http_proxy"),
            "https_proxy": ("HTTPS_PROXY", "https_proxy"),
            "no_proxy": ("NO_PROXY", "no_proxy"),
            "ca_bundle_path": ("REQUESTS_CA_BUNDLE", "SSL_CERT_FILE", "CURL_CA_BUNDLE"),
            "java_home": ("JAVA_HOME",),
        }
        for field_name, env_keys in _fallbacks.items():
            if not merged.get(field_name):
                fallback = _env_fallback(*env_keys)
                if fallback:
                    merged[field_name] = fallback

        return merged
