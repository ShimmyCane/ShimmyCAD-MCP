"""Build the user download: downloads/ShimmyCAD-MCP-<version>.zip.

Order: checks (PDF, versions, tests, docs, earlier release hashes), build, update Releases.md, README.md and
index.html, check them (including the page inside the zip), and only then keep the zip and record the hashes in
security/HASH_CHECK.md. If anything fails, the pages are put back and no zip is kept. Earlier zips are never deleted.

Run from the project folder on a PC with AutoCAD 2026 and 2027, the .NET 10 SDK and Node.js, using the project's
Python (it needs pymupdf, from the "guide" extra):
    .venv\\Scripts\\python.exe tools\\make_release.py --notes "What changed, in one line"
The plugin DLLs are always built fresh from the current source; old DLLs in bin\\ are not reused.
It does not install anything and does not touch AutoCAD. npx fetches the pinned MCPB packer from npm.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import uuid
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging"
DOWNLOADS = ROOT / "downloads"
GUIDE_PDF = ROOT / "Template" / "MCP Guide - Latest.pdf"
DOCS_CHECK = ROOT / ".claude" / "skills" / "readme-update" / "check_docs.py"  # private; used when present
# What the mcp-guide build needs inside the extension. todo.md feeds one of the sheets.
GUIDE_BUILDER = ["tools/make_guide_dwg_v4.py", "tools/make_guide_dwg_v3.py", "tools/guide_cells.py",
                 "tools/guide_samples.py", "tools/guide_review.json", "tools/guide_v5_content.json",
                 "tools/guide_v5_layers.json", "todo.md"]
MCPB_PACKER = "@anthropic-ai/mcpb@2.1.2"
# AutoCAD year -> release number, as AutoCAD's plug-in loader expects it.
SERIES = {"2026": "R25.1", "2027": "R26.0"}
UPGRADE_CODE = "{7C1E4E0A-5B7D-4E0B-9E55-2B7C7A1F3D10}"  # never change: identifies this product across versions

# Strings that must never be inside a download: user folders, and any PDB or source path from the build PC.
PRIVATE = re.compile(rb"[A-Za-z]:[\\/]+Users[\\/]+|[A-Za-z]:[\\/][ -~]{0,200}\.pdb", re.IGNORECASE)
# Also this PC's user name and the folder names above the project. Worked out when run, so none is written here.
LOCAL_NAMES = sorted({n for n in (Path.home().name, *ROOT.parts[-4:-1]) if len(n) > 4 and n.lower() != "users"})


def run(*command: str) -> None:
    print("  >", " ".join(command))
    subprocess.run(command, check=True, cwd=ROOT, shell=command[0] == "npx")


def project_version() -> str:
    return re.search(r'^version = "([^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"), re.M)[1]


def private_hits(name: str, data: bytes) -> list[str]:
    """Search a file, and anything zipped inside it. .NET stores some text as UTF-16, so nulls are also removed."""
    hits = []
    if data[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(data)) as inner:
            for item in inner.namelist():
                hits += private_hits(f"{name}!{item}", inner.read(item))
        return hits
    local = [re.escape(n.encode()) for n in LOCAL_NAMES]
    for view in (data, data.replace(b"\0", b"")):
        match = PRIVATE.search(view) or next((m for p in local if (m := re.search(p, view, re.I))), None)
        if match:
            hits.append(f"{name}: {match.group(0)[:80]!r}")
            break
    return hits


def guide_pdf_hits() -> list[str]:
    """The guide PDF is published as it is, so its text and properties are searched first. Pictures inside it cannot
    be searched: a person has to look at them. Extra words to refuse (such as people's names) are read from a file
    that is not published, one per line."""
    import pymupdf

    with pymupdf.open(str(GUIDE_PDF)) as doc:
        text = "\n".join(page.get_text() for page in doc) + str(doc.metadata) + (doc.get_xml_metadata() or "")
    hits = private_hits(GUIDE_PDF.name, text.encode("utf-8"))
    words = ROOT / ".claude/skills/release-make/private-words.txt"
    if words.is_file():
        for word in filter(None, (line.strip() for line in words.read_text(encoding="utf-8").splitlines())):
            if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text, re.IGNORECASE):
                hits.append(f"{GUIDE_PDF.name}: contains the private word '{word}'")
    return hits


def build_plugin(year: str, work: Path) -> Path:
    out = work / f"dll{year}"
    # No debug symbols and a mapped source path: otherwise the DLL records folders from this PC.
    run("dotnet", "build", str(ROOT / "plugin/ShimmyBridge/ShimmyBridge.csproj"), "-c", "Release", "--no-incremental",
        f"-p:AcadYear={year}", f"-p:OutputPath={out}{chr(92)}", "-p:DebugType=none", "-p:DebugSymbols=false",
        f"-p:PathMap={ROOT}=/src", "-p:IncludeSourceRevisionInInformationalVersion=false", "--nologo", "-v", "quiet")
    dll = next(out.rglob("ShimmyBridge.dll"))
    return dll


def package_xml(version: str) -> str:
    product = "{" + str(uuid.uuid5(uuid.NAMESPACE_URL, f"shimmycad-mcp/{version}")).upper() + "}"
    components = "".join(
        f'  <Components>\n'
        f'    <RuntimeRequirements OS="Win64" Platform="AutoCAD" SeriesMin="{series}" SeriesMax="{series}" />\n'
        f'    <ComponentEntry AppName="ShimmyBridge" AppDescription="ShimmyCAD bridge for AutoCAD {year}" '
        f'AppType=".Net" ModuleName="./Contents/{year}/ShimmyBridge.dll" />\n'
        f'  </Components>\n'
        for year, series in SERIES.items())
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            f'<ApplicationPackage SchemaVersion="1.0" AppVersion="{version}" Name="ShimmyBridge" '
            'Description="ShimmyCAD MCP bridge. Type SHIMMYSTART." Author="ShimmyCAD MCP contributors" '
            f'ProductCode="{product}" UpgradeCode="{UPGRADE_CODE}">\n{components}</ApplicationPackage>\n')


def build_mcpb(version: str, work: Path) -> Path:
    folder = work / "mcpb"
    (folder / "server").mkdir(parents=True)
    manifest = json.loads((PACKAGING / "mcpb/manifest.json").read_text(encoding="utf-8"))
    manifest["version"] = version
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    toml = (PACKAGING / "mcpb/pyproject.toml").read_text(encoding="utf-8")
    (folder / "pyproject.toml").write_text(toml.replace('version = "0.0.0"', f'version = "{version}"'), encoding="utf-8")
    shutil.copy2(PACKAGING / "mcpb/run.py", folder / "server/run.py")
    shutil.copytree(ROOT / "server/shimmy_acad", folder / "server/shimmy_acad", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(ROOT / "LICENSE", folder / "LICENSE")
    (folder / "tools").mkdir()
    for name in GUIDE_BUILDER:
        shutil.copy2(ROOT / name, folder / name)
    out = work / "shimmycad.mcpb"
    run("npx", "--yes", MCPB_PACKER, "validate", str(folder / "manifest.json"))
    run("npx", "--yes", MCPB_PACKER, "pack", str(folder), str(out))
    return out


def marked(text: str, name: str, body: str) -> str:
    pattern = re.compile(rf"(<!-- {name}:start -->\n).*?(<!-- {name}:end -->)", re.S)
    if not pattern.search(text):
        raise SystemExit(f"The {name} markers are missing from a Markdown file.")
    return pattern.sub(lambda m: m[1] + body + m[2], text)


def update_readme(version: str, zip_path: Path) -> None:
    page = ROOT / "README.md"
    line = (f"**Only want to use it?** [Download version {version}](downloads/{zip_path.name}) (experimental), then follow "
            "the [user guide](docs/USER_GUIDE.md). See [Releases](Releases.md). The steps below install from source.\n")
    page.write_text(marked(page.read_text(encoding="utf-8"), "release", line), encoding="utf-8")


def earlier_releases(version: str) -> str:
    """Older zips stay in downloads/. They are listed with their checksums."""
    rows = []
    for path in DOWNLOADS.glob("ShimmyCAD-MCP-*.zip"):
        found = re.fullmatch(r"ShimmyCAD-MCP-(\d+\.\d+\.\d+)\.zip", path.name)
        if found and found[1] != version:
            rows.append((tuple(map(int, found[1].split("."))), found[1], path))
    if not rows:
        return "No earlier zip is kept in `downloads/` yet.\n"
    return ("Older versions can have faults that were fixed later. Use the current one unless you have a reason not to.\n\n"
            "| Version | Download | SHA-256 |\n|---|---|---|\n" + "".join(
                f"| {v} | [{p.name}](downloads/{p.name}) | `{hashlib.sha256(p.read_bytes()).hexdigest()}` |\n"
                for _, v, p in sorted(rows, reverse=True)))


def update_releases(version: str, zip_name: str, notes: str, size: str, sha: str) -> None:
    today = datetime.date.today().isoformat()
    current = (f"| | |\n|---|---|\n"
               f"| **Download** | [{zip_name}](downloads/{zip_name}) |\n"
               f"| Version | {version} (experimental) |\n"
               f"| Built | {today} |\n"
               f"| Size | {size} |\n"
               f"| For | AutoCAD 2026 and 2027, Claude Desktop, Windows |\n"
               f"| SHA-256 | {sha} |\n")
    page = ROOT / "Releases.md"
    text = marked(page.read_text(encoding="utf-8"), "current", current)
    text = marked(text, "previous", earlier_releases(version))
    history = re.search(r"<!-- history:start -->\n(.*?)<!-- history:end -->", text, re.S)[1]
    row = f"| {version} | {today} | {notes.replace('|', '/')} |\n"
    rows = [r for r in history.splitlines(keepends=True) if not r.startswith(f"| {version} |")]
    page.write_text(marked(text, "history", row + "".join(rows)), encoding="utf-8")


def version_problems(version: str) -> list[str]:
    """The hand-written pages must already name this version, so that nothing is published half updated."""
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    wanted = [(readme, f"**Status:** version {version},", "README.md status line"),
              (readme, f"Current package version: **{version}**", "README.md section 9"),
              (changelog, f"\n## {version}", "CHANGELOG.md heading")]
    return [f"{where} does not say {version}" for text, needle, where in wanted if needle not in text]


def quality_gates(version: str) -> list[str]:
    """Everything that must pass before anything is built."""
    problems = version_problems(version)
    if subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=ROOT).returncode:
        problems.append("the tests fail")
    import hash_check

    problems += hash_check.check_releases()
    if DOCS_CHECK.is_file():
        if subprocess.run([sys.executable, str(DOCS_CHECK)], cwd=ROOT).returncode:
            problems.append("the docs check fails: update the README, docs and index.html first")
    else:
        print("NOTE: the private docs check is not present; only the version and page checks run.")
    return problems


def check_pages(version: str, zip_name: str, sha: str, offline_page: str) -> list[str]:
    """The README and both web pages must describe this release before it is finalised."""
    online = (ROOT / "index.html").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    releases = (ROOT / "Releases.md").read_text(encoding="utf-8")
    checks = [
        (f"downloads/{zip_name}" in readme, "README.md does not link to the new zip"),
        (f"Download version {version}" in readme, "README.md does not name the new version"),
        (f"downloads/{zip_name}" in online, "index.html does not link to the new zip"),
        (sha in online and sha in releases, "the new checksum is missing from index.html or Releases.md"),
        (f"Version {version}, experimental" in online, "index.html shows another version"),
        (f"Version {version}, experimental" in offline_page, "the page inside the zip shows another version"),
        (f"<tr><td>{version}</td>" in offline_page, "the page inside the zip has no history row for this version"),
    ]
    return [message for ok, message in checks if not ok]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--notes", default="Experimental release.", help="one line for the history table in Releases.md")
    parser.add_argument("--replace-unpublished", action="store_true",
                        help="rebuild a version whose zip already exists. Only if nobody has received it.")
    parser.add_argument("--dry-run", action="store_true",
                        help="build and check everything, then put the pages back and keep no zip")
    args = parser.parse_args()
    version = project_version()
    name = f"ShimmyCAD-MCP-{version}"
    zip_path = DOWNLOADS / f"{name}.zip"
    print(f"Building {name}" + (" (dry run)" if args.dry_run else ""))

    # Fail early: nothing is built if the guide, the pages or the earlier releases are not in order.
    if zip_path.exists() and not (args.replace_unpublished or args.dry_run):
        print(f"STOPPED: {zip_path.name} already exists. Raise the version, or use --replace-unpublished if nobody has it.")
        return 1
    if not GUIDE_PDF.is_file():
        print(f"STOPPED: the guide PDF is missing: {GUIDE_PDF.relative_to(ROOT).as_posix()}")
        return 1
    problems = guide_pdf_hits()
    if problems:
        print("STOPPED: private text in the guide PDF:", *problems, sep="\n  ")
        return 1
    for page, marker in (("README.md", "release"), ("Releases.md", "current"), ("Releases.md", "previous"),
                         ("Releases.md", "history")):
        marked((ROOT / page).read_text(encoding="utf-8"), marker, "")  # checks only; nothing is saved
    sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "security")]
    import hash_check
    import make_previews
    import make_site

    make_previews.main()  # the web page's sheet images, from the latest guide PDF
    (ROOT / "index.html").write_text(make_site.build(), encoding="utf-8")
    problems = quality_gates(version)
    if problems:
        print("STOPPED before building:", *problems, sep="\n  ")
        return 1

    pages = [ROOT / n for n in ("README.md", "Releases.md", "index.html")]
    originals = {p: p.read_bytes() for p in pages}
    old_zip = zip_path.read_bytes() if zip_path.exists() else None
    old_record = hash_check.RECORD.read_bytes() if hash_check.RECORD.exists() else None
    finished = False
    try:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            stage = work / name
            bundle = stage / "ShimmyBridge.bundle"
            for year in SERIES:
                target = bundle / "Contents" / year
                target.mkdir(parents=True)
                shutil.copy2(build_plugin(year, work), target / "ShimmyBridge.dll")
            (bundle / "PackageContents.xml").write_text(package_xml(version), encoding="utf-8")
            shutil.copy2(build_mcpb(version, work), stage / "2 ShimmyCAD.mcpb")
            for bat in ("1 Install AutoCAD plugin.bat", "Uninstall AutoCAD plugin.bat"):
                text = (PACKAGING / bat).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
                (stage / bat).write_bytes(text)
            shutil.copy2(ROOT / "LICENSE", stage / "LICENSE")
            shutil.copy2(GUIDE_PDF, stage / "MCP Guide.pdf")

            # 1. The pages name this version BEFORE the page inside the zip is made. The zip cannot hold its own checksum.
            update_releases(version, zip_path.name, args.notes, "being built", "being built")
            offline_page = make_site.build(offline=True)
            (stage / "index.html").write_text(offline_page, encoding="utf-8")

            files = sorted(p for p in stage.rglob("*") if p.is_file())
            problems = [hit for p in files if p.suffix.lower() != ".pdf"
                        for hit in private_hits(p.relative_to(stage).as_posix(), p.read_bytes())]
            if problems:
                print("STOPPED: private text in the download:", *problems, sep="\n  ")
                return 1

            built = work / zip_path.name
            with zipfile.ZipFile(built, "w", zipfile.ZIP_DEFLATED) as archive:
                for path in files:
                    archive.write(path, f"{name}/{path.relative_to(stage).as_posix()}")
            data = built.read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            size = f"{len(data) / 1_000_000:.1f} MB"

            # 2. Add the size and checksum to the README, Releases.md and index.html, then check them all.
            update_releases(version, zip_path.name, args.notes, size, f"`{sha}`")
            update_readme(version, zip_path)
            (ROOT / "index.html").write_text(make_site.build(), encoding="utf-8")
            with zipfile.ZipFile(built) as archive:
                inside = archive.read(f"{name}/index.html").decode("utf-8")
            problems = check_pages(version, zip_path.name, sha, inside)
            if problems:
                print("STOPPED: the pages are not up to date:", *problems, sep="\n  ")
                return 1
            if args.dry_run:
                print(f"DRY RUN PASSED ({size}). Nothing is kept.")
                return 0

            # 3. Only now does the zip go into downloads/. Earlier releases stay there.
            DOWNLOADS.mkdir(exist_ok=True)
            shutil.copyfile(built, zip_path)
            if DOCS_CHECK.is_file() and subprocess.run([sys.executable, str(DOCS_CHECK)], cwd=ROOT).returncode:
                print("STOPPED: the docs check failed after the pages were updated.")
                return 1
            hash_check.update(replaced=version if old_zip else None)
            if hash_check.check_releases() or hash_check.check_files():
                print("STOPPED: the new hash record does not verify.")
                return 1
            finished = True
    finally:
        if not finished:  # dry run, failure or interruption: leave the project as it was
            for path, content in originals.items():
                path.write_bytes(content)
            if not args.dry_run:
                if old_zip is not None:
                    zip_path.write_bytes(old_zip)
                elif zip_path.exists():
                    zip_path.unlink()
                if old_record is not None:
                    hash_check.RECORD.write_bytes(old_record)
    print(f"Done: {zip_path.relative_to(ROOT).as_posix()}  ({zip_path.stat().st_size / 1_000_000:.2f} MB)")
    print("Hash record updated: security/HASH_CHECK.md")
    print("Look at every image in assets/guide before publishing: the scan cannot read pictures.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
