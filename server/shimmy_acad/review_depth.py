"""Self-review of tool results: how deep to check, and a flag and confidence score on each result.

Depth (SHIMMY_REVIEW_DEPTH, or acad_review_depth; default "quick"):
- off:      no checks; results are returned as they are.
- quick:    checks that cost nothing: AutoCAD warnings, zero changes, a missing or malformed handle.
            A result is returned with a `review` field only when a check raised a flag.
- standard: quick, plus empty query results and handles that do not look like AutoCAD handles.
- deep:     standard, plus: a write that was not read back, and numbers that look wrong. Every result carries
            `review`, even a clean one.

The confidence is a heuristic score, not a probability. It starts at 1.0 and loses a fixed weight for each flag.
It says how many checks passed, not how likely the drawing is right. Tune the weights only against real cases.
A flag is information for Claude and the drafter; it never blocks a result.
"""

from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Any

DEPTHS = ("off", "quick", "standard", "deep")
DEFAULT = "quick"
ENV = "SHIMMY_REVIEW_DEPTH"
HANDLE = re.compile(r"^[0-9A-F]{1,16}$")
COUNT_KEYS = ("created", "erased", "moved", "copied", "updated", "count", "inserted")
WRITE_PREFIXES = ("acad_add_", "acad_create_", "acad_insert_", "acad_set_", "acad_transform", "acad_change_",
                  "acad_attach_", "acad_import_", "acad_apply_", "acad_build_", "acad_fillet_", "acad_trim_",
                  "acad_extend_", "acad_break_", "acad_chamfer_", "acad_offset", "acad_polar_array",
                  "acad_match_", "acad_redefine_", "acad_bind_", "acad_detach_", "acad_convert_", "acad_refresh_")
QUERY_PREFIXES = ("acad_list_", "acad_get_", "acad_count_", "acad_query_", "acad_select_", "acad_quick_")
WEIGHTS = {"warnings": 0.5, "zero_change": 0.3, "no_handle": 0.3, "bad_handle": 0.2, "empty_query": 0.2,
           "not_read_back": 0.2, "odd_number": 0.3}


def settings_file() -> Path:
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / "ShimmyACAD2027" / "settings" / "review.json"


def current_depth() -> str:
    """The environment variable wins, then the saved setting, then the default. A bad value falls back to quick."""
    env = os.environ.get(ENV, "").strip().lower()
    if env in DEPTHS:
        return env
    try:
        saved = json.loads(settings_file().read_text(encoding="utf-8")).get("depth", DEFAULT)
    except (OSError, ValueError, AttributeError):
        saved = DEFAULT
    return saved if saved in DEPTHS else DEFAULT


def set_depth(depth: str) -> str:
    if depth not in DEPTHS:
        raise ValueError(f"Review depth must be one of {', '.join(DEPTHS)}.")
    path = settings_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"depth": depth}), encoding="utf-8")
    return depth


def is_write(name: str) -> bool:
    return name.startswith(WRITE_PREFIXES)


def is_query(name: str) -> bool:
    return name.startswith(QUERY_PREFIXES)


def _walk_numbers(value: Any):
    if isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        yield float(value)
    elif isinstance(value, dict):
        for v in value.values():
            yield from _walk_numbers(v)
    elif isinstance(value, list):
        for v in value:
            yield from _walk_numbers(v)


def _handles(result: dict[str, Any]) -> list[str]:
    found = []
    for key, value in result.items():
        if key == "handle" and isinstance(value, str):
            found.append(value)
        elif key in ("handles", "erased_handles") and isinstance(value, list):
            found += [v for v in value if isinstance(v, str)]
    return found


def _flags_for(name: str, result: dict[str, Any], depth: str) -> list[tuple[str, str]]:
    """(weight key, message) for each check that fails. Quick checks always run; the rest by depth."""
    flags: list[tuple[str, str]] = []
    warnings = result.get("warnings")
    if isinstance(warnings, list) and warnings:
        flags.append(("warnings", f"AutoCAD reported {len(warnings)} warning(s): {warnings[0]}"))

    if is_write(name):
        counts = {k: result[k] for k in COUNT_KEYS if isinstance(result.get(k), (int, float))}
        if counts and all(v == 0 for v in counts.values()):
            flags.append(("zero_change", "The tool reports no change. Check the handle, layer or name."))
        handles = _handles(result)
        if not handles and not counts and not result.get("verified"):
            flags.append(("no_handle", "The write returned no handle or count, so it cannot be checked."))
        if depth in ("standard", "deep"):
            for h in handles:
                if not HANDLE.match(h):
                    flags.append(("bad_handle", f"Handle {h!r} does not look like an AutoCAD handle."))
                    break

    if depth in ("standard", "deep") and is_query(name):
        for key, value in result.items():
            if isinstance(value, list) and not value and key not in ("warnings",):
                flags.append(("empty_query", f"'{key}' is empty. Check the layer, type or handle used."))
                break

    if depth == "deep" and is_write(name) and not result.get("verified"):
        flags.append(("not_read_back", "The write was not read back. Run a query on it before relying on it."))
    if depth == "deep":
        for number in _walk_numbers(result):
            if not math.isfinite(number) or abs(number) > 1e6:
                flags.append(("odd_number", f"A number in the result looks wrong: {number}."))
                break
    return flags


def assess(name: str, result: dict[str, Any], depth: str) -> dict[str, Any] | None:
    """The `review` field for one result, or None when nothing needs to be said at this depth."""
    if depth == "off" or not isinstance(result, dict):
        return None
    flags = _flags_for(name, result, depth)
    if depth != "deep" and not flags:
        return None
    score = 1.0
    seen: set[str] = set()
    for key, _ in flags:
        if key not in seen:  # one weight per kind of problem, however many times it happens
            score -= WEIGHTS[key]
            seen.add(key)
    return {
        "depth": depth,
        "confidence": round(max(0.0, score), 2),
        "flags": [message for _, message in flags],
        "note": "Heuristic score: how many checks passed. Not a probability that the drawing is right.",
    }
