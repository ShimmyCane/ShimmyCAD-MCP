"""A fake Sheet Set Manager that answers the plug-in's sheetset_* methods, for tests without AutoCAD.
Behaviour follows what the plug-in is designed to do, not a verified AutoCAD result."""

from __future__ import annotations

import copy
import json
from pathlib import Path

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_sheetset.json"


class SimSheetSet:
    def __init__(self) -> None:
        data = json.loads(FIXTURE.read_text())
        self.dst = data["dst"]
        self.rows = copy.deepcopy(data["rows"])
        self.new_sheet_location = data["new_sheet_location"]
        self.template = (data["template_file"], data["template_layout"])
        self.calls: list[tuple[str, dict]] = []
        self.fail_commit = False
        self.backups = 0

    def __call__(self, method: str, params=None):
        p = params or {}
        self.calls.append((method, p))
        if method == "sheetset_probe":
            return {"available": True, "prog_id_prefix": "AcSmComponents24"}
        if method == "sheetset_list":
            return {"name": "Synthetic", "description": "", "rows": copy.deepcopy(self.rows),
                    "new_sheet_location": self.new_sheet_location, "template_file": self.template[0],
                    "template_layout": self.template[1], "notes": []}
        if method == "sheetset_add_sheet":
            self.backups += 1
            if p.get("new_sheet_dir"):
                self.new_sheet_location = p["new_sheet_dir"]
            if p.get("template_file"):
                self.template = (p["template_file"], p["template_layout"])
            file = self.new_sheet_location + "\\" + p["name"] + ".dwg"
            self.rows.append({"type": "sheet", "number": p["number"], "title": p["title"], "name": p["name"],
                              "description": p["description"], "subset": (p.get("subset") or "") + "/" if p.get("subset") else "",
                              "revision": "", "revision_date": "", "file": file, "file_exists": True, "layout": "Layout1"})
            return {"added": p["number"], "name": p["name"], "file": file, "file_exists": True,
                    "backup": self.dst + ".bak-test", "notes": []}
        if method == "sheetset_renumber":
            self.backups += 1
            staged = copy.deepcopy(self.rows)
            sheets = [r for r in staged if r["type"] == "sheet"]
            targets = []
            for c in p["changes"]:
                field, wanted = next(iter(c["match"].items()))
                hits = [r for r in sheets if (r.get(field) or "").replace(" ", "").upper() == wanted.replace(" ", "").upper()]
                if len(hits) != 1:
                    raise RuntimeError(f"{len(hits)} sheets match {field} '{wanted}'.")
                targets.append((hits[0], c["set"]))
            for row, values in targets:
                row.update(values)
            if self.fail_commit:
                raise RuntimeError("commit failed")  # nothing was applied: rolled back
            self.rows = staged
            return {"changed": [c["match"] for c in p["changes"]], "backup": self.dst + ".bak-test"}
        raise RuntimeError(f"SimSheetSet: no method {method}")
