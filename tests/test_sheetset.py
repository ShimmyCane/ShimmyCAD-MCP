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


# ----- profiles and .dst -----
from shimmy_acad import dst, sheet_profiles as sp  # noqa: E402


def test_profile_does_not_double_count_the_same_drawing():
    prof = sp.template("t")
    rows = [{"number": "A-101", "title": "Plan"}, {"number": "A-501", "title": "Details"}, {"number": "1-01", "title": "Site"}]
    sp.observe(prof, rows, "Demo.dwg")
    sp.observe(prof, rows, "Demo.dwg")
    assert prof["formats_seen"] == {"letter-number": 2, "number-number": 1}
    assert prof["ranges"]["A-5xx"]["titles"] == ["Details"]


def test_profile_save_load_and_bad_name(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    prof = sp.set_meaning(sp.template("acme"), "A-5xx", "details")
    sp.save(prof)
    assert sp.load("acme")["meanings"]["A-5xx"] == "details"
    with pytest.raises(ValueError):
        sp.path_for("../evil")


def test_shipped_template_is_empty():
    data = json.loads((Path(__file__).parent.parent / "profiles" / "default.json").read_text())
    assert data["ranges"] == {} and data["company"] == "" and data["sources"] == {}


def test_number_number_layouts_parse():
    assert sheetset.parse_layout("1-01 Site Plan") == ("1-01", "Site Plan")


def test_dst_inspect_reports_and_never_writes(tmp_path):
    f = tmp_path / "Set.dst"
    f.write_text('<?xml version="1.0"?><SheetSet><Sheet/><Sheet/></SheetSet>')
    before = f.read_bytes()
    out = dst.inspect(f)
    assert out["format"] == "xml" and out["top_tags"]["Sheet"] == 2 and f.read_bytes() == before
    f.write_bytes(b"\x00\x01binary")
    assert dst.inspect(f)["format"] == "binary"
    with pytest.raises(ValueError):
        dst.inspect(tmp_path / "x.dwg")
