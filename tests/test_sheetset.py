import json
from pathlib import Path

import pytest

from shimmy_acad import dst, server, sheet_profiles as sp, sheetset, sheetset_paths
from sim_sheetset import SimSheetSet

DST = r"D:\Synthetic\Project\Synthetic.dst"


@pytest.fixture
def sim(monkeypatch):
    s = SimSheetSet()
    monkeypatch.setattr(server, "_call", s)
    monkeypatch.setattr(server.policy, "is_allowed", lambda p: True)
    return s


# ----- rules -----
def test_validate_finds_the_planted_problems():
    text = " ".join(sheetset.validate(SimSheetSet().rows))
    assert "A-501 is used by" in text and "S-201 has no title" in text and "S-201: the drawing file is missing" in text


def test_key_ignores_case_and_spaces():
    assert sheetset.key(" a-101 ") == sheetset.key("A-101")


def test_sort_order_is_general_then_architectural():
    rows = [r for r in SimSheetSet().rows if r["type"] == "sheet"]
    ordered = [r["number"] for r in sorted(rows, key=sheetset.sort_key)]
    assert ordered[0] == "G-001" and ordered.index("A-101") < ordered.index("A-102") < ordered.index("S-201")


def test_plan_changes_allows_a_swap_and_refuses_a_clash():
    rows = SimSheetSet().rows
    swap = [{"match": {"number": "A-101"}, "set": {"number": "A-102"}},
            {"match": {"number": "A-102"}, "set": {"number": "A-101"}}]
    assert len(sheetset.plan_changes(rows, swap)) == 2
    with pytest.raises(ValueError, match="two sheets"):
        sheetset.plan_changes(rows, [{"match": {"number": "A-101"}, "set": {"number": "a-102"}}])


def test_plan_changes_refuses_bad_requests():
    rows = SimSheetSet().rows
    for bad in ([], [{"match": {"number": "Z-9"}, "set": {"title": "x"}}],
                [{"match": {"number": "A-101"}, "set": {"colour": "red"}}],
                [{"match": {"number": "A-101"}, "set": {"number": " "}}],
                [{"match": {"number": "A-501"}, "set": {"title": "x"}}]):  # two sheets share A-501: match by name instead
        with pytest.raises(ValueError):
            sheetset.plan_changes(rows, bad)


def test_validate_new_sheet():
    rows = SimSheetSet().rows
    assert sheetset.validate_new_sheet(rows, "A-103", "Roof Plan", None) == "A-103 Roof Plan"
    for number, name in (("a-101", None), ("", None), ("A-103", "A-101 First Floor Plan"), ("A-103", "bad:name")):
        with pytest.raises(ValueError):
            sheetset.validate_new_sheet(rows, number, "T", name)


def test_table_values_keep_sheet_set_order():
    vals = sheetset.table_values(SimSheetSet().rows)
    assert vals[0] == ["SHEET", "TITLE", "REV", "DATE"] and vals[1][0] == "G-001" and len(vals) == 8


# ----- paths -----
def test_paths_report_folders_outside_files_and_new_sheet_location():
    s = SimSheetSet()
    out = sheetset_paths.analyse(DST, s.new_sheet_location, s.rows)
    assert out["folders"]["Sheets"] and out["outside_sheet_set_folder"][0]["sheet"] == "1-01"
    assert out["missing_files"] == ["S-201"] and out["new_sheets_inside_sheet_set_folder"] is True
    assert sheetset_paths.analyse(DST, r"E:\Other", s.rows)["new_sheets_inside_sheet_set_folder"] is False


# ----- tools against the fake Sheet Set Manager -----
def test_list_tool(sim):
    out = server.acad_sheetset_list(DST)
    assert out["sheet_count"] == 7 and out["problems"] and out["folders"]["folders"] and out["template"]["layout"] == "ARCH D"


