"""How a sheet set sits on disk: where the .dst is, where new sheets go, and which folder each sheet's drawing is in.
Windows paths on any platform. No AutoCAD calls here; the input is what the plug-in reported."""

from __future__ import annotations

from pathlib import PureWindowsPath
from typing import Any


def _p(text: str) -> PureWindowsPath:
    return PureWindowsPath(text.replace("/", "\\"))


def _relative(path: PureWindowsPath, base: PureWindowsPath) -> str | None:
    try:
        return str(path.relative_to(base))
    except ValueError:
        return None


def analyse(dst_path: str, new_sheet_location: str | None, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Folder structure of a sheet set: sheets grouped by folder (relative to the .dst when inside it), files outside
    the .dst's tree, missing files, and whether new sheets would land inside the tree."""
    root = _p(dst_path).parent
    folders: dict[str, list[str]] = {}
    outside: list[dict[str, str]] = []
    missing: list[str] = []
    for r in rows:
        if r.get("type", "sheet") != "sheet" or not r.get("file"):
            continue
        f = _p(r["file"])
        rel = _relative(f.parent, root)
        label = r.get("number") or r.get("name") or f.name
        if rel is None:
            outside.append({"sheet": label, "file": r["file"]})
            rel = str(f.parent)
        folders.setdefault("." if rel == "." else rel, []).append(label)
        if r.get("file_exists") is False:
            missing.append(label)
    out: dict[str, Any] = {
        "sheet_set_folder": str(root),
        "folders": {k: sorted(v) for k, v in sorted(folders.items())},
        "outside_sheet_set_folder": outside,
        "missing_files": missing,
    }
    if new_sheet_location:
        loc = _p(new_sheet_location)
        out["new_sheet_location"] = str(loc)
        out["new_sheets_inside_sheet_set_folder"] = _relative(loc, root) is not None
    else:
        out["new_sheet_location"] = None
    notes = []
    if outside:
        notes.append("Some drawings sit outside the sheet set's folder, so moving the folder would break them.")
    if missing:
        notes.append("Some sheet drawings are missing from disk.")
    if new_sheet_location and not out["new_sheets_inside_sheet_set_folder"]:
        notes.append("New sheets would be created outside the sheet set's folder.")
    out["notes"] = notes
    return out
