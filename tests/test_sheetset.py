import json
from pathlib import Path

import pytest

from shimmy_acad import sheetset

FIX = json.loads((Path(__file__).parent / "fixtures" / "synthetic_sheetset.json").read_text())


def index():
    return sheetset.build_index(FIX["layouts"], FIX["notes"])


def test_order_is_general_then_architectural_then_structural():
    assert [s["number"] for s in index()["sheets"]] == ["G-001", "A-001", "A-101", "A-102", "A-501", "A-501", "S-201"]


def test_notes_fill_revision_and_title():
    rows = {s["number"]: s for s in index()["sheets"]}
    assert rows["A-001"]["revision"] == "2" and rows["A-101"]["title"] == "First Floor Plan"


def test_problems_are_reported():
    text = " ".join(index()["problems"])
    assert "A-501 is used by" in text and "Layout1" in text and "Z-999" in text and "G-001 has no title" in text


def test_model_tab_skipped_and_table_has_header():
    vals = sheetset.table_values(index())
    assert vals[0][0] == "SHEET" and len(vals) == 8


def test_normalise():
    assert sheetset.normalise("a101") == "A-101" and sheetset.normalise("S-201.1") == "S-201.1"


def test_sidecar_round_trip_and_refuses_bad_field(tmp_path):
    p = sheetset.sidecar_path(tmp_path / "Plan.dwg")
    notes = sheetset.apply_titles({}, {"a101": {"title": "Plan", "revision": "A"}})
    sheetset.save_sidecar(p, notes)
    assert sheetset.load_sidecar(p)["A-101"]["revision"] == "A"
    with pytest.raises(ValueError):
        sheetset.apply_titles({}, {"A-101": {"colour": "red"}})
