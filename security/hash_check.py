"""SHA-256 record of everything git would publish: each file, each folder and each release zip.

Run from the project folder (needs git on the PATH):
    python security/hash_check.py                 compare the project with security/HASH_CHECK.md
    python security/hash_check.py --releases      compare only the release zips
    python security/hash_check.py --update        record the current state in security/HASH_CHECK.md
    python security/hash_check.py --update --archived 1.2.3
        a release the owner moved to downloads/Archive/: its copy there must match the record, which then lists it
        as not retained. Name each version. Any other missing zip still fails.

Exit code: 0 all match; 1 project files differ from the record; 2 a release zip is wrong.

What it shows: whether files changed, were added or were removed since the record was made, and whether a
release zip is still the file that was recorded. What it cannot show: tampering by someone who can also edit
the record. Compare a download with a checksum from a source you trust.

Text files are hashed with Unix line endings, so that a copy checked out on another system gives the same
result. PDFs, images, drawings and zips are hashed byte for byte: a release zip's value is what
Get-FileHash and sha256sum report.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
RECORD = ROOT / "security" / "HASH_CHECK.md"
BINARY = {".pdf", ".png", ".jpg", ".jpeg", ".zip", ".dwg", ".mcpb", ".dll", ".ico"}
RELEASE = re.compile(r"downloads/ShimmyCAD-MCP-(\d+\.\d+\.\d+)\.zip")
NOT_RETAINED = "not retained"
KEPT = "kept"


def published_files() -> list[str]:
    """Files git would publish, following .gitignore. A throwaway repository is used: nothing here is changed."""
    if not shutil.which("git"):
        raise SystemExit("git is needed to work out which files are published.")
    with tempfile.TemporaryDirectory() as tmp:
        git_dir = str(Path(tmp) / "probe.git")
        subprocess.run(["git", "init", "-q", "--bare", git_dir], check=True)
        out = subprocess.run(
            ["git", f"--git-dir={git_dir}", f"--work-tree={ROOT}", "-c", "core.quotepath=false", "ls-files",
             "--others", "--exclude-standard", "-z"], cwd=ROOT, check=True, capture_output=True).stdout
    names = [n for n in out.decode("utf-8").split("\0") if n]
    return sorted(n for n in names if n != RECORD.relative_to(ROOT).as_posix())  # the record cannot hash itself


def digest(name: str) -> str:
    data = (ROOT / name).read_bytes()
    if PurePosixPath(name).suffix.lower() not in BINARY and b"\0" not in data:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def folder_hashes(files: dict[str, str]) -> dict[str, tuple[int, str]]:
    """Each folder's value covers the names and values of every published file below it. '.' is the whole project."""
    folders = {"."} | {p.as_posix() for name in files for p in PurePosixPath(name).parents}
    result = {}
    for folder in sorted(folders):
        inside = [(n, h) for n, h in sorted(files.items()) if folder == "." or n.startswith(folder + "/")]
        combined = hashlib.sha256("".join(f"{n}\0{h}\n" for n, h in inside).encode("utf-8")).hexdigest()
        result[folder] = (len(inside), combined)
    return result


def release_zips() -> dict[str, tuple[int, str]]:
    found = {}
    for path in sorted((ROOT / "downloads").glob("ShimmyCAD-MCP-*.zip")):
        match = RELEASE.fullmatch(path.relative_to(ROOT).as_posix())
        if match:
            data = path.read_bytes()
            found[match[1]] = (len(data), hashlib.sha256(data).hexdigest())
    return found


def read_record() -> tuple[dict[str, dict], dict[str, str]]:
    releases: dict[str, dict] = {}
    files: dict[str, str] = {}
    if RECORD.is_file():
        text = RECORD.read_text(encoding="utf-8")
        for v, size, sha, status in re.findall(
                r"^\| (\d+\.\d+\.\d+) \| ([\d,]+|-) \| `([0-9a-f]{64})` \| ([^|]+?) \|$", text, re.M):
            releases[v] = {"size": size, "sha": sha, "status": status}
        files = dict(re.findall(r"^\| file \| `([^`]+)` \| `([0-9a-f]{64})` \|$", text, re.M))
    return releases, files


def check_releases() -> list[str]:
    recorded, _ = read_record()
    actual = release_zips()
    problems = []
    for version, row in recorded.items():
        if version in actual:
            if actual[version][1] != row["sha"]:
                problems.append(f"release {version}: the zip is NOT the recorded file")
        elif row["status"] == KEPT:
            problems.append(f"release {version}: recorded as kept, but the zip is missing from downloads/")
    problems += [f"release {v}: in downloads/ but not recorded" for v in actual if v not in recorded]
    return problems


def check_files() -> list[str]:
    _, recorded = read_record()
    if not recorded:
        return ["no file record yet: run with --update"]
    current = {name: digest(name) for name in published_files()}
    return ([f"added:   {n}" for n in sorted(current.keys() - recorded.keys())]
            + [f"removed: {n}" for n in sorted(recorded.keys() - current.keys())]
            + [f"changed: {n}" for n in sorted(current.keys() & recorded.keys()) if current[n] != recorded[n]])


