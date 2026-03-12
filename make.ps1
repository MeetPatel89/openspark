# ─────────────────────────────────────────────────────────────────────────────
# make.ps1 — Windows equivalent of the Makefile.
#
# Usage:  .\make.ps1 <target>
#         .\make.ps1 help          # list all targets
#
# Requires: uv (https://docs.astral.sh/uv/)
# ─────────────────────────────────────────────────────────────────────────────

param(
    [Parameter(Position = 0)]
    [string]$Target = "help"
)

$ErrorActionPreference = "Stop"

# ── Helpers ──────────────────────────────────────────────────────────────────

function Write-Step { param($Msg) Write-Host ">> $Msg" -ForegroundColor Cyan }

function Assert-Uv {
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        Write-Host "ERROR: uv not found. Install from https://docs.astral.sh/uv/" -ForegroundColor Red
        exit 1
    }
}

# ── Targets ──────────────────────────────────────────────────────────────────

function Invoke-Install {
    # Install package with dev extras via uv
    Assert-Uv
    Write-Step "uv sync --extra dev"
    uv sync --extra dev
}

function Invoke-Bootstrap {
    # Full local setup: install + pre-commit
    Invoke-Install
    Invoke-PreCommitInstall
    Write-Host "Done. Run commands with: uv run <cmd> or .\make.ps1 <target>"
}

function Invoke-Fmt {
    # Format code with ruff
    Assert-Uv
    Write-Step "ruff format"
    uv run ruff format src/ tests/ jobs/
}

function Invoke-Lint {
    # Lint code with ruff
    Assert-Uv
    Write-Step "ruff check"
    uv run ruff check src/ tests/ jobs/
}

function Invoke-LintFix {
    # Lint + auto-fix
    Assert-Uv
    Write-Step "ruff check --fix"
    uv run ruff check --fix src/ tests/ jobs/
}

function Invoke-Typecheck {
    # Run mypy type checks
    Assert-Uv
    Write-Step "mypy src/"
    uv run mypy src/
}

function Invoke-Check {
    # Run all static checks
    Invoke-Lint
    Invoke-Typecheck
}

function Invoke-Test {
    # Run all tests (excluding integration)
    Assert-Uv
    Write-Step "pytest"
    uv run pytest
}

function Invoke-TestUnit {
    # Run unit tests only
    Assert-Uv
    Write-Step "pytest tests/unit/"
    uv run pytest tests/unit/
}

function Invoke-TestSpark {
    # Run Spark tests only
    Assert-Uv
    Write-Step "pytest tests/spark/"
    uv run pytest tests/spark/
}

function Invoke-TestAll {
    # Run all tests including integration
    Assert-Uv
    Write-Step "pytest (all, including integration)"
    uv run pytest -m "" --tb=short
}

function Invoke-Coverage {
    # Run tests with coverage report
    Assert-Uv
    Write-Step "pytest --cov"
    uv run pytest --cov=openspark --cov-report=html --cov-report=term
}

function Invoke-Run {
    # Run sample pipeline locally
    Assert-Uv
    Write-Step "Running customer-orders pipeline"
    $env:OPENSPARK_ENV = "local"
    uv run python -m jobs.run_customer_orders
}

function Invoke-Demo {
    # Run demo pipeline with pretty terminal output
    Assert-Uv
    Write-Step "Running demo pipeline"
    $env:OPENSPARK_ENV = "local"
    uv run python -m jobs.demo
}

function Invoke-RunDocker {
    # Run sample pipeline in Docker
    Write-Step "docker compose run"
    docker compose run --rm spark-app python -m jobs.run_customer_orders
}

function Invoke-DockerBuild {
    # Build Docker image
    Write-Step "docker compose build"
    docker compose build
}

function Invoke-DockerShell {
    # Open shell in Docker container
    Write-Step "docker compose run (shell)"
    docker compose run --rm spark-app bash
}

function Invoke-FetchJars {
    # Download JDBC jars declared in jars/manifest.yaml
    Assert-Uv
    Write-Step "fetch_jars.py"
    uv run python scripts/fetch_jars.py
}

function Invoke-VerifyJars {
    # Verify downloaded jars match manifest checksums
    Assert-Uv
    Write-Step "fetch_jars.py --verify"
    uv run python scripts/fetch_jars.py --verify
}

function Invoke-Build {
    # Build wheel and sdist
    Assert-Uv
    Write-Step "uv build"
    uv build
}

