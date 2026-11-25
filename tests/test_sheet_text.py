"""Sheet text on a layout's paper space (v0.2 extra). No AutoCAD needed: input checks and wire format only."""

import pytest

from shimmy_acad import policy, server


@pytest.fixture
def calls(monkeypatch):
    sent = []

    def fake(method, params=None):
        sent.append((method, params))
        return {"ok": True}

    monkeypatch.setattr(server._bridge, "call", fake)
    return sent


def test_layout_name_rules():
    assert policy.validate_layout_name("SHIMMY_SHEET") == "SHIMMY_SHEET"
    with pytest.raises(policy.PolicyError):
        policy.validate_layout_name("bad:name")
    with pytest.raises(policy.PolicyError):
        policy.validate_layout_name("   ")


def test_sheet_items_need_text_point_and_size():
    with pytest.raises(policy.PolicyError):
        policy.validate_sheet_items([{"text": "x"}])
    with pytest.raises(policy.PolicyError):
        policy.validate_sheet_items([])


def test_sheet_items_height_bounds():
    with pytest.raises(policy.PolicyError):
        policy.validate_sheet_items([{"text": "x", "point": [1, 1], "height_in": 99}])


def test_sheet_items_max_count():
    item = {"text": "x", "point": [1, 1]}
    with pytest.raises(policy.PolicyError):
        policy.validate_sheet_items([item] * 51)


def test_add_sheet_text_sends_clean_items(calls):
    server.acad_add_sheet_text(layout="SHIMMY_SHEET",
                               items=[{"text": "Hello", "point": [1, 2], "height_in": 0.5}])
    method, params = calls[-1]
    assert method == "add_sheet_text"
    assert params == {"layout": "SHIMMY_SHEET", "items": [{"text": "Hello", "point": [1.0, 2.0], "height_in": 0.5}]}


