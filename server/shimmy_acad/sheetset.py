"""Sheet set rules: checks and plans for the real Sheet Set Manager. No AutoCAD calls here.

The plug-in reads and writes the sheet set (.dst) through AutoCAD's own Sheet Set Manager objects. This module checks
what comes back (duplicate numbers, missing titles, missing files) and checks a re-number or re-name request before
anything is sent, so a clash is caught while nothing has changed. A sheet row is a dict with:
number, title, name, subset, file, file_exists, revision, revision_date, description.
"""

from __future__ import annotations

import re
from typing import Any

EDITABLE = ("number", "title", "name", "description", "revision", "revision_date")
# The usual drawing-set order. Unknown discipline letters sort after these.
ORDER = "GCLASMEPFT"


def key(number: str) -> str:
    """How two sheet numbers are compared: case and spaces do not count. 'a-101' and 'A-101 ' are one number."""
    return re.sub(r"\s+", "", number or "").upper()


def sort_key(row: dict[str, Any]) -> tuple[int, str, float, str]:
    number = key(row.get("number", ""))
    letters = re.match(r"[A-Z]+", number)
    prefix = letters[0] if letters else ""
    rank = ORDER.find(prefix[:1]) if prefix else -1
    tail = re.search(r"\d+(?:\.\d+)?", number)
    return (rank if rank >= 0 else len(ORDER), prefix, float(tail[0]) if tail else 0.0, number)


def sheets_only(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in rows if r.get("type", "sheet") == "sheet"]


def validate(rows: list[dict[str, Any]]) -> list[str]:
    """Problems worth showing the user. Order in the sheet set is kept as it is; this only reports."""
    problems: list[str] = []
    seen: dict[str, str] = {}
    for r in sheets_only(rows):
        label = r.get("name") or r.get("number") or "(unnamed)"
        num = key(r.get("number", ""))
        if not num:
            problems.append(f"Sheet '{label}' has no number.")
        elif num in seen:
            problems.append(f"Sheet number {r['number']} is used by '{seen[num]}' and '{label}'.")
        else:
            seen[num] = label
        if not (r.get("title") or "").strip():
            problems.append(f"Sheet {r.get('number') or label} has no title.")
        if r.get("file") and r.get("file_exists") is False:
            problems.append(f"Sheet {r.get('number') or label}: the drawing file is missing: {r['file']}")
    return problems


def table_values(rows: list[dict[str, Any]], sort: bool = False) -> list[list[str]]:
    """Header row plus one row per sheet, for acad_add_table. Sheet set order is kept unless sort=True."""
    sheets = sheets_only(rows)
    if sort:
        sheets = sorted(sheets, key=sort_key)
    return [["SHEET", "TITLE", "REV", "DATE"]] + [
        [r.get("number", ""), r.get("title", ""), r.get("revision", ""), r.get("revision_date", "")] for r in sheets]


def _find(rows: list[dict[str, Any]], match: dict[str, str]) -> dict[str, Any]:
    if not match or set(match) - {"number", "name"}:
        raise ValueError("Each change needs match: {\"number\": ...} or {\"name\": ...}.")
    field, wanted = next(iter(match.items()))
    hits = [r for r in sheets_only(rows)
            if (key(r.get("number", "")) == key(wanted) if field == "number" else r.get("name") == wanted)]
    if not hits:
        raise ValueError(f"No sheet with {field} '{wanted}'.")
    if len(hits) > 1:
        raise ValueError(f"{len(hits)} sheets have {field} '{wanted}'. Match by name instead.")
    return hits[0]


def plan_changes(rows: list[dict[str, Any]], changes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Check a list of {match, set} edits against the current rows. Returns the edits to send, each with the sheet's
    current number and name. Raises ValueError, changing nothing, if a sheet is missing, a field cannot be set, or the
    numbers would clash once all edits are applied. Swapping two numbers in one request is allowed."""
    if not changes:
        raise ValueError("No changes given.")
    after = {id(r): dict(r) for r in sheets_only(rows)}
    changed: set[int] = set()
    plan: list[dict[str, Any]] = []
    for change in changes:
        row = _find(rows, change.get("match") or {})
        values = change.get("set") or {}
        bad = set(values) - set(EDITABLE)
        if bad or not values:
            raise ValueError(f"set must use only {list(EDITABLE)}; got {sorted(bad) or 'nothing'}.")
        clean = {k: str(v).strip() for k, v in values.items()}
        if clean.get("number") == "" or clean.get("name") == "":
            raise ValueError("A sheet's number and name cannot be blank.")
        after[id(row)].update(clean)
        changed.add(id(row))
        plan.append({"number": row.get("number", ""), "name": row.get("name", ""), "set": clean})
    # Only a clash that these edits create counts. A duplicate that was already there is reported by validate().
    counts: dict[str, int] = {}
    for r in after.values():
        counts[key(r.get("number", ""))] = counts.get(key(r.get("number", "")), 0) + 1
    for ident in changed:
        number = after[ident].get("number", "")
        if counts[key(number)] > 1:
            raise ValueError(f"These edits would give two sheets the number {number}: nothing was changed.")
    return plan


def validate_new_sheet(rows: list[dict[str, Any]], number: str, title: str, name: str | None) -> str:
    """Check a new sheet before it is made. Returns the sheet name to use (default: number and title)."""
    if not number.strip():
        raise ValueError("A new sheet needs a number.")
    if any(key(r.get("number", "")) == key(number) for r in sheets_only(rows)):
        raise ValueError(f"Sheet number {number} is already in the sheet set.")
    chosen = (name or f"{number.strip()} {title.strip()}").strip()
    if any((r.get("name") or "").lower() == chosen.lower() for r in sheets_only(rows)):
        raise ValueError(f"A sheet named '{chosen}' already exists. Give a different name.")
    bad = [c for c in '<>/\\":;?*|=`' if c in chosen]
    if bad:
        raise ValueError(f"The sheet name cannot contain {' '.join(bad)} (it becomes the drawing's file name).")
    return chosen
