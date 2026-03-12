# Corporate Environment Setup

This guide covers the common issues when running openspark on a company-managed machine and how to solve each one.

Run `make doctor` first to see which issues apply to your machine.

## Quick checklist

If your company uses an HTTP proxy and/or SSL inspection, add these to your shell profile (`~/.bashrc` or `~/.zshrc`):

```bash
# Proxy
export HTTP_PROXY=http://proxy.corp.example.com:8080
export HTTPS_PROXY=http://proxy.corp.example.com:8080
export NO_PROXY=localhost,127.0.0.1,.corp.example.com

# Corporate CA certificate (PEM format)
export SSL_CERT_FILE=/path/to/corporate-ca-bundle.pem
export REQUESTS_CA_BUNDLE=/path/to/corporate-ca-bundle.pem

# uv (Python package manager) uses rustls by default which IGNORES
# the above env vars. This forces it to use the native TLS stack:
export UV_NATIVE_TLS=true

# Java (needed for Spark's Maven/Ivy resolver)
export JAVA_HOME=/path/to/java-17
```

Then: `bash scripts/bootstrap.sh`

---

## Proxy

### What breaks
Everything that makes HTTP requests: `uv`, `pip`, `curl`, `git`, Docker, Spark's Ivy resolver (Maven downloads), the `fetch_jars.py` script.

### Fix

```bash
export HTTP_PROXY=http://proxy.corp.example.com:8080
export HTTPS_PROXY=http://proxy.corp.example.com:8080
export NO_PROXY=localhost,127.0.0.1,.corp.example.com
```

The project's Settings model reads these automatically and injects them into Spark's JVM as `-Dhttp.proxyHost` / `-Dhttps.proxyHost` system properties. No code changes needed.

For Docker builds, the `docker-compose.yaml` forwards proxy env vars as build args automatically.

For git:

```bash
git config --global http.proxy http://proxy.corp.example.com:8080
git config --global https.proxy http://proxy.corp.example.com:8080
```

---

## SSL interception (corporate CA certificates)

### What breaks
This is the **single most common corporate issue**. Your company's security appliance intercepts HTTPS traffic and re-signs it with a corporate CA. Every tool has its own trust store and needs the CA cert added separately.

### How to get your corporate CA cert
Ask your IT department for the CA certificate in PEM format. Or export it from your browser (Settings > Certificates > Authorities > Export).

### Python (uv, pip, requests, urllib)

```bash
export SSL_CERT_FILE=/path/to/corporate-ca-bundle.pem
export REQUESTS_CA_BUNDLE=/path/to/corporate-ca-bundle.pem
```

**Critical for uv**: uv uses rustls (a Rust TLS library) which does NOT read `SSL_CERT_FILE` by default. You must also set:

```bash
export UV_NATIVE_TLS=true
```

This forces uv to use the OS native TLS stack, which does respect `SSL_CERT_FILE`.

### Java (Spark's Ivy resolver)

Spark downloads Maven packages using Java's HTTP client, which uses its own trust store (`cacerts`). To add your corporate CA:

```bash
# Find your Java cacerts file
CACERTS=$(find $JAVA_HOME -name "cacerts" -type f | head -1)

# Copy it (don't modify the original)
cp "$CACERTS" /path/to/custom-cacerts

# Import your corporate CA
keytool -importcert -noprompt -trustcacerts \
  -alias corporate-ca \
  -file /path/to/corporate-ca.pem \
  -keystore /path/to/custom-cacerts \
  -storepass changeit
```

Then point openspark at it:

```bash
export OPENSPARK_JAVA_CACERTS_PATH=/path/to/custom-cacerts
```

The session factory injects `-Djavax.net.ssl.trustStore=...` into the Spark JVM automatically.

### Docker

Place your CA cert PEM file in `docker/certs/`:

```bash
cp /path/to/corporate-ca.pem docker/certs/corporate-ca.pem
```

Then build with:

```bash
docker compose build
# or
docker build -f docker/Dockerfile --build-arg CA_CERT_FILE=docker/certs/corporate-ca.pem .
```

The Dockerfile installs it into both the OS trust store and Java's cacerts keystore.

### git

```bash
git config --global http.sslCAInfo /path/to/corporate-ca-bundle.pem
```

---

## Internal package registries

### PyPI mirror (Artifactory, Nexus, etc.)

For uv/pip:

```bash
export PIP_INDEX_URL=https://artifactory.corp.example.com/api/pypi/pypi-remote/simple/
export PIP_TRUSTED_HOST=artifactory.corp.example.com
```

### Maven mirror (for JDBC drivers)

For Spark's Ivy resolver and the fetch_jars.py script:

```bash
export MAVEN_REPO_URL=https://artifactory.corp.example.com/maven-central/
# or
export OPENSPARK_MAVEN_REPO_URL=https://artifactory.corp.example.com/maven-central/
```

Or set it in `jars/manifest.yaml`:

