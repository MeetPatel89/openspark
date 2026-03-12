"""Environment diagnostics for openspark.

Checks that your development machine has everything needed to run the
project, with clear messages when something is missing or misconfigured.
Especially useful on corporate machines where proxy, SSL, Java, and
network restrictions cause cryptic failures.

Usage:
    uv run python scripts/doctor.py
    make doctor
"""

from __future__ import annotations

import os
import platform
import shutil
import ssl
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

OK = "\033[0;32m[ok]\033[0m   "
WARN = "\033[1;33m[warn]\033[0m "
FAIL = "\033[0;31m[fail]\033[0m "
INFO = "       "

results: list[tuple[str, str]] = []


def ok(msg: str) -> None:
    results.append(("ok", msg))
    print(f"{OK} {msg}")


def warn(msg: str) -> None:
    results.append(("warn", msg))
    print(f"{WARN} {msg}")


def fail(msg: str) -> None:
    results.append(("fail", msg))
    print(f"{FAIL} {msg}")


def info(msg: str) -> None:
    print(f"{INFO} {msg}")


def _run(cmd: list[str]) -> tuple[int, str]:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        return r.returncode, (r.stdout + r.stderr).strip()
    except FileNotFoundError:
        return -1, "command not found"
    except subprocess.TimeoutExpired:
        return -1, "timeout"


# ── Checks ──────────────────────────────────────────────────────────────────


def check_python() -> None:
    v = sys.version_info
    ver = f"{v.major}.{v.minor}.{v.micro}"
    if v >= (3, 10):
        ok(f"Python {ver}")
    else:
        fail(f"Python {ver} (need >= 3.10)")


def check_java() -> None:
    java_home = os.getenv("JAVA_HOME", "")
    java_bin = shutil.which("java")

    if not java_bin and java_home:
        candidate = Path(java_home) / "bin" / "java"
        if candidate.exists():
            java_bin = str(candidate)

    if not java_bin:
        warn("Java not found (Spark tests will fail; pure Python dev works)")
        info("Install: sdk install java 17.0.12-tem  (SDKMAN, no sudo)")
        info("Or: https://adoptium.net/")
        return

    code, output = _run([java_bin, "-version"])
    if code == 0:
        version_line = output.split("\n")[0] if output else "unknown"
        ok(f"Java: {version_line}")
        if java_home:
            ok(f"JAVA_HOME={java_home}")
        else:
            warn("JAVA_HOME not set (may cause issues with some Spark operations)")
    else:
        fail(f"Java found at {java_bin} but failed: {output}")


def check_uv() -> None:
    code, output = _run(["uv", "--version"])
    if code == 0:
        ok(f"uv: {output}")
    else:
        fail("uv not found. Install: curl -LsSf https://astral.sh/uv/install.sh | sh")


def check_proxy() -> None:
    proxy = os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY") or os.getenv("http_proxy")
    if proxy:
        ok(f"Proxy: {proxy}")
        no_proxy = os.getenv("NO_PROXY") or os.getenv("no_proxy")
        if no_proxy:
            info(f"NO_PROXY: {no_proxy}")
    else:
        info("No proxy configured (fine if you have direct internet)")