function Invoke-Clean {
    # Remove build artifacts and caches
    Write-Step "Cleaning build artifacts and caches"
    $dirs = @(
        "dist", "build", "*.egg-info", "src/*.egg-info",
        ".pytest_cache", ".mypy_cache", ".ruff_cache", "htmlcov",
        "metastore_db", "spark-warehouse"
    )
    foreach ($d in $dirs) {
        $resolved = Resolve-Path $d -ErrorAction SilentlyContinue
        foreach ($item in $resolved) {
            if (Test-Path $item) {
                Remove-Item $item -Recurse -Force
                Write-Host "  Removed $item"
            }
        }
    }
    foreach ($f in @(".coverage", "derby.log")) {
        if (Test-Path $f) {
            Remove-Item $f -Force
            Write-Host "  Removed $f"
        }
    }
    # Remove __pycache__ directories
    Get-ChildItem -Path . -Directory -Recurse -Filter "__pycache__" -ErrorAction SilentlyContinue |
        ForEach-Object {
            Remove-Item $_.FullName -Recurse -Force
            Write-Host "  Removed $($_.FullName)"
        }
}

function Invoke-PreCommitInstall {
    # Install pre-commit hooks
    Assert-Uv
    Write-Step "pre-commit install"
    uv run pre-commit install
}

function Invoke-Doctor {
    # Check environment health (proxy, Java, SSL, disk)
    Assert-Uv
    Write-Step "doctor.py"
    uv run python scripts/doctor.py
}

function Invoke-Help {
    Write-Host ""
    Write-Host "  OpenSpark — available targets:" -ForegroundColor White
    Write-Host ""
    $targets = [ordered]@{
        "install"        = "Install package with dev extras via uv"
        "bootstrap"      = "Full local setup: install + pre-commit"
        "fmt"            = "Format code with ruff"
        "lint"           = "Lint code with ruff"
        "lint-fix"       = "Lint + auto-fix"
        "typecheck"      = "Run mypy type checks"
        "check"          = "Run all static checks (lint + typecheck)"
        "test"           = "Run all tests (excluding integration)"
        "test-unit"      = "Run unit tests only"
        "test-spark"     = "Run Spark tests only"
        "test-all"       = "Run all tests including integration"
        "coverage"       = "Run tests with coverage report"
        "run"            = "Run sample pipeline locally"
        "demo"           = "Run demo pipeline with pretty terminal output"
        "run-docker"     = "Run sample pipeline in Docker"
        "docker-build"   = "Build Docker image"
        "docker-shell"   = "Open shell in Docker container"
        "fetch-jars"     = "Download JDBC jars declared in jars/manifest.yaml"
        "verify-jars"    = "Verify downloaded jars match manifest checksums"
        "build"          = "Build wheel and sdist"
        "clean"          = "Remove build artifacts and caches"
        "pre-commit-install" = "Install pre-commit hooks"
        "doctor"         = "Check environment health (proxy, Java, SSL, disk)"
        "help"           = "Show this help"
    }
    foreach ($entry in $targets.GetEnumerator()) {
        $name = $entry.Key.PadRight(22)
        Write-Host "  $name $($entry.Value)" -ForegroundColor Cyan
    }
    Write-Host ""
}

# ── Dispatch ─────────────────────────────────────────────────────────────────

switch ($Target) {
    "install"            { Invoke-Install }
    "bootstrap"          { Invoke-Bootstrap }
    "fmt"                { Invoke-Fmt }
    "lint"               { Invoke-Lint }
    "lint-fix"           { Invoke-LintFix }
    "typecheck"          { Invoke-Typecheck }
    "check"              { Invoke-Check }
    "test"               { Invoke-Test }
    "test-unit"          { Invoke-TestUnit }
    "test-spark"         { Invoke-TestSpark }
    "test-all"           { Invoke-TestAll }
    "coverage"           { Invoke-Coverage }
    "run"                { Invoke-Run }
    "demo"               { Invoke-Demo }
    "run-docker"         { Invoke-RunDocker }
    "docker-build"       { Invoke-DockerBuild }
    "docker-shell"       { Invoke-DockerShell }
    "fetch-jars"         { Invoke-FetchJars }
    "verify-jars"        { Invoke-VerifyJars }
    "build"              { Invoke-Build }
    "clean"              { Invoke-Clean }
    "pre-commit-install" { Invoke-PreCommitInstall }
    "doctor"             { Invoke-Doctor }
    "help"               { Invoke-Help }
    default {
        Write-Host "Unknown target: $Target" -ForegroundColor Red
        Write-Host "Run '.\make.ps1 help' for available targets."
        exit 1
    }
}
