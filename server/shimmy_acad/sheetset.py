"""A sheet index built from the layouts in a drawing. No AutoCAD calls here.

This is not AutoCAD's Sheet Set Manager (.dst files). It reads layout names that follow a number-and-title
convention ("A-101 First Floor Plan"), adds titles and revisions kept in a small file beside the drawing, checks
the numbering, and returns rows for an index table. See docs/SHEET_SETS.md for why, and for the real Sheet Set Manager.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCHEMA = 1
# Letters, optional dash, digits, optional .digits: A-101, A101, S-201.1. Then a separator and the title.
NAME = re.compile(r"^(?P<number>[A-Za-z]{1,3}[-.]?\d{1,4}(?:\.\d{1,2})?|\d{1,3}[-.]\d{1,3})(?:[\s_-]+(?P<title>.+))?$")
# The usual drawing-set order. Unknown discipline letters sort after these, alphabetically.
ORDER = "GCLASMEPFT"


@dataclass
class Sheet:
    layout: str
    number: str
    title: str
    revision: str = ""
    date: str = ""
    discipline: str = ""
    problems: tuple[str, ...] = ()

    def row(self) -> list[str]:
        return [self.number, self.title, self.revision, self.date]


def sidecar_path(drawing: Path) -> Path:
    return drawing.with_name(f"{drawing.stem}.sheets.json")


def normalise(number: str) -> str:
    """A101, a-101 and A-101 are one sheet number: letters upper-cased, one dash."""
    m = re.match(r"^([A-Za-z]+)[-.]?(\d.*)$", number.strip())
    return f"{m[1].upper()}-{m[2]}" if m else number.strip().upper()


def parse_layout(name: str) -> tuple[str, str] | None:
    m = NAME.match(name.strip())
    return (normalise(m["number"]), (m["title"] or "").strip()) if m else None


def sort_key(sheet: Sheet) -> tuple[int, str, float, str]:
    letters = re.match(r"[A-Z]+", sheet.number)
    prefix = letters[0] if letters else ""
    rank = ORDER.find(prefix[:1]) if prefix else -1
    tail = re.search(r"\d.*", sheet.number)
    try:
        numeric = float(tail[0]) if tail else 0.0
    except ValueError:
        numeric = 0.0
    return (rank if rank >= 0 else len(ORDER), prefix, numeric, sheet.number)


def load_sidecar(path: Path) -> dict[str, dict[str, str]]:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA:
        raise ValueError(f"{path.name}: unknown sheet file schema {data.get('schema')!r}")
    return {str(k): {str(a): str(b) for a, b in v.items()} for k, v in data.get("sheets", {}).items()}


def save_sidecar(path: Path, sheets: dict[str, dict[str, str]]) -> None:
    tmp = path.with_suffix(".json.part")
    tmp.write_text(json.dumps({"schema": SCHEMA, "sheets": sheets}, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(path)


def build_index(layouts: list[dict[str, Any]], notes: dict[str, dict[str, str]] | None = None) -> dict[str, Any]:
    """Rows and problems. `layouts` is the plug-in's list_layouts result; the model tab is skipped. `notes` maps a
    sheet number to {title, revision, date} and wins over the layout name's title."""
    notes = {normalise(k): v for k, v in (notes or {}).items()}
    sheets: list[Sheet] = []
    unnumbered: list[str] = []
    for lay in layouts:
        name = str(lay.get("name", ""))
        if lay.get("is_model") or name.lower() == "model":
            continue
        parsed = parse_layout(name)
        if parsed is None:
            unnumbered.append(name)
            continue
        number, title = parsed
        extra = notes.get(number, {})
        sheets.append(Sheet(layout=name, number=number, title=extra.get("title") or title,
                            revision=extra.get("revision", ""), date=extra.get("date", ""),
                            discipline=number[0]))
    problems: list[str] = []
    seen: dict[str, str] = {}
    for s in sheets:
        if s.number in seen:
            problems.append(f"Sheet number {s.number} is used by '{seen[s.number]}' and '{s.layout}'.")
        seen.setdefault(s.number, s.layout)
        if not s.title:
            problems.append(f"Sheet {s.number} has no title. Add one in the layout name or with set_titles.")
    for name in unnumbered:
        problems.append(f"Layout '{name}' has no sheet number (expected like 'A-101 First Floor Plan'). Left out.")
    for number in notes:
        if number not in seen:
            problems.append(f"The sheet file has notes for {number}, but no layout has that number.")
    sheets.sort(key=sort_key)
    return {"sheets": [{"number": s.number, "title": s.title, "revision": s.revision, "date": s.date,
                        "layout": s.layout} for s in sheets],
            "count": len(sheets), "problems": problems}


def table_values(index: dict[str, Any]) -> list[list[str]]:
    """Header row plus one row per sheet, ready for acad_add_table."""
    return [["SHEET", "TITLE", "REV", "DATE"]] + [[s["number"], s["title"], s["revision"], s["date"]]
                                                   for s in index["sheets"]]


def apply_titles(notes: dict[str, dict[str, str]], updates: dict[str, dict[str, str]]) -> dict[str, dict[str, str]]:
    """Merge {number: {title, revision, date}} into the notes. Unknown keys are refused, so a typo is not stored."""
    out = {k: dict(v) for k, v in notes.items()}
    for number, fields in updates.items():
        bad = set(fields) - {"title", "revision", "date"}
        if bad:
            raise ValueError(f"Sheet {number}: only title, revision and date can be set, not {sorted(bad)}.")
        out.setdefault(normalise(number), {}).update({k: str(v)[:120] for k, v in fields.items()})
    return out