def check_ca_bundle() -> None:
    for var in ("SSL_CERT_FILE", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE"):
        path = os.getenv(var)
        if path:
            if Path(path).is_file():
                ok(f"CA bundle: {path} (via {var})")
            else:
                fail(f"{var}={path} but file does not exist")
            return
    info("No custom CA bundle (fine if not behind SSL-intercepting proxy)")


def check_uv_native_tls() -> None:
    """uv uses rustls which ignores system/env CA bundles by default."""
    ca = os.getenv("SSL_CERT_FILE") or os.getenv("REQUESTS_CA_BUNDLE")
    if ca and not os.getenv("UV_NATIVE_TLS"):
        warn("Custom CA bundle found but UV_NATIVE_TLS is not set")
        info("uv uses rustls (ignores your CA bundle) unless UV_NATIVE_TLS=true")
        info("Fix: export UV_NATIVE_TLS=true")
    elif ca:
        ok("UV_NATIVE_TLS=true (uv will use your CA bundle)")


def check_pypi() -> None:
    index = os.getenv("PIP_INDEX_URL", "https://pypi.org/simple/")
    ctx = ssl.create_default_context()
    ca = os.getenv("SSL_CERT_FILE") or os.getenv("REQUESTS_CA_BUNDLE")
    if ca and Path(ca).is_file():
        ctx.load_verify_locations(ca)
    try:
        req = urllib.request.Request(index, method="HEAD")
        urllib.request.urlopen(req, context=ctx, timeout=10)
        ok(f"PyPI reachable: {index}")
    except Exception as e:
        fail(f"Cannot reach {index}: {e}")
        info("If behind proxy: export HTTPS_PROXY=http://proxy:port")
        info("If SSL error: export SSL_CERT_FILE=/path/to/ca-bundle.pem")


def check_maven() -> None:
    repo = os.getenv("MAVEN_REPO_URL", "https://repo1.maven.org/maven2")
    ctx = ssl.create_default_context()
    ca = os.getenv("SSL_CERT_FILE") or os.getenv("REQUESTS_CA_BUNDLE")
    if ca and Path(ca).is_file():
        ctx.load_verify_locations(ca)
    try:
        req = urllib.request.Request(repo, method="HEAD")
        urllib.request.urlopen(req, context=ctx, timeout=10)
        ok(f"Maven reachable: {repo}")
    except Exception as e:
        fail(f"Cannot reach {repo}: {e}")
        info(
            "If using internal mirror: export MAVEN_REPO_URL=https://artifactory.corp/maven-central"
        )


def check_docker() -> None:
    code, output = _run(["docker", "version", "--format", "{{.Server.Version}}"])
    if code == 0:
        ok(f"Docker: {output}")
    else:
        warn("Docker not available (optional - local dev works without it)")
        info("If Docker is blocked, use the local Python + Java workflow instead")


def check_disk() -> None:
    tmp = tempfile.gettempdir()
    try:
        usage = shutil.disk_usage(tmp)
        free_gb = usage.free / (1024**3)
        if free_gb > 2:
            ok(f"Temp disk: {free_gb:.1f} GB free ({tmp})")
        elif free_gb > 0.5:
            warn(f"Temp disk: only {free_gb:.1f} GB free ({tmp})")
        else:
            fail(f"Temp disk: {free_gb:.1f} GB free ({tmp}) - Spark needs space for shuffle")
    except OSError:
        warn(f"Cannot check disk usage for {tmp}")


def check_home_filesystem() -> None:
    """Warn if home directory appears to be on a network mount."""
    home = Path.home()

    # Heuristic: check if /proc/mounts shows a network filesystem for home
    if platform.system() == "Linux":
        try:
            mounts = Path("/proc/mounts").read_text()
            home_str = str(home)
            for line in mounts.split("\n"):
                parts = line.split()
                if len(parts) >= 3 and home_str.startswith(parts[1]):
                    fs_type = parts[2]
                    if fs_type in ("nfs", "nfs4", "cifs", "smb", "9p", "fuse.sshfs"):
                        warn(f"Home directory is on {fs_type} ({home})")
                        info("Spark's Ivy cache (~/.ivy2) will be slow on network drives")
                        info("Fix: set OPENSPARK_IVY_CACHE_DIR=/tmp/openspark-ivy")
                        info("     set OPENSPARK_SPARK_LOCAL_DIR=/tmp/openspark-spark")
                        return
        except OSError:
            pass

    ok(f"Home directory: {home}")


def check_windows() -> None:
    if platform.system() == "Windows":
        warn("Running on Windows (not WSL)")
        hadoop_home = os.getenv("HADOOP_HOME")
        if hadoop_home:
            winutils = Path(hadoop_home) / "bin" / "winutils.exe"
            if winutils.exists():
                ok(f"winutils.exe found: {winutils}")
            else:
                fail(f"HADOOP_HOME={hadoop_home} but winutils.exe not found")
        else:
            fail("HADOOP_HOME not set (PySpark will fail on Windows without it)")
            info("Strongly recommended: use WSL2 or Docker instead")


# ── Main ────────────────────────────────────────────────────────────────────


def main() -> None:
    print("== openspark environment check ==\n")

    check_python()
    check_java()
    check_uv()
    print()
    check_proxy()
    check_ca_bundle()
    check_uv_native_tls()
    print()
    check_pypi()
    check_maven()
    print()
    check_docker()
    check_disk()
    check_home_filesystem()
    if platform.system() == "Windows":
        check_windows()

    # Summary
    print()
    counts = {"ok": 0, "warn": 0, "fail": 0}
    for level, _ in results:
        counts[level] += 1
    print(f"== {counts['ok']} ok, {counts['warn']} warnings, {counts['fail']} failures ==")
    if counts["fail"] > 0:
        print("\nFix the failures above before proceeding.")
        sys.exit(1)
    elif counts["warn"] > 0:
        print("\nWarnings are non-blocking but may cause issues later.")
    else:
        print("\nAll good!")


if __name__ == "__main__":
    main()
