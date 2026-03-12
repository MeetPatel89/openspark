#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
# demo.sh — Run the OpenSpark demo pipeline in a Python virtual environment.
#
# Prerequisites: Python 3.11+, Java 11+, uv
#
# Usage:
#   bash scripts/demo.sh            # run demo
#   bash scripts/demo.sh --install   # install Java (apt) + deps, then run demo
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

info()  { echo -e "${CYAN}[INFO]${NC}  $*"; }
ok()    { echo -e "${GREEN}[OK]${NC}    $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
err()   { echo -e "${RED}[ERROR]${NC} $*"; }

# ── Navigate to project root ─────────────────────────────────────────────────
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJECT_ROOT"

# ── Optional: auto-install Java ──────────────────────────────────────────────
if [[ "${1:-}" == "--install" ]]; then
    info "Installing prerequisites..."

    if command -v apt-get &>/dev/null; then
        info "Installing Java 17 (default-jdk-headless) via apt..."
        sudo apt-get update -qq
        sudo apt-get install -y -qq default-jdk-headless
    elif command -v brew &>/dev/null; then
        info "Installing Java 17 via Homebrew..."
        brew install openjdk@17
    else
        err "Cannot auto-install Java. Please install Java 11+ manually."
        exit 1
    fi

    info "Syncing Python dependencies..."
    uv sync --extra dev
    ok "Prerequisites installed."
    shift
fi

# ── Check prerequisites ──────────────────────────────────────────────────────
CHECKS_PASSED=true

# Python
if command -v python3 &>/dev/null; then
    PY_VER=$(python3 --version 2>&1 | awk '{print $2}')
    ok "Python $PY_VER"
else
    err "Python 3 not found. Install Python 3.11+."
    CHECKS_PASSED=false
fi

# uv
if command -v uv &>/dev/null; then
    UV_VER=$(uv --version 2>&1 | awk '{print $2}')
    ok "uv $UV_VER"
else
    err "uv not found. Install from https://docs.astral.sh/uv/"
    CHECKS_PASSED=false
fi

# Java
if command -v java &>/dev/null; then
    JAVA_VER=$(java -version 2>&1 | head -1)
    ok "Java: $JAVA_VER"
elif [[ -n "${JAVA_HOME:-}" ]] && [[ -x "$JAVA_HOME/bin/java" ]]; then
    JAVA_VER=$("$JAVA_HOME/bin/java" -version 2>&1 | head -1)
    ok "Java (via JAVA_HOME): $JAVA_VER"
else
    err "Java not found. PySpark requires Java 11+."
    echo ""
    echo "  Quick install options:"
    echo "    Ubuntu/Debian : sudo apt-get install default-jdk-headless"
    echo "    macOS (brew)  : brew install openjdk@17"
    echo "    Or run        : bash scripts/demo.sh --install"
    echo ""
    CHECKS_PASSED=false
fi

if [[ "$CHECKS_PASSED" != "true" ]]; then
    err "Prerequisite checks failed. Fix the issues above and retry."
    exit 1
fi

# ── Ensure dependencies are installed ─────────────────────────────────────────
if [[ ! -d ".venv" ]]; then
    info "No .venv found. Running 'uv sync --extra dev'..."
    uv sync --extra dev
fi

# ── Run the demo ──────────────────────────────────────────────────────────────
echo ""
info "Starting OpenSpark demo pipeline..."
echo ""

export OPENSPARK_ENV="${OPENSPARK_ENV:-local}"
uv run python -m jobs.demo

exit 0