def test_list_refuses_non_dst_and_relative(sim):
    for bad in (r"D:\x\a.dwg", "a.dst"):
        with pytest.raises(Exception):
            server.acad_sheetset_list(bad)


def test_add_sheet_sends_a_checked_request(sim):
    out = server.acad_sheetset_add_sheet(DST, "A-103", "Roof Plan", subset="Architectural")
    assert out["file"].endswith("A-103 Roof Plan.dwg") and out["file_exists"] and sim.backups == 1
    with pytest.raises(RuntimeError, match="already"):
        server.acad_sheetset_add_sheet(DST, "A-103", "Again")
    assert [c for c in sim.calls if c[0] == "sheetset_add_sheet"].__len__() == 1


def test_add_sheet_needs_both_template_parts(sim):
    with pytest.raises(RuntimeError, match="both"):
        server.acad_sheetset_add_sheet(DST, "A-104", "T", template_file=r"D:\T\a.dwt")
    with pytest.raises(RuntimeError, match=".dwt"):
        server.acad_sheetset_add_sheet(DST, "A-104", "T", template_file=r"D:\T\a.txt", template_layout="X")


def test_title_block_failure_is_reported_not_raised(sim, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("cannot open")
    monkeypatch.setattr(server, "acad_open", boom)
    out = server.acad_sheetset_add_sheet(DST, "A-105", "Sections", title_block_xref=r"D:\TB\title.dwg")
    assert out["added"] == "A-105" and out["title_block"]["done"] is False and "cannot open" in out["title_block"]["why"]


def test_renumber_swap_and_clash(sim):
    swap = [{"match": {"number": "A-101"}, "set": {"number": "A-102"}},
            {"match": {"number": "A-102"}, "set": {"number": "A-101"}}]
    server.acad_sheetset_renumber(DST, swap)
    nums = {r["name"]: r["number"] for r in sim.rows if r["type"] == "sheet"}
    assert nums["A-101 First Floor Plan"] == "A-102" and nums["A-102 Second Floor Plan"] == "A-101"
    before = [c for c in sim.calls if c[0] == "sheetset_renumber"]
    with pytest.raises(RuntimeError, match="two sheets"):
        server.acad_sheetset_renumber(DST, [{"match": {"number": "G-001"}, "set": {"number": "A-101"}}])
    assert [c for c in sim.calls if c[0] == "sheetset_renumber"] == before  # nothing was sent


def test_table_tool_uses_the_style(sim, monkeypatch):
    seen = {}
    monkeypatch.setattr(server, "acad_add_table", lambda *a, **k: seen.update(k, values=a[3]) or {"handle": "1"})
    server.acad_sheetset_table(DST, [0, 0], table_style="Standard")
    assert seen["table_style"] == "Standard" and seen["values"][0][0] == "SHEET"


def test_list_records_a_profile(sim, tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    out = server.acad_sheetset_list(DST, profile="acme")
    assert Path(out["profile_saved"]).is_file() and sp.load("acme")["ranges"]["A-5xx"]["count"] == 2


# ----- profiles and .dst -----
def test_profile_does_not_double_count_the_same_drawing():
    prof = sp.template("t")
    rows = [{"number": "A-101", "title": "Plan"}, {"number": "A-501", "title": "Details"}, {"number": "1-01", "title": "Site"}]
    sp.observe(prof, rows, "Demo.dst")
    sp.observe(prof, rows, "Demo.dst")
    assert prof["formats_seen"] == {"letter-number": 2, "number-number": 1}


def test_profile_save_load_and_bad_name(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    sp.save(sp.set_meaning(sp.template("acme"), "A-5xx", "details"))
    assert sp.load("acme")["meanings"]["A-5xx"] == "details"
    with pytest.raises(ValueError):
        sp.path_for("../evil")


def test_shipped_template_is_empty():
    data = json.loads((Path(__file__).parent.parent / "profiles" / "default.json").read_text())
    assert data["ranges"] == {} and data["company"] == "" and data["sources"] == {}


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
