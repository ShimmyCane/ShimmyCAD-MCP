"""acad_create_block, acad_add_table, acad_add_array, acad_attach_xref:
input checks and wire format. No AutoCAD needed."""

from pathlib import Path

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


@pytest.fixture
def no_bridge(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called")
    monkeypatch.setattr(server._bridge, "call", boom)


def test_create_block_sent(calls):
    server.acad_create_block(name="DOOR_A", handles=["1A", "1B"], base_point=[1, 2])
    method, params = calls[-1]
    assert method == "create_block"
    assert params["name"] == "DOOR_A"
    assert params["handles"] == ["1A", "1B"]
    assert params["base_point"] == [1.0, 2.0]
    assert params["erase_originals"] is False
    assert "insert" not in params


def test_create_block_erase_needs_confirm(no_bridge):
    with pytest.raises(RuntimeError):
        server.acad_create_block(name="DOOR_A", handles=["1A"], base_point=[0, 0], erase_originals=True)


def test_create_block_erase_with_confirm(calls):
    server.acad_create_block(name="DOOR_A", handles=["1A"], base_point=[0, 0], erase_originals=True, confirm=True)
    assert calls[-1][1]["erase_originals"] is True


def test_create_block_refuses_no_handles(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_create_block(name="DOOR_A", handles=[], base_point=[0, 0])


def test_create_block_refuses_bad_handle(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_create_block(name="DOOR_A", handles=["not hex!"], base_point=[0, 0])


def test_add_table_sent(calls):
    server.acad_add_table(point=[0, 0], rows=2, cols=2, values=[["ITEM", "QTY"], ["BLOCK A", 4]])
    method, params = calls[-1]
    assert method == "add_table"
    assert params["rows"] == 2 and params["cols"] == 2
    assert params["values"] == [["ITEM", "QTY"], ["BLOCK A", "4"]]


def test_add_table_refuses_too_big(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_add_table(point=[0, 0], rows=60, cols=2)


def test_add_array_makes_copies_except_original(calls):
    out = server.acad_add_array(handle="2A", rows=2, cols=3, dx=1.5, dy=1.0)
    assert out["count"] == 5
    sent = [params for method, params in calls if method == "transform_entity"]
    assert len(sent) == 5
    assert {"handle": "2A", "op": "copy", "dx": 0.0, "dy": 1.0} in sent
    assert {"handle": "2A", "op": "copy", "dx": 3.0, "dy": 1.0} in sent
    assert all(p["op"] == "copy" for p in sent)


def test_add_array_refuses_too_many(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_add_array(handle="2A", rows=30, cols=30, dx=1, dy=1)


def test_attach_xref_outside_project_needs_confirm(tmp_path, no_bridge):
    outside = tmp_path / "other.dwg"
    outside.write_bytes(b"x")
    with pytest.raises(RuntimeError):
        server.acad_attach_xref(path=str(outside), point=[0, 0])


def test_attach_xref_needs_dwg(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_attach_xref(path="drawing.png", point=[0, 0])


def test_attach_xref_inside_project_sent(calls):
    inside = Path(server.__file__).resolve().parents[2] / "tests" / "fixture_block.dwg"
    server.acad_attach_xref(path=str(inside), point=[1, 1], name="XREF_A")
    method, params = calls[-1]
    assert method == "attach_xref"
    assert params["name"] == "XREF_A"


@pytest.fixture
def copy_calls(monkeypatch):
    """Like the plugin: a copy returns the new entity's handle."""
    sent = []
    counter = {"n": 0}

    def fake(method, params=None):
        sent.append((method, params))
        if method == "transform_entity" and params.get("op") == "copy":
            counter["n"] += 1
            return {"handle": f"C{counter['n']}"}
        return {"ok": True}

    monkeypatch.setattr(server._bridge, "call", fake)
    return sent


def test_polar_array_copies_then_rotates(copy_calls):
    calls = copy_calls
    out = server.acad_polar_array(handle="3A", center=[10, 10], count=4)
    assert out["count"] == 4
    rotations = [p for m, p in calls if m == "transform_entity" and p.get("op") == "rotate"]
    assert [r["angle_deg"] for r in rotations] == [90.0, 180.0, 270.0]
    assert all(r["base"] == [10.0, 10.0] for r in rotations)


def test_polar_array_partial_arc_spreads_over_total(copy_calls):
    calls = copy_calls
    server.acad_polar_array(handle="3A", center=[0, 0], count=3, total_angle_deg=90)
    rotations = [p for m, p in calls if m == "transform_entity" and p.get("op") == "rotate"]
    assert [r["angle_deg"] for r in rotations] == [45.0, 90.0]


def test_polar_array_refuses_too_many(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_polar_array(handle="3A", center=[0, 0], count=500)


def test_match_properties_sent(calls):
    server.acad_match_properties(source_handle="4A", target_handles=["4B", "4C"])
    assert calls[-1] == ("match_properties", {"source_handle": "4A", "targets": ["4B", "4C"]})


def test_match_properties_needs_targets(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_match_properties(source_handle="4A", target_handles=[])


def test_set_layer_plot_sent(calls):
    server.acad_set_layer_plot(layer="G-AI-NOTE-BAD", plottable=False)
    assert calls[-1] == ("set_layer_plot", {"layer": "G-AI-NOTE-BAD", "plottable": False})


def test_bind_xref_needs_confirm(no_bridge):
    with pytest.raises(RuntimeError):
        server.acad_bind_xref(name="GUIDE_XREF_SAMPLE")


def test_bind_xref_sent_with_confirm(calls):
    server.acad_bind_xref(name="GUIDE_XREF_SAMPLE", confirm=True)
    assert calls[-1] == ("bind_xref", {"name": "GUIDE_XREF_SAMPLE", "insert": False})


def test_fillet_sent(calls):
    server.acad_fillet_lines(handle1="5A", handle2="5B", radius=0.8)
    assert calls[-1] == ("fillet_lines", {"handle1": "5A", "handle2": "5B", "radius": 0.8})


def test_fillet_refuses_zero_radius(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_fillet_lines(handle1="5A", handle2="5B", radius=0)


def test_trim_sent(calls):
    server.acad_trim_line(handle="6A", cutting_handle="6B", keep_point=[1, 1])
    assert calls[-1] == ("trim_line", {"handle": "6A", "cutting_handle": "6B", "keep_point": [1.0, 1.0]})


def test_associative_hatch_sent(calls):
    server.acad_add_associative_hatch(boundary_handle="7A", pattern="ANSI31", scale=2)
    method, params = calls[-1]
    assert method == "add_associative_hatch"
    assert params["pattern"] == "ANSI31" and params["scale"] == 2.0


def test_attach_image_refuses_non_image(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_attach_image(path="drawing.dwg", point=[0, 0], width_in=3)


def test_attach_image_outside_project_needs_confirm(tmp_path, no_bridge):
    outside = tmp_path / "photo.png"
    outside.write_bytes(b"x")
    with pytest.raises(RuntimeError):
        server.acad_attach_image(path=str(outside), point=[0, 0], width_in=3)


def test_attach_pdf_refuses_non_pdf(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_attach_pdf(path="sheet.png", point=[0, 0], width_in=3)


def test_attach_pdf_outside_project_needs_confirm(tmp_path, no_bridge):
    outside = tmp_path / "plan.pdf"
    outside.write_bytes(b"%PDF-1.4")
    with pytest.raises(RuntimeError):
        server.acad_attach_pdf(path=str(outside), point=[0, 0], width_in=3)


def test_attach_pdf_inside_project_sent(calls):
    inside = Path(server.__file__).resolve().parents[2] / "tests" / "fixture.pdf"
    server.acad_attach_pdf(path=str(inside), point=[1, 1], width_in=4)
    assert calls[-1][0] == "attach_pdf"


def test_polyline_fillet_sent(calls):
    server.acad_fillet_polyline_corner(handle="8A", vertex_index=2, radius=0.5)
    assert calls[-1] == ("fillet_polyline_corner", {"handle": "8A", "vertex_index": 2, "radius": 0.5})


def test_polyline_fillet_refuses_negative_index(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_fillet_polyline_corner(handle="8A", vertex_index=-1, radius=0.5)


def test_radial_and_diameter_sent(calls):
    server.acad_add_radial_dimension(handle="9A", leader_in=1.5)
    assert calls[-1] == ("add_radial_dimension", {"handle": "9A", "leader_in": 1.5})
    server.acad_add_diameter_dimension(handle="9B")
    assert calls[-1] == ("add_diameter_dimension", {"handle": "9B", "leader_in": 1.0})


def test_rotated_dimension_sent(calls):
    server.acad_add_rotated_dimension(p1=[0, 0], p2=[3, 4], dim_point=[1, 6], angle_deg=30)
    method, params = calls[-1]
    assert method == "add_rotated_dimension" and params["angle_deg"] == 30.0


def test_extend_break_chamfer_sent(calls):
    server.acad_extend_line(handle="9C", boundary_handle="9D")
    assert calls[-1] == ("extend_line", {"handle": "9C", "boundary_handle": "9D"})
    server.acad_break_line(handle="9E", point1=[1, 0], point2=[2, 0])
    assert calls[-1][0] == "break_line"
    server.acad_chamfer_lines(handle1="9F", handle2="A0", distance1=0.5, distance2=0.5)
    assert calls[-1] == ("chamfer_lines", {"handle1": "9F", "handle2": "A0", "distance1": 0.5, "distance2": 0.5})


def test_detach_needs_confirm(no_bridge):
    with pytest.raises(RuntimeError):
        server.acad_detach_xref(name="GUIDE_XREF_SAMPLE")


def test_reload_sent(calls):
    server.acad_reload_xref(name="GUIDE_XREF_SAMPLE")
    assert calls[-1] == ("reload_xref", {"name": "GUIDE_XREF_SAMPLE"})


def test_trim_arc_sent(calls):
    server.acad_trim_arc(handle="AA", cutting_handle="AB", keep_point=[1, 1])
    assert calls[-1] == ("trim_arc", {"handle": "AA", "cutting_handle": "AB", "keep_point": [1.0, 1.0]})


def test_redefine_block_needs_confirm(no_bridge):
    with pytest.raises(RuntimeError):
        server.acad_redefine_block(name="TEST_TRI", handles=["1A"], base_point=[0, 0])


def test_redefine_block_sent_with_confirm(calls):
    server.acad_redefine_block(name="TEST_TRI", handles=["1A"], base_point=[0, 0], confirm=True)
    assert calls[-1][0] == "redefine_block"


def test_hatch_islands_sent(calls):
    server.acad_add_associative_hatch(boundary_handle="7A", island_handles=["7B"])
    assert calls[-1][1]["island_handles"] == ["7B"]


def test_send_command_off_by_default(monkeypatch, no_bridge):
    monkeypatch.delenv("SHIMMY_ALLOW_SENDCOMMAND", raising=False)
    with pytest.raises(RuntimeError):
        server.acad_send_command(command="_ZOOM _E", confirm=True)


def test_send_command_needs_flag_and_confirm(monkeypatch, calls):
    monkeypatch.setenv("SHIMMY_ALLOW_SENDCOMMAND", "1")
    with pytest.raises(RuntimeError):
        server.acad_send_command(command="_ZOOM _E")
    server.acad_send_command(command="_ZOOM _E", confirm=True)
    assert calls[-1] == ("send_command", {"command": "_ZOOM _E"})


def test_add_arc_sent(calls):
    server.acad_add_arc(center=[1, 2], radius=3, start_deg=0, end_deg=90)
    method, params = calls[-1]
    assert method == "add_arc" and params["radius"] == 3.0 and params["end_deg"] == 90.0


def test_entity_extents_sent(calls):
    server.acad_entity_extents(handle="B1")
    assert calls[-1] == ("entity_extents", {"handle": "B1"})


def test_evaluate_hatch_sent(calls):
    server.acad_evaluate_hatch(handle="C1")
    assert calls[-1] == ("evaluate_hatch", {"handle": "C1"})


def test_dimension_text_sent(calls):
    server.acad_set_dimension_text(handle="D1", text="4 TYP")
    assert calls[-1] == ("set_dimension_text", {"handle": "D1", "text": "4 TYP"})


def test_trim_circle_sent(calls):
    server.acad_trim_circle(handle="E1", cutting_handle="E2", keep_point=[1, 1])
    assert calls[-1] == ("trim_circle", {"handle": "E1", "cutting_handle": "E2", "keep_point": [1.0, 1.0]})


def test_refresh_hatch_sent(calls):
    server.acad_refresh_hatch(handle="F1")
    assert calls[-1] == ("refresh_hatch", {"handle": "F1"})


def test_fillets_sent(calls):
    server.acad_fillet_line_arc(line_handle="F2", arc_handle="F3", radius=0.5, keep_point=[1, 1])
    assert calls[-1][0] == "fillet_line_arc"
    server.acad_fillet_arc_arc(arc1_handle="F4", arc2_handle="F5", radius=0.5, keep_point=[1, 1])
    assert calls[-1][0] == "fillet_arc_arc"


def test_fillet_refuses_zero_radius(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_fillet_arc_arc(arc1_handle="F4", arc2_handle="F5", radius=0, keep_point=[1, 1])


def test_round13_tools_registered():
    assert {"acad_refresh_hatch", "acad_fillet_line_arc", "acad_fillet_arc_arc"} <= server.registered_tool_names()


def test_list_images_and_activate_sent(calls):
    server.acad_list_images()
    assert calls[-1] == ("list_images", None)
    server.acad_activate_drawing(name="Drawing14.dwg")
    assert calls[-1] == ("activate_drawing", {"name": "Drawing14.dwg"})


def test_list_open_drawings_sent(calls):
    server.acad_list_open_drawings()
    assert calls[-1] == ("list_open_drawings", None)


def test_image_and_more_entity_types_accepted(calls):
    server.acad_list_entities(entity_type="image")
    assert calls[-1][1]["type"] == "image"


def test_quick_select_sent(calls):
    server.acad_quick_select(mode="window", corner1=[0, 0], corner2=[10, 10], type="line")
    method, params = calls[-1]
    assert method == "quick_select" and params["mode"] == "window" and params["type"] == "line"


def test_quick_select_refuses_window_without_corners(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_quick_select(mode="window")


def test_query_and_property_select_sent(calls):
    server.acad_query_properties(handle="A1")
    assert calls[-1] == ("query_properties", {"handle": "A1"})
    server.acad_select_by_properties(layer="G-GUIDE-DRAW-GREEN", type="line")
    method, params = calls[-1]
    assert method == "select_by_properties" and params["layer"] == "G-GUIDE-DRAW-GREEN" and params["type"] == "line"


def test_deselect_sent_and_needs_a_property(calls, no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_deselect(handles=["A1"])


def test_set_transparency_sent(calls):
    server.acad_set_transparency(handle="5A", percent=40)
    assert calls[-1] == ("set_transparency", {"handle": "5A", "percent": 40.0})


def test_set_transparency_range(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_set_transparency(handle="5A", percent=95)


def test_convert_revision_cloud_sent(calls):
    server.acad_convert_revision_cloud(handle="6A", arc_length_in=0.75, bulge=0.5)
    method, params = calls[-1]
    assert method == "convert_revision_cloud"
    assert params == {"handle": "6A", "arc_length_in": 0.75, "bulge": 0.5, "erase_source": False}


def test_convert_revision_cloud_erase_needs_confirm(no_bridge):
    with pytest.raises(RuntimeError):
        server.acad_convert_revision_cloud(handle="6A", erase_source=True)


def test_convert_revision_cloud_rejects_bad_arc(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_convert_revision_cloud(handle="6A", arc_length_in=0)


def test_round17b_tools_registered():
    assert {"acad_set_transparency", "acad_convert_revision_cloud"} <= server.registered_tool_names()


def test_round17_tools_registered():
    assert {"acad_list_images", "acad_activate_drawing", "acad_list_open_drawings"} <= server.registered_tool_names()


def test_round12_tools_registered():
    assert {"acad_set_dimension_text", "acad_trim_circle"} <= server.registered_tool_names()


def test_round10_tools_registered():
    assert {"acad_add_arc", "acad_entity_extents", "acad_evaluate_hatch"} <= server.registered_tool_names()


def test_round9_tools_registered():
    names = {"acad_add_radial_dimension", "acad_add_diameter_dimension", "acad_add_rotated_dimension",
             "acad_extend_line", "acad_break_line", "acad_chamfer_lines", "acad_detach_xref", "acad_reload_xref"}
    assert names <= server.registered_tool_names()


def test_round6_tools_registered():
    assert {"acad_fillet_lines", "acad_trim_line", "acad_add_associative_hatch", "acad_attach_image"} <= server.registered_tool_names()


def test_build2_tools_registered():
    assert {"acad_polar_array", "acad_match_properties", "acad_set_layer_plot", "acad_bind_xref"} <= server.registered_tool_names()


def test_build_tools_registered():
    assert {"acad_create_block", "acad_add_table", "acad_add_array", "acad_attach_xref"} <= server.registered_tool_names()
    assert "acad_undo" not in server.registered_tool_names()
    assert "acad_zoom_extents" not in server.registered_tool_names()
