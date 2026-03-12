# openspark

Cloud-agnostic PySpark transformation library designed for local-first development, testability, and portable deployment to managed Spark services (Databricks, Microsoft Fabric, etc.).

## Architecture

```
src/openspark/
├── config/         Settings (pydantic-settings + YAML per environment)
├── core/           Session factory, logging, shared types
├── io/             Reader/writer abstractions and implementations
│   └── connectors/ JDBC, cloud-specific connectors
├── transforms/     Pure DataFrame → DataFrame functions (business logic)
├── pipelines/      Orchestrators that wire IO + transforms
└── platform/       Platform adapters (local, Databricks, Fabric)

jobs/               Thin entrypoints that configure and launch pipelines
conf/               YAML config files per environment
tests/              Unit, Spark, and integration tests
docker/             Dockerfile + JDBC jars
```

**Key design principles:**

- **Transforms are pure functions.** `DataFrame` in, `DataFrame` out. No IO, no session creation, no side effects. Testable in isolation.
- **IO is injected.** Pipelines receive readers/writers as arguments. Swap CSV for JDBC or cloud storage without touching business logic.
- **Session is created once.** The `core.session` factory is the only place that builds a SparkSession. Platform adapters control how the session is obtained.
- **Config is layered.** YAML defaults per environment, overridden by `OPENSPARK_*` environment variables. Secrets never go in files.

## Quick Start

### Prerequisites

- Python 3.10+
- Java 17 (for PySpark)
- Linux or WSL recommended (avoids Hadoop/winutils issues on Windows)

### Local Setup

```bash
# Option 1: Makefile
make bootstrap

# Option 2: Script (detects proxy/SSL/Java issues)
bash scripts/bootstrap.sh

# Option 3: Manual
uv sync --extra dev
uv run pre-commit install
```

### Corporate / Enterprise Machines

If you're behind a corporate proxy or SSL-intercepting firewall, set these **before** bootstrapping:

```bash
export HTTPS_PROXY=http://proxy.corp.example.com:8080
export SSL_CERT_FILE=/path/to/corporate-ca-bundle.pem
export UV_NATIVE_TLS=true   # critical: uv ignores SSL_CERT_FILE without this
```

Then run `make doctor` to verify your environment. See [docs/corporate-setup.md](docs/corporate-setup.md) for the full guide covering:
- Proxy configuration for every tool (uv, pip, Spark/Ivy, Docker, git)
- Corporate CA certificate installation (Python, Java cacerts, Docker)
- Internal PyPI and Maven mirrors (Artifactory, Nexus)
- Java installation without sudo (SDKMAN)
- Network home directory workarounds
- Windows without WSL

### Run the Sample Pipeline

```bash
make run
# or
python -m jobs.run_customer_orders
```

This reads `data/sample/customers.csv` and `data/sample/orders.csv`, applies cleaning/enrichment/validation transforms, and writes Parquet output to `data/output/customer_orders/`.

### Run Tests

```bash
make test           # all tests (except integration)
make test-unit      # unit tests only
make test-spark     # Spark transformation tests
make test-all       # all tests including integration
make coverage       # with coverage report
```

### Docker

```bash
make docker-build
make run-docker     # run pipeline in container
make docker-shell   # interactive shell
```

## Configuration

Config is loaded from `conf/<env>.yaml` with environment variable overrides.

| Variable | Default | Description |
|---|---|---|
| `OPENSPARK_ENV` | `local` | Active environment (`local`, `dev`, `test`, `prod`) |
| `OPENSPARK_SPARK_MASTER` | `local[*]` | Spark master URL |
| `OPENSPARK_INPUT_BASE_PATH` | `data/sample` | Base path for input data |
| `OPENSPARK_OUTPUT_BASE_PATH` | `data/output` | Base path for output data |
| `OPENSPARK_JDBC_URL` | — | JDBC connection URL |
| `OPENSPARK_JDBC_USER` | — | JDBC username |
| `OPENSPARK_JDBC_PASSWORD` | — | JDBC password (use env vars, not files) |

See `.env.example` for the full list.

## Packaging

