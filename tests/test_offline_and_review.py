"""Tool groups, review depth, and an offline run of real tool calls through the bridge socket.

The offline run uses the FakePlugin from test_bridge_and_tools.py: a loopback socket that answers with canned
replies. It proves the server side (argument checks, the socket protocol, the review field) without AutoCAD. It does
not prove that AutoCAD draws anything; that needs a live run.
"""

import pytest

from shimmy_acad import review_depth, server, tool_groups
from shimmy_acad.bridge_client import BridgeClient
from test_bridge_and_tools import FakePlugin, write_info


# ---------- tool groups ----------

def test_every_tool_is_in_a_named_group():
    # If this fails, a tool was added without a group. It still loads (as "other"), but the table should say where.
    missing = sorted(n for n in server.TOOL_DOCS if tool_groups.group_of(n) == "other")
    assert missing == []


def test_no_tool_is_in_two_groups():
    seen = {}
    for group, names in tool_groups.GROUPS.items():
        for name in names:
            assert name not in seen, f"{name} is in {seen[name]} and {group}"
            seen[name] = group


def test_default_loads_everything_except_the_untested_stubs(monkeypatch):
    monkeypatch.delenv(tool_groups.ENV, raising=False)
    assert all(tool_groups.enabled(n) for n in server.TOOL_DOCS if tool_groups.group_of(n) != "stubs")
    assert not any(tool_groups.enabled(n) for n in server.TOOL_DOCS if tool_groups.group_of(n) == "stubs")


def test_a_named_group_loads_only_itself_and_core(monkeypatch):
    monkeypatch.setenv(tool_groups.ENV, "edit")
    assert tool_groups.enabled("acad_transform")
    assert tool_groups.enabled("acad_ping")  # core is always on
    assert not tool_groups.enabled("acad_add_table")
    assert not tool_groups.enabled("acad_build_mcp_guide")


def test_an_unknown_group_is_an_error(monkeypatch):
    monkeypatch.setenv(tool_groups.ENV, "edit,drafting")
    with pytest.raises(ValueError, match="drafting"):
        tool_groups.requested()


# ---------- review depth ----------

def test_off_adds_nothing():
    assert review_depth.assess("acad_add_line", {"created": 0}, "off") is None


def test_quick_stays_silent_when_all_is_well():
    assert review_depth.assess("acad_add_polyline", {"handle": "1A"}, "quick") is None


def test_quick_flags_a_zero_change_and_warnings():
    v = review_depth.assess("acad_transform", {"erased": 0, "warnings": ["entity locked"]}, "quick")
    assert v["depth"] == "quick"
    assert any("no change" in f for f in v["flags"])
    assert any("warning" in f for f in v["flags"])
    assert v["confidence"] == round(1.0 - 0.3 - 0.5, 2)


def test_a_write_with_no_handle_is_flagged():
    v = review_depth.assess("acad_add_text", {"ok": True}, "quick")
    assert v and "cannot be checked" in v["flags"][0]


def test_standard_flags_empty_queries_and_bad_handles():
    assert review_depth.assess("acad_list_layers", {"layers": []}, "quick") is None
    v = review_depth.assess("acad_list_layers", {"layers": []}, "standard")
    assert v and "empty" in v["flags"][0]
    v2 = review_depth.assess("acad_add_line", {"handle": "not a handle!"}, "standard")
    assert v2 and "does not look like" in v2["flags"][0]


def test_deep_always_reports_and_asks_for_a_read_back():
    v = review_depth.assess("acad_add_line", {"handle": "2A"}, "deep")
    assert v is not None
    assert any("not read back" in f for f in v["flags"])
    assert v["confidence"] == round(1.0 - 0.2, 2)


def test_a_verified_write_clears_the_read_back_flag():
    v = review_depth.assess("acad_add_line", {"handle": "2A", "verified": True}, "deep")
    assert v["flags"] == []
    assert v["confidence"] == 1.0


def test_deep_flags_a_number_that_looks_wrong():
    v = review_depth.assess("acad_get_geometry", {"lines": [{"x": float("inf")}]}, "deep")
    assert any("looks wrong" in f for f in v["flags"])


def test_the_confidence_note_says_it_is_not_a_probability():
    v = review_depth.assess("acad_add_line", {"handle": "2A"}, "deep")
    assert "Not a probability" in v["note"]


def test_the_saved_depth_round_trips(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv(review_depth.ENV, raising=False)
    assert review_depth.current_depth() == "quick"
    review_depth.set_depth("standard")
    assert review_depth.current_depth() == "standard"
    with pytest.raises(ValueError):
        review_depth.set_depth("maximum")


def test_the_environment_variable_wins_over_the_saved_depth(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    review_depth.set_depth("standard")
    monkeypatch.setenv(review_depth.ENV, "deep")
    assert review_depth.current_depth() == "deep"


# ---------- offline run through the socket ----------

@pytest.fixture
def bridge(tmp_path, monkeypatch):
    replies = {}

    def handler(method, params):
        return replies.get(method, {"handle": "1A"})

    fake = FakePlugin(handler=handler)
    info = write_info(tmp_path / "bridge.json", fake.port, fake.token)
    monkeypatch.setattr(server, "_bridge", BridgeClient(info_path=info))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv(review_depth.ENV, raising=False)
    yield replies
    fake.close()


def test_a_write_reaches_the_plugin_and_comes_back_clean(bridge):
    result = server.acad_add_polyline([[0, 0], [10, 0], [10, 10]], closed=True, layer="NOTES")
    assert result == {"handle": "1A"}  # quick depth: no review field for a clean result


def test_a_query_with_nothing_in_it_gets_a_review_at_standard(bridge, monkeypatch):
    bridge["list_layers"] = {"layers": []}
    monkeypatch.setenv(review_depth.ENV, "standard")
    result = server.acad_list_layers()
    assert result["review"]["flags"] and "empty" in result["review"]["flags"][0]


def test_review_depth_tool_sets_and_reports(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.delenv(review_depth.ENV, raising=False)
    assert server.acad_review_depth()["depth"] == "quick"
    assert server.acad_review_depth("deep")["depth"] == "deep"
    with pytest.raises(RuntimeError):
        server.acad_review_depth("loud")