```yaml
repository: https://artifactory.corp.example.com/maven-central/
```

Or in `conf/local.yaml`:

```yaml
maven_repo_url: https://artifactory.corp.example.com/maven-central/
```

### Docker registry

```bash
export DOCKER_REGISTRY=registry.corp.example.com
docker compose build  # uses BASE_REGISTRY build arg
```

---

## Java

### No sudo to install Java

Use SDKMAN (installs to `~/.sdkman`, no sudo needed):

```bash
curl -s https://get.sdkman.io | bash
source ~/.sdkman/bin/sdkman-init.sh
sdk install java 17.0.12-tem
```

Or download a tarball from [Adoptium](https://adoptium.net/) and extract it:

```bash
tar -xzf OpenJDK17U-jdk_x64_linux_hotspot_17.0.12_7.tar.gz -C ~/tools/
export JAVA_HOME=~/tools/jdk-17.0.12+7
export PATH=$JAVA_HOME/bin:$PATH
```

### Multiple Java versions

Set `JAVA_HOME` explicitly, or use SDKMAN to switch:

```bash
sdk use java 17.0.12-tem
```

Or set it in `.env`:

```bash
OPENSPARK_JAVA_HOME=/path/to/java-17
```

---

## Network home directory (NFS/CIFS)

### What breaks
Spark writes shuffle data, Ivy cache (`~/.ivy2`), Derby metastore, and warehouse files to your home directory by default. On a network mount, this is extremely slow and may exceed disk quotas.

### Fix

```bash
export OPENSPARK_IVY_CACHE_DIR=/tmp/openspark-ivy
export OPENSPARK_SPARK_LOCAL_DIR=/tmp/openspark-spark
```

Or in `conf/local.yaml`:

```yaml
ivy_cache_dir: /tmp/openspark-ivy
spark_local_dir: /tmp/openspark-spark
spark_config:
  spark.sql.warehouse.dir: /tmp/openspark-warehouse
```

`make doctor` warns you if your home directory is on a network filesystem.

---

## Docker unavailable

If Docker is blocked on your machine, the project works fine without it:

1. Install Java 17 locally (see above)
2. `bash scripts/bootstrap.sh`
3. `make run` (runs directly with local Python + Java)

Docker is only needed for:
- Reproducible builds
- CI parity
- Avoiding local Java/Spark setup

Everything else (development, testing, linting) works with just Python + Java.

---

## Windows without WSL

**Strongly recommended**: use WSL2 if at all possible. PySpark on native Windows requires:
- `winutils.exe` and `hadoop.dll` matching your Hadoop version
- `HADOOP_HOME` environment variable pointing to a directory containing `bin/winutils.exe`

If you must use native Windows:

1. Download `winutils.exe` for Hadoop 3 from a trusted source
2. Place it in e.g. `C:\hadoop\bin\winutils.exe`
3. Set `HADOOP_HOME=C:\hadoop`
4. The session factory auto-configures Derby and warehouse dirs to temp paths on Windows

But seriously, use WSL2 or Docker.

---

## VPN / DNS issues

### Symptoms
- `uv sync` fails intermittently with DNS resolution errors
- Works sometimes, fails other times (especially after VPN reconnects)

### Fix
- Disconnect and reconnect VPN
- Check that your DNS resolver is configured correctly in `/etc/resolv.conf` (WSL sometimes loses this)
- The bootstrap script retries on transient failures

---

## Pre-commit hooks

The project uses **local** pre-commit hooks by default (not remote repos from GitHub). This means `pre-commit install` works without internet access - hooks use the project's own installed tools (`ruff`, `mypy`) via `uv run`.

If you want the full upstream pre-commit hook repos (which clone from GitHub), see the commented-out section at the bottom of `.pre-commit-config.yaml`. You'll need to set:

```bash
export HTTPS_PROXY=http://proxy.corp.example.com:8080
export GIT_SSL_CAINFO=/path/to/corporate-ca-bundle.pem
```

---

## Diagnostics

Run `make doctor` to check all of the above at once:

```
$ make doctor
== openspark environment check ==

[ok]    Python 3.11.15
[ok]    Java: openjdk version "17.0.12"
[ok]    JAVA_HOME=/usr/lib/jvm/java-17
[ok]    uv: 0.6.0

[ok]    Proxy: http://proxy.corp:8080
[ok]    CA bundle: /etc/pki/tls/certs/corp-ca.pem (via SSL_CERT_FILE)
[ok]    UV_NATIVE_TLS=true (uv will use your CA bundle)

[ok]    PyPI reachable: https://artifactory.corp/pypi/simple/
[ok]    Maven reachable: https://artifactory.corp/maven-central

[ok]    Docker: 24.0.7
[ok]    Temp disk: 45.2 GB free (/tmp)
[ok]    Home directory: /home/user

== 12 ok, 0 warnings, 0 failures ==
```
