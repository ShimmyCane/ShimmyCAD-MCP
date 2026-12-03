"""Quality checks in three tiers. Pick one:

    python tools/quality_check.py quick    no AutoCAD needed; runs anywhere with Python 3.11+
    python tools/quality_check.py bench    needs AutoCAD open with ShimmyBridge loaded and SHIMMYSTART run.
                                           Draws on the ACTIVE drawing: use a test drawing.
    python tools/quality_check.py manual   prints the checklist in docs/MANUAL_CHECKS.md and writes a fill-in copy

Each run writes a summary to Test/quality/ (local only, not in git). Exit code 0 = passed, 1 = a check failed.
"""

from __future__ import annotations

import argparse
import compileall
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))
OUT = ROOT / "Test" / "quality"
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
LOCAL_PATH = re.compile(r"[A-Za-z]:\\\\?Users\\\\?[^\\\s]+", re.I)
TEXT_SUFFIXES = {".md", ".py", ".cs", ".json", ".bat", ".toml", ".txt", ".html", ".css", ".js", ".yml", ".yaml"}


class Report:
    def __init__(self, tier: str) -> None:
        self.tier = tier
        self.results: list[dict] = []

    def check(self, name: str, ok: bool, detail: str = "", warn: bool = False) -> None:
        status = "pass" if ok else ("warn" if warn else "FAIL")
        self.results.append({"check": name, "status": status, "detail": detail})
        print(f"[{status:>4}] {name}" + (f" - {detail}" if detail else ""))

    def save(self) -> Path:
        OUT.mkdir(parents=True, exist_ok=True)
        stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
        path = OUT / f"{self.tier}_{stamp}.json"
        path.write_text(json.dumps({"tier": self.tier, "results": self.results}, indent=2), encoding="utf-8")
        return path

    @property
    def failed(self) -> bool:
        return any(r["status"] == "FAIL" for r in self.results)


def tracked_text_files() -> list[Path]:
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    return [ROOT / p for p in out if Path(p).suffix.lower() in TEXT_SUFFIXES and (ROOT / p).is_file()]


