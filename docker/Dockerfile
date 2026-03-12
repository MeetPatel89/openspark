# ============================================================================
# Production-style image: Spark + Python + your application wheel
# ============================================================================
# Corporate-friendly: supports proxy, custom CA certs, internal registries.
#
# Standard build:
#   docker build -f docker/Dockerfile -t openspark .
#
# Corporate build (proxy + custom CA + internal PyPI):
#   docker build -f docker/Dockerfile \
#     --build-arg HTTP_PROXY=http://proxy.corp:8080 \
#     --build-arg HTTPS_PROXY=http://proxy.corp:8080 \
#     --build-arg CA_CERT_FILE=docker/certs/corporate-ca.pem \
#     --build-arg PIP_INDEX_URL=https://artifactory.corp/pypi/simple \
#     --build-arg PIP_TRUSTED_HOST=artifactory.corp \
#     --build-arg MAVEN_REPO_URL=https://artifactory.corp/maven-central \
#     -t openspark .
# ============================================================================

# Base image registry can be overridden for internal mirrors
ARG BASE_REGISTRY=docker.io
FROM ${BASE_REGISTRY}/eclipse-temurin:17-jre-jammy AS base

# ── Proxy (inherited by apt, curl, pip during build) ────────────────────────
ARG HTTP_PROXY
ARG HTTPS_PROXY
ARG NO_PROXY

# ── Corporate CA certificate ────────────────────────────────────────────────
# If your company uses SSL interception, pass the PEM file as a build arg.
# It will be installed into both the OS trust store and Java's cacerts.
ARG CA_CERT_FILE

# ── Internal registries ─────────────────────────────────────────────────────
ARG PIP_INDEX_URL
ARG PIP_TRUSTED_HOST
ARG MAVEN_REPO_URL

# ── System deps ──────────────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 python3-pip python3-venv ca-certificates curl procps \
    && rm -rf /var/lib/apt/lists/*

# ── Install corporate CA cert if provided ───────────────────────────────────
COPY docker/certs/ /tmp/certs/
RUN if [ -n "$CA_CERT_FILE" ] && [ -f "/tmp/certs/$(basename $CA_CERT_FILE)" ]; then \
        cp "/tmp/certs/$(basename $CA_CERT_FILE)" /usr/local/share/ca-certificates/corporate-ca.crt && \
        update-ca-certificates && \
        # Also import into Java's trust store so Spark's Ivy resolver works
        CACERTS=$(find $JAVA_HOME -name "cacerts" -type f | head -1) && \
        if [ -n "$CACERTS" ]; then \
            keytool -importcert -noprompt -trustcacerts \
                -alias corporate-ca \
                -file /usr/local/share/ca-certificates/corporate-ca.crt \
                -keystore "$CACERTS" \
                -storepass changeit 2>/dev/null || true; \
        fi; \
    fi
RUN rm -rf /tmp/certs

# ── Spark installation ──────────────────────────────────────────────────────
ARG SPARK_VERSION=3.5.3
ARG HADOOP_VERSION=3
ARG SPARK_MIRROR=https://archive.apache.org/dist/spark
ENV SPARK_HOME=/opt/spark
ENV PATH="${SPARK_HOME}/bin:${PATH}"

RUN curl -fsSL "${SPARK_MIRROR}/spark-${SPARK_VERSION}/spark-${SPARK_VERSION}-bin-hadoop${HADOOP_VERSION}.tgz" \
    | tar -xz -C /opt/ \
    && mv "/opt/spark-${SPARK_VERSION}-bin-hadoop${HADOOP_VERSION}" "${SPARK_HOME}"

# ── Python application ──────────────────────────────────────────────────────
WORKDIR /app

# Install dependencies first (layer cache)
COPY pyproject.toml ./
RUN pip_args="" && \
    [ -n "$PIP_INDEX_URL" ] && pip_args="$pip_args --index-url $PIP_INDEX_URL" || true && \
    [ -n "$PIP_TRUSTED_HOST" ] && pip_args="$pip_args --trusted-host $PIP_TRUSTED_HOST" || true && \
    python3 -m pip install --no-cache-dir --upgrade pip && \
    python3 -m pip install --no-cache-dir $pip_args .

# ── JDBC drivers from manifest ──────────────────────────────────────────────
COPY jars/ jars/
COPY scripts/fetch_jars.py scripts/fetch_jars.py
RUN python3 scripts/fetch_jars.py && \
    cp docker/jars/*.jar ${SPARK_HOME}/jars/ 2>/dev/null || true

# Copy any pre-existing jars as well
COPY docker/jars/*.jar ${SPARK_HOME}/jars/ 2>/dev/null || true

# ── Application source ──────────────────────────────────────────────────────
COPY src/ src/
COPY jobs/ jobs/
COPY conf/ conf/
COPY data/ data/

# Re-install so the source is importable
RUN python3 -m pip install --no-cache-dir -e .

ENV OPENSPARK_ENV=local
ENV PYTHONUNBUFFERED=1

ENTRYPOINT ["python3"]
CMD ["-m", "jobs.run_customer_orders"]