The project uses a standard `src`-layout and builds with [Hatch](https://hatch.pypa.io/).

```bash
# Build wheel + sdist
make build
# or
pip install build && python -m build

# The wheel is at dist/openspark-0.1.0-py3-none-any.whl
```

**Importing in other projects:**

```python
from openspark.transforms.cleaning import normalize_email
from openspark.transforms.enrichment import add_line_total
from openspark.io.connectors.jdbc import JdbcReader
```

**Publishing to an internal registry:**

```bash
pip install twine
twine upload --repository-url https://your-registry/simple/ dist/*
```

## Adding New Transformations

1. **Create a transform function** in `src/openspark/transforms/`:

   ```python
   # src/openspark/transforms/my_transforms.py
   from pyspark.sql import DataFrame, functions as F

   def my_transform(df: DataFrame) -> DataFrame:
       return df.withColumn("new_col", F.lit("hello"))
   ```

2. **Write tests** in `tests/unit/` or `tests/spark/`:

   ```python
   def test_my_transform(spark):
       df = spark.createDataFrame([(1,)], ["id"])
       result = my_transform(df)
       assert "new_col" in result.columns
   ```

3. **Wire into a pipeline** in `src/openspark/pipelines/`:

   ```python
   enriched = raw_df.transform(my_transform)
   ```

4. **Create a job entrypoint** in `jobs/` if it's a new pipeline.

## Platform Portability

### What stays the same across platforms

- All transform functions in `src/openspark/transforms/`
- Pipeline orchestration in `src/openspark/pipelines/`
- Configuration model in `src/openspark/config/`
- The built wheel package

### What changes by platform

| Concern | Local | Databricks | Fabric |
|---|---|---|---|
| Session creation | `create_session()` | `getActiveSession()` | `getActiveSession()` |
| Data paths | `data/sample/` | `abfss://...` or `dbfs://...` | `abfss://...` or `/lakehouse/...` |
| Config delivery | `.env` + YAML | Job parameters / env vars | Notebook params / env vars |
| Package install | `pip install -e .` | Upload `.whl` to DBFS or use Repos | Upload `.whl` to lakehouse |

### Deploying to Databricks

```python
# In a Databricks notebook or job script:
from openspark.platform.databricks import DatabricksPlatform
from openspark.pipelines.customer_orders import CustomerOrdersIO, run
from openspark.io.readers import ParquetReader
from openspark.io.writers import DeltaWriter

platform = DatabricksPlatform()
spark = platform.get_session()

io = CustomerOrdersIO(
    customers_reader=ParquetReader(path="abfss://raw@storage.dfs.core.windows.net/customers"),
    orders_reader=ParquetReader(path="abfss://raw@storage.dfs.core.windows.net/orders"),
    output_writer=DeltaWriter(path="abfss://curated@storage.dfs.core.windows.net/customer_orders"),
)
run(spark, io)
```

### Deploying to Fabric

```python
# In a Fabric Spark notebook:
# %pip install /lakehouse/default/Files/openspark-0.1.0-py3-none-any.whl

from openspark.platform.fabric import FabricPlatform
from openspark.pipelines.customer_orders import CustomerOrdersIO, run
from openspark.io.readers import ParquetReader
from openspark.io.writers import DeltaWriter

platform = FabricPlatform()
spark = platform.get_session()

io = CustomerOrdersIO(
    customers_reader=ParquetReader(path="/lakehouse/default/Tables/customers"),
    orders_reader=ParquetReader(path="/lakehouse/default/Tables/orders"),
    output_writer=DeltaWriter(path="/lakehouse/default/Tables/customer_orders"),
)
run(spark, io)
```

## JDBC Driver Management

Two complementary mechanisms, both automated:

### 1. Maven resolution at runtime (simplest)

Uncomment the drivers you need in `conf/local.yaml`:

```yaml
spark_jars_packages:
  - org.postgresql:postgresql:42.7.3
  - com.microsoft.sqlserver:mssql-jdbc:12.6.3.jre11
```

Spark fetches them from Maven Central on first run and caches in `~/.ivy2`. No manual downloads. Works for local dev and CI out of the box.

### 2. Declarative manifest for Docker / offline environments

For Docker images and air-gapped environments where you want pre-baked, checksum-verified JARs:

1. Declare drivers in `jars/manifest.yaml`:
   ```yaml
   drivers:
     - group: org.postgresql
       artifact: postgresql
       version: "42.7.3"
       sha256: null  # filled after first fetch
   ```

2. Run the fetch script:
   ```bash
   make fetch-jars       # downloads to docker/jars/, prints sha256
   make verify-jars      # verify existing jars match checksums
   ```

3. Pin the printed sha256 back into the manifest for integrity verification.

The Docker build runs this script automatically - drivers declared in the manifest are fetched and baked into the image at build time.

### How both mechanisms interact

| Mechanism | When to use | Internet required? |
|---|---|---|
| `spark.jars.packages` | Local dev, CI | On first run (then cached) |
| `jars/manifest.yaml` + fetch script | Docker builds, offline/air-gapped | At build time only |

Both can coexist. The session factory merges `spark.jars.packages` (runtime Maven resolution) with `spark.jars` (local files from `docker/jars/`).

## Local Development Notes

### Why Linux / WSL?

PySpark depends on Hadoop native libraries. On Windows, this requires a `winutils.exe` binary and manual `HADOOP_HOME` configuration, which is fragile and version-sensitive. Under WSL or native Linux, Hadoop works out of the box. Docker also eliminates these issues entirely.

### Java Version

PySpark 3.5.x requires Java 17 (or 11). The Docker image uses Eclipse Temurin 17. For local development, install OpenJDK 17.

## CI/CD

GitHub Actions workflow in `.github/workflows/ci.yaml`:

1. **Lint & type check** – Ruff + Mypy
2. **Tests** – pytest with Java 17
3. **Build** – wheel + sdist, uploaded as artifact
4. **Docker** – image build on main branch

## Commands Reference

```bash
make help           # list all commands
make bootstrap      # full local setup
make doctor         # check environment health (proxy, Java, SSL, disk)
make test           # run tests
make lint           # lint check
make fmt            # auto-format
make typecheck      # mypy
make run            # run sample pipeline
make build          # build wheel
make fetch-jars     # download JDBC jars from manifest
make verify-jars    # verify jar checksums
make docker-build   # build Docker image
make clean          # remove build artifacts
```
