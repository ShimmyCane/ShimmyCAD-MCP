"""Sheet numbering profiles: what number formats a company uses, and what its number ranges tend to hold.

A profile starts empty. Every time a sheet index is built, the numbers and titles are folded in (observe), so the
profile slowly records: which formats appear (A-101, A101, 1-01), and for each discipline letter and number range
(A-1xx, A-5xx) a few sample titles. That is how "A-5xx holds details" becomes visible over time.
Company profiles hold company data, so they live on this PC (not in git), in
%LOCALAPPDATA%\\ShimmyACAD2027\\profiles\\<name>.json. The repo ships only an empty template, profiles/default.json.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

SCHEMA = 1
SAMPLES = 5  # titles kept per range
MAX_SOURCES = 200  # drawings remembered per profile

# Built-in formats, tried in order. Normalised numbers use one dash: A-101, A-1.01, 1-01.
FORMATS: dict[str, tuple[str, str]] = {
    "letter-number": (r"^[A-Z]{1,3}-\d{1,4}$", "A-101, A-1"),
    "letter-number-dot": (r"^[A-Z]{1,3}-\d{1,4}\.\d{1,2}$", "A-1.01"),
    "number-number": (r"^\d{1,3}[-.]\d{1,3}$", "1-01, 12.03"),
}


def template(name: str = "default", company: str = "") -> dict[str, Any]:
    return {"schema": SCHEMA, "name": name, "company": company, "notes": "",
            "formats_seen": {}, "ranges": {}, "meanings": {}, "sources": {}}


def profile_dir() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "ShimmyACAD2027" / "profiles"


def valid_name(name: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", name or ""):
        raise ValueError("A profile name is 1 to 40 letters, digits, dashes or underscores.")
    return name


def path_for(name: str) -> Path:
    return profile_dir() / f"{valid_name(name)}.json"


def load(name: str) -> dict[str, Any]:
    p = path_for(name)
    if not p.is_file():
        return template(name)
    data = json.loads(p.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise ValueError(f"{p.name}: unknown profile schema {data.get('schema')!r}")
    return data


def save(profile: dict[str, Any]) -> Path:
    p = path_for(profile["name"])
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".json.part")
    tmp.write_text(json.dumps(profile, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(p)
    return p


def classify(number: str) -> str:
    for fid, (pattern, _) in FORMATS.items():
        if re.match(pattern, number):
            return fid
    return "other"


def range_key(number: str) -> str:
    """Discipline and leading digit of the number: A-101 -> 'A-1xx', A-5 -> 'A-5', 1-01 -> '1-xx'."""
    m = re.match(r"^([A-Z]{1,3})-(\d+)", number)
    if m:
        digits = m[2]
        return f"{m[1]}-{digits[0]}{'x' * (len(digits) - 1)}"
    m = re.match(r"^(\d+)[-.]", number)
    return f"{m[1]}-xx" if m else "other"


def observe(profile: dict[str, Any], sheets: list[dict[str, str]], source: str) -> dict[str, Any]:
    """Record one drawing's sheets in the profile. `sheets` rows have 'number' and 'title'; `source` names the
    drawing. A drawing's entry is replaced each time, so building the same index twice does not count twice. The
    format and range tallies are then worked out again from every drawing seen."""
    sources = profile.setdefault("sources", {})
    sources[source] = [{"number": s.get("number", ""), "title": s.get("title", "").strip()} for s in sheets]
    while len(sources) > MAX_SOURCES:
        sources.pop(next(iter(sources)))
    formats: dict[str, int] = {}
    ranges: dict[str, dict[str, Any]] = {}
    for rows in sources.values():
        for row in rows:
            fid = classify(row["number"])
            formats[fid] = formats.get(fid, 0) + 1
            rng = ranges.setdefault(range_key(row["number"]), {"count": 0, "titles": []})
            rng["count"] += 1
            if row["title"] and row["title"] not in rng["titles"] and len(rng["titles"]) < SAMPLES:
                rng["titles"].append(row["title"])
    profile["formats_seen"], profile["ranges"] = formats, ranges
    return profile


def set_meaning(profile: dict[str, Any], key: str, meaning: str) -> dict[str, Any]:
    """Record what a range means for this company, e.g. 'A-5xx' -> 'details'. Yours, not guessed."""
    profile["meanings"][key] = meaning.strip()[:80]
    return profile


def summary(profile: dict[str, Any]) -> dict[str, Any]:
    ranges = {k: {"count": v["count"], "sample_titles": v["titles"],
                  "meaning": profile["meanings"].get(k, "")} for k, v in sorted(profile["ranges"].items())}
    return {"name": profile["name"], "company": profile["company"], "formats_seen": profile["formats_seen"],
            "ranges": ranges}
