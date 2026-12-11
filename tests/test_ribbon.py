"""The ribbon catalogue: every tool has one place on it, and the search finds drafters' words and command names."""

import sys
from pathlib import Path

from shimmy_acad import ribbon, server

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))


def test_every_tool_has_exactly_one_ribbon_entry():
    names = [e[0] for e in ribbon.ENTRIES]
    assert len(names) == len(set(names)), "a tool is on the ribbon twice"
    assert set(names) == set(server.TOOL_DOCS), "the ribbon and the server disagree about tool names"


def test_every_entry_has_a_tab_and_panel():
    for tool, tab, panel, _, _ in ribbon.ENTRIES:
        assert tab and panel, tool


def test_a_command_name_finds_its_tools():
    found = [m["tool"] for m in ribbon.find("FILLET", server.TOOL_DOCS, 5)]
    assert {"acad_fillet_lines", "acad_fillet_line_arc"} <= set(found)


def test_a_drafters_words_find_the_tool():
    assert ribbon.find("round a corner", server.TOOL_DOCS, 3)[0]["tool"].startswith("acad_fillet")
    assert ribbon.find("revision cloud", server.TOOL_DOCS, 3)[0]["tool"] == "acad_convert_revision_cloud"
    assert ribbon.find("pdf of the sheet", server.TOOL_DOCS, 3)[0]["tool"] in {
        "acad_export_sheet_pdf", "acad_plot_pdf"}


def test_stop_words_alone_find_nothing():
    assert ribbon.find("how do I do this", server.TOOL_DOCS) == []


def test_a_missing_capability_finds_nothing_rather_than_guessing():
    assert ribbon.find("undo", server.TOOL_DOCS) == []


def test_empty_query_finds_nothing():
    assert ribbon.find("   ", server.TOOL_DOCS) == []


def test_find_tool_reports_groups_and_loading(monkeypatch):
    monkeypatch.setenv("SHIMMY_TOOL_GROUPS", "core")
    out = server.acad_find_tool("round a corner")
    assert out["matches"] and all("loaded" in m and "group" in m for m in out["matches"])
    assert any(not m["loaded"] for m in out["matches"])
    assert "SHIMMY_TOOL_GROUPS" in out["note"]


def test_find_tool_needs_a_query():
    try:
        server.acad_find_tool("  ")
    except RuntimeError as exc:
        assert "round a corner" in str(exc)
    else:
        raise AssertionError("expected an error for an empty query")


def test_the_published_catalogue_is_current():
    import build_ribbon  # noqa: E402

    assert (Path(__file__).resolve().parent.parent / "docs" / "ribbon.json").read_text(encoding="utf-8") == build_ribbon.build()