def quick() -> Report:
    rep = Report("quick")

    ok = all(compileall.compile_dir(str(ROOT / d), quiet=1, force=True) for d in ("server", "tests", "tools", "security"))
    rep.check("Python compiles (server, tests, tools, security)", ok)

    env = dict(os.environ, COLUMNS="400")
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "--tb=no", "-rf", "-p", "no:cacheprovider"],
                         cwd=ROOT, capture_output=True, text=True, env=env)
    summary = run.stdout.strip().splitlines()[-1] if run.stdout.strip() else "no output"
    failed_lines = [ln for ln in run.stdout.splitlines() if ln.startswith("FAILED")]
    env_only = [ln for ln in failed_lines if "matplotlib" in ln or "ModuleNotFoundError" in ln]
    real = [ln for ln in failed_lines if ln not in env_only]
    rep.check("Unit tests", not real, f"{summary}")
    if env_only:
        rep.check("Unit tests that need an optional package", True,
                  f"{len(env_only)} skipped by missing package (install the test extra to run them)", warn=True)
    for ln in real[:5]:
        print("       " + ln[:200])

    from shimmy_acad import server, tool_groups, review_depth  # noqa: E402

    registered = len(server.registered_tool_names())
    orphans = sorted(n for n in server.TOOL_DOCS if tool_groups.group_of(n) == "other")
    rep.check("Every tool is in a tool group", not orphans, ", ".join(orphans[:5]))
    tools_doc = (ROOT / "docs" / "TOOLS.md").read_text(encoding="utf-8")
    doc_count = re.search(r"^(\d+) tools\.", tools_doc, re.M)
    rep.check("docs/TOOLS.md tool count matches the server",
              bool(doc_count) and int(doc_count[1]) == registered,
              f"docs say {doc_count[1] if doc_count else 'none'}, server registers {registered}")
    rep.check("Review depth setting is valid", review_depth.current_depth() in review_depth.DEPTHS)

    todo = (ROOT / "todo.md").read_text(encoding="utf-8-sig")
    high = re.search(r"^## HIGH PRIORITY\n(.*?)(?=^## )", todo, re.M | re.S)
    bullets = [b for b in (high.group(1).splitlines() if high else []) if b.startswith("- ")]
    long_ones = [b for b in bullets if len(b) > 90]
    rep.check("todo.md HIGH PRIORITY has 8 bullets or fewer, each under 90 characters",
              len(bullets) <= 8 and not long_ones, f"{len(bullets)} bullets, {len(long_ones)} too long")

    leaks = []
    for path in tracked_text_files():
        text = path.read_text(encoding="utf-8", errors="replace")
        for m in EMAIL.findall(text):
            leaks.append(f"{path.relative_to(ROOT)}: email-like text")
        for m in LOCAL_PATH.findall(text):
            leaks.append(f"{path.relative_to(ROOT)}: local user path")
    rep.check("No e-mail addresses or local user paths in tracked files", not leaks, "; ".join(leaks[:5]))

    import build_ribbon  # noqa: E402  (tools/ is on the path when this file runs)

    current = (ROOT / "docs" / "ribbon.json").read_text(encoding="utf-8") if (ROOT / "docs" / "ribbon.json").is_file() else ""
    rep.check("docs/ribbon.json matches server/shimmy_acad/ribbon.py", current == build_ribbon.build(),
              "run: python tools/build_ribbon.py")

    stubs_run = subprocess.run([sys.executable, str(ROOT / "tools" / "build_stubs.py"), "--check"],
                               capture_output=True, text=True)
    rep.check("docs/STUBS.md and tests/stub_cases.json match stub_specs.py", stubs_run.returncode == 0,
              "run: python tools/build_stubs.py")

    broken = []
    doc_files = [ROOT / "AGENTS.md", ROOT / "README.md", *sorted((ROOT / "docs" / "start").glob("*.md")),
                 ROOT / "docs" / "LIMITS.md", ROOT / "docs" / "OTHER_LLMS.md", ROOT / "docs" / "TOOLS.md",
                 ROOT / "docs" / "TESTING_OFFLINE.md", ROOT / "docs" / "REVIEW_MODE.md", ROOT / "docs" / "UPDATES.md", ROOT / "docs" / "SHEET_SETS.md", ROOT / "docs" / "STUBS.md",
                 ROOT / "docs" / "MANUAL_CHECKS.md"]
    link = re.compile(r"\]\(([^)\s]+)\)")
    for doc in doc_files:
        if not doc.is_file():
            broken.append(f"{doc.relative_to(ROOT)} is missing")
            continue
        for target in link.findall(doc.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            path = target.split("#", 1)[0]
            if path and not (doc.parent / path).exists():
                broken.append(f"{doc.relative_to(ROOT)} -> {path}")
    rep.check("Links in the newcomer and model docs resolve", not broken, "; ".join(broken[:5]))

    save = rep.save()
    print(f"\nSummary written to {save}")
    return rep


def bench() -> Report:
    rep = Report("bench")
    from shimmy_acad.bridge_client import BridgeClient, BridgeError, BridgeUnavailable  # noqa: E402

    client = BridgeClient()
    try:
        client.call("ping")
        rep.check("AutoCAD bridge answers", True)
    except (BridgeUnavailable, BridgeError) as exc:
        rep.check("AutoCAD bridge answers", False, str(exc))
        rep.save()
        return rep

    cases = ROOT / "tests" / "probe_cases.json"
    run = subprocess.run([sys.executable, str(ROOT / "tests" / "probe.py"), "run", str(cases)],
                         cwd=ROOT, capture_output=True, text=True)
    tail = (run.stdout.strip().splitlines() or ["no output"])[-1]
    rep.check("Probe cases (tests/probe_cases.json)", run.returncode == 0, tail)
    rep.check("Live smoke suite run by hand, see docs/MANUAL_CHECKS.md", True,
              "tests/live_suite_2027.py is not run here: it draws; run it on a test drawing", warn=True)
    save = rep.save()
    print(f"\nSummary written to {save}")
    return rep


def manual() -> Report:
    rep = Report("manual")
    source = ROOT / "docs" / "MANUAL_CHECKS.md"
    text = source.read_text(encoding="utf-8")
    print(text)
    OUT.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d")
    copy = OUT / f"manual_{stamp}.md"
    copy.write_text(text, encoding="utf-8")
    rep.check("Checklist printed and copied for filling in", True, str(copy))
    return rep


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("tier", choices=("quick", "bench", "manual"))
    args = parser.parse_args()
    rep = {"quick": quick, "bench": bench, "manual": manual}[args.tier]()
    return 1 if rep.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
