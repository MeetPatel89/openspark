# CLAUDE.md - Project context for AI assistants

## Project

Cloud-agnostic PySpark transformation library. `src`-layout Python package
with Hatch build system. Hardened for corporate/enterprise environments.

## Key Paths

- Package source: `src/openspark/`
- Job entrypoints: `jobs/`
- Config files: `conf/`
- Tests: `tests/` (unit, spark, integration)
- Docker: `docker/Dockerfile`, `docker-compose.yaml`
- JDBC manifest: `jars/manifest.yaml`
- Scripts: `scripts/` (bootstrap.sh, doctor.py, fetch_jars.py)
- Docs: `docs/corporate-setup.md`

## Commands

- `make bootstrap` - create venv + install + pre-commit
- `make doctor` - check environment health
- `make test` - run tests (excludes integration)
- `make lint` - ruff check
- `make fmt` - ruff format
- `make typecheck` - mypy
- `make run` - run sample pipeline locally
- `make build` - build wheel
- `make fetch-jars` - download JDBC jars from manifest
- `make verify-jars` - verify jar checksums

## Conventions

- Transforms are pure: `DataFrame -> DataFrame`, no IO or side effects
- IO is injected via reader/writer abstractions
- SparkSession created only in `core/session.py` or via platform adapters
- Config via pydantic-settings + YAML per env (`conf/<env>.yaml`)
- Env vars prefixed `OPENSPARK_`, with fallbacks to standard vars (HTTP_PROXY, JAVA_HOME, etc.)
- Tests use session-scoped shared SparkSession fixture
- JDBC jars resolved via `spark.jars.packages` (Maven) or `jars/manifest.yaml` (pre-download)
- Pre-commit hooks are local (no network fetch from GitHub)

## Corporate Environment

- Settings model auto-reads HTTP_PROXY, HTTPS_PROXY, SSL_CERT_FILE, JAVA_HOME
- Session factory injects proxy/CA/Maven config into Spark JVM
- fetch_jars.py supports custom CA bundles and Maven mirrors
- Dockerfile accepts build args for proxy, CA cert, internal registries
- `make doctor` checks Python, Java, proxy, SSL, connectivity, disk
- Pre-commit uses local hooks (works offline)
- See `docs/corporate-setup.md` for full guide
