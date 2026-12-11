"""Update check: read a release manifest, pick a newer release, and verify a download. Nothing is installed here.

Flow (see docs/UPDATES.md):
1. fetch_manifest() reads the published list of releases over HTTPS.
2. newer_releases() keeps those newer than the running version, on the channel this user chose.
3. download() saves the zip to a staging folder and checks its size and SHA-256 against the manifest.
4. check_zip_members() refuses a zip with unsafe file names.
Putting the files in place (AutoCAD must be closed for the bridge DLL) is a separate, user-confirmed step.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

SCHEMA = 1
STABLE = "stable"
EXPERIMENTAL = "experimental"
CHANNELS = (STABLE, EXPERIMENTAL)
MAX_MANIFEST_BYTES = 1_000_000
MAX_ZIP_BYTES = 50_000_000
USER_AGENT = "ShimmyCAD-MCP update-check"  # generic: no user, PC or site details are sent
_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
_SHA = re.compile(r"^[0-9a-f]{64}$")


class UpdateError(Exception):
    """A problem a user can act on: a bad manifest, a refused URL, or a download that does not match."""


def parse_version(text: str) -> tuple[int, int, int]:
    match = _VERSION.fullmatch(text or "")
    if not match:
        raise UpdateError(f"Not a version number: {text!r}. Expected MAJOR.MINOR.PATCH.")
    return int(match[1]), int(match[2]), int(match[3])


def require_https(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.netloc:
        raise UpdateError("Updates are fetched only over https://.")
    return url


@dataclass(frozen=True)
class Release:
    version: str
    channel: str
    zip_url: str
    size: int
    sha256: str
    published: str
    notes_url: str | None = None

    @property
    def key(self) -> tuple[int, int, int]:
        return parse_version(self.version)


def load_manifest(data: dict[str, Any]) -> list[Release]:
    """Check the manifest's shape and return its releases. A bad entry stops the whole list: a half-read manifest
    could hide a newer stable release."""
    if not isinstance(data, dict) or data.get("schema") != SCHEMA:
        raise UpdateError(f"Unknown manifest schema: {data.get('schema') if isinstance(data, dict) else data!r}.")
    releases = []
    for entry in data.get("releases", []):
        try:
            release = Release(
                version=str(entry["version"]),
                channel=str(entry["channel"]),
                zip_url=require_https(str(entry["zip_url"])),
                size=int(entry["size"]),
                sha256=str(entry["sha256"]).lower(),
                published=str(entry.get("published", "")),
                notes_url=entry.get("notes_url"),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise UpdateError(f"A manifest entry is missing or wrong: {exc}") from exc
        parse_version(release.version)
        if release.channel not in CHANNELS:
            raise UpdateError(f"Unknown channel {release.channel!r} for {release.version}.")
        if not _SHA.match(release.sha256):
            raise UpdateError(f"The SHA-256 for {release.version} is not 64 hex characters.")
        if not 0 < release.size <= MAX_ZIP_BYTES:
            raise UpdateError(f"The size for {release.version} is outside the allowed range.")
        releases.append(release)
    return releases


def newer_releases(releases: list[Release], current: str, channel: str = STABLE) -> list[Release]:
    """Releases newer than `current`, newest first. A stable user sees only stable releases; an experimental user
    sees both channels."""
    if channel not in CHANNELS:
        raise UpdateError(f"Unknown channel {channel!r}.")
    now = parse_version(current)
    allowed = {STABLE} if channel == STABLE else {STABLE, EXPERIMENTAL}
    found = [r for r in releases if r.channel in allowed and r.key > now]
    return sorted(found, key=lambda r: r.key, reverse=True)


def check_zip_members(names: list[str]) -> list[str]:
    """Problems with the file names inside a zip. An empty list means it is safe to unpack."""
    problems = []
    for name in names:
        posix = name.replace("\\", "/")
        path = PurePosixPath(posix)
        if posix.startswith("/") or re.match(r"^[A-Za-z]:", posix) or ".." in path.parts:
            problems.append(f"unsafe path: {name}")
    return problems


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_file(path: Path, release: Release) -> None:
    """Raise UpdateError unless the file has the size and SHA-256 the manifest gives for this release."""
    actual_size = path.stat().st_size
    if actual_size != release.size:
        raise UpdateError(f"{path.name}: size {actual_size:,} bytes, expected {release.size:,}. Download again.")
    actual = sha256_of(path)
    if actual != release.sha256:
        raise UpdateError(f"{path.name}: SHA-256 does not match the manifest. Do not use this file.")


def staging_dir(base: Path, release: Release) -> Path:
    """Where a verified download waits until the user installs it: base/<version>/."""
    return base / release.version


def _open(url: str, timeout: float):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(request, timeout=timeout)  # noqa: S310 - https only, checked by the caller


def fetch_manifest(url: str, timeout: float = 20.0) -> list[Release]:
    require_https(url)
    try:
        with _open(url, timeout) as response:
            require_https(response.geturl())
            body = response.read(MAX_MANIFEST_BYTES + 1)
    except urllib.error.URLError as exc:
        raise UpdateError(f"Could not reach the release list: {exc.reason}") from exc
    if len(body) > MAX_MANIFEST_BYTES:
        raise UpdateError("The release list is too large to be right.")
    try:
        data = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise UpdateError("The release list is not valid JSON.") from exc
    return load_manifest(data)


def download(release: Release, base: Path, timeout: float = 60.0) -> Path:
    """Save the release zip under base/<version>/ and verify it. A file that fails is deleted."""
    require_https(release.zip_url)
    folder = staging_dir(base, release)
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"ShimmyCAD-MCP-{release.version}.zip"
    part = target.with_suffix(".zip.part")
    try:
        with _open(release.zip_url, timeout) as response:
            require_https(response.geturl())
            with part.open("wb") as handle:
                written = 0
                for block in iter(lambda: response.read(1 << 20), b""):
                    written += len(block)
                    if written > release.size:
                        raise UpdateError("The download is larger than the manifest says. Stopped.")
                    handle.write(block)
        verify_file(part, release)
    except (urllib.error.URLError, OSError) as exc:
        part.unlink(missing_ok=True)
        raise UpdateError(f"Download failed: {getattr(exc, 'reason', exc)}") from exc
    except UpdateError:
        part.unlink(missing_ok=True)
        raise
    part.replace(target)
    return target