def test_add_sheet_text_refuses_bad_layout_name_before_bridge(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(policy.PolicyError):
        server.acad_add_sheet_text(layout="bad<name", items=[{"text": "x", "point": [1, 1]}])


def test_title_block_places_title_date_and_log(calls):
    server.acad_add_title_block(layout="SHIMMY_SHEET", title="Map check", date="2026-11-24",
                                version_log=["V1.09 added title block", "V1.08 plot fix"])
    method, params = calls[-1]
    assert method == "add_sheet_text"
    texts = [i["text"] for i in params["items"]]
    assert texts[0] == "Map check"
    assert "Date: 2026-11-24" in texts
    assert "VERSION LOG" in texts
    assert "V1.08 plot fix" in texts


def test_title_block_default_date_is_today(calls):
    server.acad_add_title_block(layout="SHIMMY_SHEET", title="T")
    texts = [i["text"] for i in calls[-1][1]["items"]]
    assert any(t.startswith("Date: 20") for t in texts)


def test_title_block_log_limit(calls):
    with pytest.raises(policy.PolicyError):
        server.acad_add_title_block(layout="SHIMMY_SHEET", title="T", version_log=["x"] * 21)


def test_sheet_tools_registered():
    names = server.registered_tool_names()
    assert {"acad_add_sheet_text", "acad_add_title_block"} <= names


def test_sheet_outline_sends_geometry(calls):
    server.acad_add_sheet_outline(name="SHEET_A", x_in=0, y_in=0)
    method, params = calls[-1]
    assert method == "add_sheet_outline"
    assert params == {"name": "SHEET_A", "x_in": 0.0, "y_in": 0.0, "width_in": 36.0, "height_in": 24.0}


def test_sheet_outline_sizes_checked(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(policy.PolicyError):
        server.acad_add_sheet_outline(name="A", x_in=0, y_in=0, width_in=0)


def test_sheet_outline_registered():
    assert "acad_add_sheet_outline" in server.registered_tool_names()


def test_build_sheet_draws_frame_then_viewport(monkeypatch):
    sent = []

    def fake(method, params=None):
        sent.append((method, params))
        if method == "build_sheet":
            return {"main_area": [0.75, 0.75, 29.5, 23.25], "notes_count": 2}
        return {"ok": True}

    monkeypatch.setattr(server._bridge, "call", fake)
    out = server.acad_build_sheet(layout="SHIMMY_SHEET", title="Plan", notes=["Field verify", "Scale 1/4"])
    assert [m for m, _ in sent] == ["build_sheet", "add_viewport"]
    vp = sent[1][1]
    assert vp["center_in"] == [(0.75 + 29.5) / 2, (0.75 + 23.25) / 2]
    assert vp["width_in"] == 29.5 - 0.75 and vp["height_in"] == 23.25 - 0.75
    assert vp["scale_factor"] == 48.0
    assert out["notes"] == 2


def test_build_sheet_refuses_too_many_notes(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)
    with pytest.raises(policy.PolicyError):
        server.acad_build_sheet(layout="SHIMMY_SHEET", title="T", notes=["n"] * 31)


def test_sheet_tools_registered_again():
    names = server.registered_tool_names()
    assert {"acad_build_sheet", "acad_layout_info"} <= names


def test_polyline_width_sent(calls):
    server.acad_add_polyline([[0, 0], [1, 1]], width_in=0.2)
    assert calls[-1] == ("add_polyline", {"vertices": [[0.0, 0.0], [1.0, 1.0]], "closed": False, "width_in": 0.2})


def test_polyline_width_bounds(calls):
    with pytest.raises(policy.PolicyError):
        server.acad_add_polyline([[0, 0], [1, 1]], width_in=-1)


def test_spline_needs_three_points(calls):
    with pytest.raises(policy.PolicyError):
        server.acad_add_spline([[0, 0], [1, 1]])


def test_spline_sent(calls):
    server.acad_add_spline([[0, 0], [1, 2], [3, 1]], layer="DEMO_LIGHT")
    method, params = calls[-1]
    assert method == "add_spline"
    assert params["points"] == [[0.0, 0.0], [1.0, 2.0], [3.0, 1.0]]


def test_load_linetype_sent(calls):
    server.acad_load_linetype("DASHED")
    assert calls[-1] == ("load_linetype", {"name": "DASHED"})


def test_capability_demo_registered():
    names = server.registered_tool_names()
    assert {"acad_add_spline", "acad_load_linetype", "acad_build_capability_demo"} <= names


def test_make_guide_tool_registered():
    assert "acad_make_guide" in server.registered_tool_names()
    assert server.TOOL_DOCS["acad_make_guide"].strip()


def test_guide_label_checked(tmp_path):
    from shimmy_acad import guide
    with pytest.raises(ValueError):
        guide.write_guide("bad", [], tmp_path)


def test_guide_writes_once_per_label(tmp_path):
    from shimmy_acad import guide
    rows = [(n, d) for n, d in server.TOOL_DOCS.items()]
    out = guide.write_guide("V9.01", rows, tmp_path)
    assert out.name == "MCP_Guide_V9.01.pdf" and out.stat().st_size > 1000
    with pytest.raises(FileExistsError):
        guide.write_guide("V9.01", rows, tmp_path)


def test_circle_sent(calls):
    server.acad_add_circle(center=[1, 2], radius=3)
    assert calls[-1] == ("add_circle", {"center": [1.0, 2.0], "radius": 3.0})


def test_circle_radius_must_be_positive(calls):
    with pytest.raises(policy.PolicyError):
        server.acad_add_circle(center=[0, 0], radius=0)


def test_polyarc_sent(calls):
    server.acad_add_polyarc(center=[0, 0], radius=2, start_deg=0, end_deg=90)
    assert calls[-1] == ("add_polyarc", {"center": [0.0, 0.0], "radius": 2.0, "start_deg": 0.0, "end_deg": 90.0})


def test_offset_sent_and_zero_rejected(calls):
    server.acad_offset(handle="27A", distance=-0.5)
    assert calls[-1] == ("offset_entity", {"handle": "27A", "distance": -0.5})


def test_new_shape_tools_registered():
    assert {"acad_add_circle", "acad_add_polyarc", "acad_offset"} <= server.registered_tool_names()
