"""Download JDBC drivers declared in jars/manifest.yaml.

Fetches each artifact from Maven Central (or an internal mirror) into
docker/jars/, verifying sha256 checksums when provided.

Respects corporate proxy and SSL settings:
  - HTTP_PROXY / HTTPS_PROXY environment variables
  - SSL_CERT_FILE / REQUESTS_CA_BUNDLE for custom CA bundles
  - MAVEN_REPO_URL for internal Artifactory/Nexus mirrors
  - --ca-bundle, --maven-repo CLI overrides

Usage:
    uv run python scripts/fetch_jars.py                # download missing jars
    uv run python scripts/fetch_jars.py --verify        # verify existing only
    uv run python scripts/fetch_jars.py --clean         # remove unlisted jars
    uv run python scripts/fetch_jars.py --offline        # skip downloads, verify only
    uv run python scripts/fetch_jars.py --maven-repo URL # use internal mirror
"""

from __future__ import annotations

import argparse
import hashlib
import os
import ssl
import sys
import urllib.request
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = PROJECT_ROOT / "jars" / "manifest.yaml"
JARS_DIR = PROJECT_ROOT / "docker" / "jars"

MAVEN_CENTRAL = "https://repo1.maven.org/maven2"


# ── Network helpers ─────────────────────────────────────────────────────────


def _build_opener(ca_bundle: str | None = None) -> urllib.request.OpenerDirector:
    """Build a urllib opener that respects proxy env vars and custom CA."""
    handlers: list[urllib.request.BaseHandler] = []

    # Proxy: ProxyHandler reads HTTP_PROXY/HTTPS_PROXY from env by default
    handlers.append(urllib.request.ProxyHandler())

    # SSL: if a CA bundle is specified, build a custom SSL context
    ssl_context = ssl.create_default_context()
    if ca_bundle and Path(ca_bundle).is_file():
        ssl_context.load_verify_locations(ca_bundle)
    handlers.append(urllib.request.HTTPSHandler(context=ssl_context))

    return urllib.request.build_opener(*handlers)


def _resolve_ca_bundle(cli_value: str | None) -> str | None:
    """Resolve CA bundle path from CLI flag or env vars."""
    for source in [
        cli_value,
        os.getenv("OPENSPARK_CA_BUNDLE_PATH"),
        os.getenv("SSL_CERT_FILE"),
        os.getenv("REQUESTS_CA_BUNDLE"),
        os.getenv("CURL_CA_BUNDLE"),
    ]:
        if source and Path(source).is_file():
            return source
    return None


def _resolve_maven_repo(cli_value: str | None, manifest_repo: str | None) -> str:
    """Resolve Maven repository URL. Priority: CLI > env > manifest > default."""
    for source in [
        cli_value,
        os.getenv("OPENSPARK_MAVEN_REPO_URL"),
        os.getenv("MAVEN_REPO_URL"),
        manifest_repo,
    ]:
        if source:
            return source.rstrip("/")
    return MAVEN_CENTRAL


# ── Manifest ────────────────────────────────────────────────────────────────


def load_manifest() -> tuple[list[dict], str | None]:
    """Load driver entries and optional repo URL from the manifest."""
    with open(MANIFEST_PATH) as f:
        data = yaml.safe_load(f) or {}
    drivers = data.get("drivers") or []
    drivers = [d for d in drivers if d is not None]
    repo = data.get("repository")
    return drivers, repo


def maven_url(driver: dict, repo: str) -> str:
    """Build the download URL for a driver."""
    group_path = driver["group"].replace(".", "/")
    artifact = driver["artifact"]
    version = driver["version"]
    filename = f"{artifact}-{version}.jar"
    return f"{repo}/{group_path}/{artifact}/{version}/{filename}"


def jar_filename(driver: dict) -> str:
    return f"{driver['artifact']}-{driver['version']}.jar"


def sha256_of(path: Path) -> str:
    """Compute sha256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


# ── Download / verify ───────────────────────────────────────────────────────


def download_driver(
    driver: dict,
    repo: str,
    opener: urllib.request.OpenerDirector,
) -> Path:
    """Download a single driver jar. Returns the local path."""
    JARS_DIR.mkdir(parents=True, exist_ok=True)
    dest = JARS_DIR / jar_filename(driver)
    url = maven_url(driver, repo)

    if dest.exists():
        print(f"  exists:  {dest.name}")
    else:
        print(f"  fetch:   {url}")
        response = opener.open(url)
        dest.write_bytes(response.read())
        print(f"  saved:   {dest.name}")

    actual_hash = sha256_of(dest)
    expected_hash = driver.get("sha256")

    if expected_hash and expected_hash != "null":
        if actual_hash != expected_hash:
            print(f"  CHECKSUM MISMATCH for {dest.name}!")
            print(f"    expected: {expected_hash}")
            print(f"    actual:   {actual_hash}")
            dest.unlink()
            raise SystemExit(1)
        else:
            print(f"  sha256:  {actual_hash} (verified)")
    else:
        print(f"  sha256:  {actual_hash} (pin this in manifest)")

    return dest


def verify_driver(driver: dict) -> bool:
    """Verify a jar exists and matches its checksum."""
    dest = JARS_DIR / jar_filename(driver)
    if not dest.exists():
        print(f"  MISSING: {dest.name}")
        return False

    actual_hash = sha256_of(dest)
    expected_hash = driver.get("sha256")

    if expected_hash and expected_hash != "null":
        if actual_hash != expected_hash:
            print(f"  MISMATCH: {dest.name}")
            print(f"    expected: {expected_hash}")
            print(f"    actual:   {actual_hash}")
            return False
        print(f"  ok:      {dest.name} ({actual_hash[:12]}...)")
    else:
        print(f"  ok:      {dest.name} (no checksum to verify)")
    return True


def clean_unlisted(drivers: list[dict]) -> None:
    """Remove jars in docker/jars/ that aren't in the manifest."""
    expected_names = {jar_filename(d) for d in drivers}
    for jar_file in JARS_DIR.glob("*.jar"):
        if jar_file.name not in expected_names:
            print(f"  remove:  {jar_file.name} (not in manifest)")
            jar_file.unlink()


# ── CLI ─────────────────────────────────────────────────────────────────────


def main() -> None:
    parser = argparse.ArgumentParser(description="Manage JDBC driver JARs.")
    parser.add_argument("--verify", action="store_true", help="Verify existing jars only")
    parser.add_argument("--clean", action="store_true", help="Remove jars not in manifest")
    parser.add_argument("--offline", action="store_true", help="Skip downloads, verify only")
    parser.add_argument("--maven-repo", help="Maven repository URL (overrides env/manifest)")
    parser.add_argument("--ca-bundle", help="Path to CA certificate bundle (PEM)")
    args = parser.parse_args()

    drivers, manifest_repo = load_manifest()
    if not drivers:
        print("No drivers declared in jars/manifest.yaml (all commented out).")
        return

    repo = _resolve_maven_repo(args.maven_repo, manifest_repo)
    print(f"Manifest:   {len(drivers)} driver(s)")
    print(f"Repository: {repo}\n")

    if args.verify or args.offline:
        ok = all(verify_driver(d) for d in drivers)
        sys.exit(0 if ok else 1)

    ca_bundle = _resolve_ca_bundle(args.ca_bundle)
    if ca_bundle:
        print(f"CA bundle:  {ca_bundle}")
    opener = _build_opener(ca_bundle)

    for driver in drivers:
        download_driver(driver, repo, opener)
        print()

    if args.clean:
        clean_unlisted(drivers)


if __name__ == "__main__":
    main()