def mark_archived(recorded: dict[str, dict], actual: dict, version: str) -> None:
    """Accept that one named release left downloads/. Its archived copy must be exactly the recorded file."""
    copy = ROOT / "downloads" / "Archive" / f"ShimmyCAD-MCP-{version}.zip"
    if version not in recorded:
        raise SystemExit(f"Refusing to archive {version}: it is not in the record.")
    if version in actual:
        raise SystemExit(f"Refusing to archive {version}: its zip is still in downloads/.")
    if not copy.is_file():
        raise SystemExit(f"Refusing to archive {version}: there is no copy in downloads/Archive/.")
    if hashlib.sha256(copy.read_bytes()).hexdigest() != recorded[version]["sha"]:
        raise SystemExit(f"Refusing to archive {version}: the copy in downloads/Archive/ is NOT the recorded file.")
    recorded[version]["status"] = NOT_RETAINED


def update(replaced: str | None = None, archived: tuple[str, ...] = ()) -> None:
    """Write the record. A recorded release may only get a new value when it is named in `replaced`, and may only
    leave downloads/ when it is named in `archived`."""
    recorded, _ = read_record()
    actual = release_zips()
    for version in archived:
        mark_archived(recorded, actual, version)
    for version, (size, sha) in actual.items():
        old = recorded.get(version)
        if old and old["sha"] != sha and version != replaced:
            raise SystemExit(f"Refusing to update: the {version} zip changed. A release must not change. "
                             f"If it was never shared, use --replaced {version}.")
        recorded[version] = {"size": f"{size:,}", "sha": sha, "status": KEPT}
    for version, row in recorded.items():
        if version not in actual and row["status"] == KEPT:
            raise SystemExit(f"Refusing to update: the {version} zip is missing from downloads/.")

    files = {name: digest(name) for name in published_files()}
    folders = folder_hashes(files)
    order = sorted(recorded, key=lambda v: [int(p) for p in v.split(".")], reverse=True)
    lines = [
        "# Hash check",
        "",
        "Written by `security/hash_check.py`. Do not edit by hand.",
        "",
        f"Recorded {datetime.datetime.now():%Y-%m-%d %H:%M}. {len(files)} published files. This record leaves itself out.",
        "",
        "## Check",
        "",
        "```powershell",
        "python security\\hash_check.py              # everything",
        "python security\\hash_check.py --releases   # the release zips only",
        "Get-FileHash downloads\\ShimmyCAD-MCP-<version>.zip   # one zip, without Python",
        "```",
        "",
        "A match shows that a file is the one recorded here. It does not protect against someone who can change both "
        "the file and this record: compare with a copy you trust. Text files are hashed with Unix line endings; "
        "binary files byte for byte.",
        "",
        "## Releases",
        "",
        "| Version | Bytes | SHA-256 of the zip | Status |",
        "|---|---|---|---|",
        *[f"| {v} | {recorded[v]['size']} | `{recorded[v]['sha']}` | {recorded[v]['status']} |" for v in order],
        "",
        f"`{NOT_RETAINED}`: the zip is no longer in `downloads/`. Its value stays here, so that a recovered copy can be checked.",
        "",
        "## Folders",
        "",
        "One value per folder, covering every published file below it. `.` is the whole project.",
        "",
        "| Folder | Files | SHA-256 |",
        "|---|---|---|",
        *[f"| `{f}` | {n} | `{h}` |" for f, (n, h) in folders.items()],
        "",
        "## Files",
        "",
        "| Type | File | SHA-256 |",
        "|---|---|---|",
        *[f"| file | `{n}` | `{h}` |" for n, h in files.items()],
        "",
    ]
    RECORD.write_text("\n".join(lines), encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Check or record SHA-256 values of the published files.")
    parser.add_argument("--update", action="store_true", help="record the current state")
    parser.add_argument("--replaced", metavar="VERSION", help="with --update: this never-shared release was rebuilt")
    parser.add_argument("--archived", metavar="VERSION", nargs="+", default=[],
                        help="with --update: these releases were moved to downloads/Archive/")
    parser.add_argument("--releases", action="store_true", help="check only the release zips")
    args = parser.parse_args()
    if args.archived and not args.update:
        parser.error("--archived needs --update")
    if args.update:
        update(args.replaced, tuple(args.archived))
        print(f"Recorded in {RECORD.relative_to(ROOT).as_posix()}")
        return 0
    release_problems = check_releases()
    file_problems = [] if args.releases else check_files()
    for line in release_problems + file_problems:
        print(line)
    if release_problems:
        print(f"RELEASE CHECK FAILED ({len(release_problems)}).")
        return 2
    if file_problems:
        print(f"Releases match. {len(file_problems)} difference(s) from the file record.")
        return 1
    print("Releases match." if args.releases else "All releases, folders and files match the record.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
