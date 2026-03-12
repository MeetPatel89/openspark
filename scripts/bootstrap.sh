#!/usr/bin/env bash
# Quick-start script for local development setup.
# Works behind corporate proxies and with custom CA certificates.
#
# Usage: bash scripts/bootstrap.sh

set -euo pipefail

RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
NC='\033[0m'

info()  { echo -e "${GREEN}[ok]${NC}    $1"; }
warn()  { echo -e "${YELLOW}[warn]${NC}  $1"; }
fail()  { echo -e "${RED}[fail]${NC}  $1"; }

echo "== openspark bootstrap =="
echo ""

# ── 1. Check Python ─────────────────────────────────────────────────────────

if ! command -v python3 &>/dev/null; then
    fail "python3 not found. Install Python 3.10+ and try again."
    exit 1
fi
PY_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
info "Python: $PY_VERSION"

# ── 2. Check Java (required for Spark tests, not for pure Python dev) ───────

if command -v java &>/dev/null; then
    JAVA_VERSION=$(java -version 2>&1 | head -1)
    info "Java:   $JAVA_VERSION"
elif [ -n "${JAVA_HOME:-}" ] && [ -x "$JAVA_HOME/bin/java" ]; then
    JAVA_VERSION=$("$JAVA_HOME/bin/java" -version 2>&1 | head -1)
    info "Java:   $JAVA_VERSION (via JAVA_HOME)"
else
    warn "Java not found. Spark tests will fail; pure Python dev works fine."
    warn "  Install options (no sudo needed):"
    warn "    curl -s https://get.sdkman.io | bash && sdk install java 17.0.12-tem"
    warn "    Or download Temurin 17 from https://adoptium.net/"
fi

# ── 3. Check uv ─────────────────────────────────────────────────────────────

if ! command -v uv &>/dev/null; then
    fail "uv not found. Install: curl -LsSf https://astral.sh/uv/install.sh | sh"
    exit 1
fi
info "uv:     $(uv --version)"

# ── 4. Corporate proxy / SSL detection ──────────────────────────────────────

if [ -n "${HTTPS_PROXY:-}${HTTP_PROXY:-}" ]; then
    info "Proxy:  ${HTTPS_PROXY:-${HTTP_PROXY}}"
else
    echo "        (no proxy detected)"
fi

if [ -n "${SSL_CERT_FILE:-}${REQUESTS_CA_BUNDLE:-}" ]; then
    CA_FILE="${SSL_CERT_FILE:-${REQUESTS_CA_BUNDLE:-}}"
    info "CA:     $CA_FILE"
    # uv uses rustls by default and does NOT read system/env CA bundles.
    # UV_NATIVE_TLS forces it to use the system TLS stack instead.
    export UV_NATIVE_TLS=true
    warn "Set UV_NATIVE_TLS=true in your shell profile for uv to use your CA bundle."
fi

# ── 5. Connectivity pre-check ───────────────────────────────────────────────

echo ""
echo "-- Checking package index connectivity --"
# Use a lightweight HEAD request to avoid downloading anything
if python3 -c "
import urllib.request, ssl, os, sys
ctx = ssl.create_default_context()
ca = os.getenv('SSL_CERT_FILE') or os.getenv('REQUESTS_CA_BUNDLE')
if ca:
    ctx.load_verify_locations(ca)
url = os.getenv('PIP_INDEX_URL', 'https://pypi.org/simple/')
req = urllib.request.Request(url, method='HEAD')
try:
    urllib.request.urlopen(req, context=ctx, timeout=10)
except Exception as e:
    print(f'  Cannot reach {url}: {e}', file=sys.stderr)
    sys.exit(1)
" 2>&1; then
    info "Package index reachable"
else
    fail "Cannot reach package index."
    warn "  If behind a corporate proxy, set these env vars:"
    warn "    export HTTPS_PROXY=http://proxy.corp.example.com:8080"
    warn "    export SSL_CERT_FILE=/path/to/corporate-ca-bundle.pem"
    warn "    export UV_NATIVE_TLS=true"
    echo ""
    warn "  Then retry: bash scripts/bootstrap.sh"
    exit 1
fi

# ── 6. Install dependencies ─────────────────────────────────────────────────

echo ""
echo "-- Installing dependencies with uv --"
uv sync --extra dev

# ── 7. Pre-commit hooks ─────────────────────────────────────────────────────

echo ""
echo "-- Installing pre-commit hooks --"
uv run pre-commit install

# ── 8. Windows detection ────────────────────────────────────────────────────

case "${OSTYPE:-}" in
    msys*|cygwin*|win*)
        echo ""
        warn "Running on Windows (not WSL)."
        warn "PySpark on native Windows requires winutils.exe and HADOOP_HOME."
        warn "Strongly recommended: use WSL2 or Docker instead."
        ;;
esac

# ── Done ────────────────────────────────────────────────────────────────────

echo ""
echo "== Setup complete =="
echo ""
echo "  Run commands with:"
echo "    uv run pytest       # run tests"
echo "    make run            # run sample pipeline"
echo "    make doctor         # check environment health"
echo "    make help           # see all commands"
