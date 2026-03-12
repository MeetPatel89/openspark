# ─────────────────────────────────────────────────────────────────────────────
# demo.ps1 — Run the OpenSpark demo pipeline in a Python virtual environment.
#
# Prerequisites: Python 3.11+, Java 11+, uv
#
# Usage:
#   pwsh scripts/demo.ps1              # run demo
#   pwsh scripts/demo.ps1 -Install     # install deps via winget/scoop, then run
# ─────────────────────────────────────────────────────────────────────────────

param(
    [switch]$Install
)

$ErrorActionPreference = "Stop"

function Write-Info  { param($Msg) Write-Host "[INFO]  $Msg" -ForegroundColor Cyan }
function Write-Ok    { param($Msg) Write-Host "[OK]    $Msg" -ForegroundColor Green }
function Write-Warn  { param($Msg) Write-Host "[WARN]  $Msg" -ForegroundColor Yellow }
function Write-Err   { param($Msg) Write-Host "[ERROR] $Msg" -ForegroundColor Red }

# ── Navigate to project root ─────────────────────────────────────────────────
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$ProjectRoot = Split-Path -Parent $ScriptDir
Set-Location $ProjectRoot

# ── Optional: auto-install prerequisites ──────────────────────────────────────
if ($Install) {
    Write-Info "Installing prerequisites..."

    # Java
    if (-not (Get-Command java -ErrorAction SilentlyContinue)) {
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            Write-Info "Installing Java 17 via winget..."
            winget install --id Microsoft.OpenJDK.17 --accept-source-agreements --accept-package-agreements
        } elseif (Get-Command scoop -ErrorAction SilentlyContinue) {
            Write-Info "Installing Java 17 via scoop..."
            scoop install openjdk17
        } else {
            Write-Err "Cannot auto-install Java. Install Java 11+ manually or install winget/scoop."
            exit 1
        }
    }

    # uv
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        Write-Info "Installing uv..."
        Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
    }

    Write-Info "Syncing Python dependencies..."
    uv sync --extra dev
    Write-Ok "Prerequisites installed."
}

# ── Check prerequisites ──────────────────────────────────────────────────────
$ChecksPassed = $true

# Python
if (Get-Command python -ErrorAction SilentlyContinue) {
    $PyVer = (python --version 2>&1) -replace "Python ", ""
    Write-Ok "Python $PyVer"
} elseif (Get-Command python3 -ErrorAction SilentlyContinue) {
    $PyVer = (python3 --version 2>&1) -replace "Python ", ""
    Write-Ok "Python $PyVer"
} else {
    Write-Err "Python not found. Install Python 3.11+."
    $ChecksPassed = $false
}

# uv
if (Get-Command uv -ErrorAction SilentlyContinue) {
    $UvVer = (uv --version 2>&1) -replace "uv ", ""
    Write-Ok "uv $UvVer"
} else {
    Write-Err "uv not found. Install from https://docs.astral.sh/uv/"
    $ChecksPassed = $false
}

# Java
$JavaFound = $false
if (Get-Command java -ErrorAction SilentlyContinue) {
    $JavaVer = (java -version 2>&1 | Select-Object -First 1)
    Write-Ok "Java: $JavaVer"
    $JavaFound = $true
} elseif ($env:JAVA_HOME -and (Test-Path "$env:JAVA_HOME\bin\java.exe")) {
    $JavaVer = (& "$env:JAVA_HOME\bin\java.exe" -version 2>&1 | Select-Object -First 1)
    Write-Ok "Java (via JAVA_HOME): $JavaVer"
    $JavaFound = $true
}

if (-not $JavaFound) {
    Write-Err "Java not found. PySpark requires Java 11+."
    Write-Host ""
    Write-Host "  Quick install options:"
    Write-Host "    winget : winget install Microsoft.OpenJDK.17"
    Write-Host "    scoop  : scoop install openjdk17"
    Write-Host "    Or run : pwsh scripts/demo.ps1 -Install"
    Write-Host ""
    $ChecksPassed = $false
}

if (-not $ChecksPassed) {
    Write-Err "Prerequisite checks failed. Fix the issues above and retry."
    exit 1
}

# ── Ensure dependencies are installed ─────────────────────────────────────────
if (-not (Test-Path ".venv")) {
    Write-Info "No .venv found. Running 'uv sync --extra dev'..."
    uv sync --extra dev
}

# ── Run the demo ──────────────────────────────────────────────────────────────
Write-Host ""
Write-Info "Starting OpenSpark demo pipeline..."
Write-Host ""

if (-not $env:OPENSPARK_ENV) {
    $env:OPENSPARK_ENV = "local"
}

uv run python -m jobs.demo

exit 0
