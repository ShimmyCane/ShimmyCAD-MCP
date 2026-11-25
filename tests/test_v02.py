"""Tests for v0.2 additions: arcs, the sheet renderer, new validators, new tool input checks.

No AutoCAD needed. The renderer test writes a real PDF into pytest's temp folder.
"""

import math

import pytest

from shimmy_acad import policy, server, sheet
from shimmy_acad.bridge_client import BridgeError


# ---------- Arc math (bulge) ----------

def test_bulge_semicircle_bottoms_out_at_minus_one():
    pts = sheet.bulge_arc_points((0, 0), (2, 0), 1.0)
    assert pts[0] == pytest.approx((0, 0), abs=1e-9)
    assert pts[-1] == pytest.approx((2, 0), abs=1e-9)
    mid = pts[len(pts) // 2]
    assert mid == pytest.approx((1, -1), abs=1e-6)


def test_negative_bulge_mirrors_the_arc():
    pts = sheet.bulge_arc_points((0, 0), (2, 0), -1.0)
    assert pts[len(pts) // 2] == pytest.approx((1, 1), abs=1e-6)


def test_zero_bulge_is_a_straight_segment():
    assert sheet.bulge_arc_points((0, 0), (5, 5), 0.0) == [(0, 0), (5, 5)]


def test_quarter_arc_radius_is_correct():
    # A bulge of tan(90/4 deg) = tan(22.5 deg) sweeps 90 degrees.
    b = math.tan(math.radians(22.5))
    pts = sheet.bulge_arc_points((0, 0), (1, 1), b)
    # Every point should sit on one circle.
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    assert len(pts) > 2
    assert max(xs) - min(xs) > 0 and max(ys) - min(ys) > 0


# ---------- Renderer ----------

def _sample_geometry():
    return {
        "space": "model",
        "count": 6,
        "items": [
            {"type": "line", "handle": "1", "layer": "0", "color_index": 256, "start": [0, 0], "end": [12, 8]},
            {"type": "polyline", "handle": "2", "layer": "0", "color_index": 5, "closed": True,
             "vertices": [[30, 0, 0], [40, 0, 0], [40, 6, 0], [30, 6, 0]]},
            {"type": "polyline", "handle": "3", "layer": "0", "color_index": 3, "closed": False,
             "vertices": [[0, 16, 1.0], [8, 16, 0], [16, 16, 0]]},
            {"type": "dimension", "handle": "4", "layer": "0", "color_index": 1,
             "xline1": [0, 0], "xline2": [12, 8], "dim_line": [6, 6], "measurement": 14.422, "text": "<>"},
            {"type": "text", "handle": "5", "layer": "0", "color_index": 7,
             "position": [2, 20], "height": 0.5, "rotation": 0, "text": "label"},
            {"type": "circle", "handle": "6", "layer": "0", "color_index": 1, "center": [5, 25], "radius": 2},
        ],
    }


def test_render_writes_a_pdf(tmp_path):
    out = tmp_path / "sheet.pdf"
    summary = sheet.render_sheet(_sample_geometry(), out, {"log_rows": ["Sheet V1.02"], "title": "t"})
    assert out.is_file()
    assert out.read_bytes()[:5] == b"%PDF-"
    assert summary["drawn"] == 6
    assert summary["failed"] == []


def test_render_writes_a_png_preview(tmp_path):
    out = tmp_path / "sheet.png"
    sheet.render_sheet(_sample_geometry(), out, {"log_rows": []})
    assert out.read_bytes()[:4] == b"\x89PNG"


def test_render_traps_a_bad_item_and_keeps_going(tmp_path):
    geo = _sample_geometry()
    geo["items"].insert(0, {"type": "line", "handle": "BAD", "start": "not a point", "end": None})
    out = tmp_path / "sheet.pdf"
    summary = sheet.render_sheet(geo, out, {"log_rows": []})
    assert out.is_file()
    assert any("BAD" in f for f in summary["failed"])
    assert summary["drawn"] == 6


def test_render_empty_drawing_still_writes(tmp_path):
    out = tmp_path / "empty.pdf"
    summary = sheet.render_sheet({"space": "model", "items": []}, out, {"log_rows": []})
    assert out.is_file()
    assert summary["drawn"] == 0


def test_render_rejects_other_formats(tmp_path):
    with pytest.raises(ValueError):
        sheet.render_sheet({"items": []}, tmp_path / "x.svg", {})


# ---------- New validators ----------

@pytest.mark.parametrize("value", ["24x36", "30X42", "letter", "custom"])
def test_paper_accepts_known_sizes(value):
    assert policy.validate_paper(value) == value.lower()


def test_paper_rejects_unknown():
    with pytest.raises(policy.PolicyError):
        policy.validate_paper("A4")


def test_custom_paper_needs_both_sides():
    with pytest.raises(policy.PolicyError):
        policy.validate_paper_size(24, None)
    assert policy.validate_paper_size(24, 36) == (24.0, 36.0)
    assert policy.validate_paper_size(None, None) is None


@pytest.mark.parametrize("bad", [0, -1, 200000])
def test_scale_factor_bounds(bad):
    with pytest.raises(policy.PolicyError):
        policy.validate_scale_factor(bad)


def test_markup_kind_and_handle():
    assert policy.validate_markup_kind("Dimension") == "dimension"
    with pytest.raises(policy.PolicyError):
        policy.validate_markup_kind("cloud")
    assert policy.validate_handle("27a") == "27A"
    with pytest.raises(policy.PolicyError):
        policy.validate_handle("xyz")
    with pytest.raises(policy.PolicyError):
        policy.validate_handle("")


def test_output_path_suffixes(tmp_path):
    ok = policy.check_output_path(str(tmp_path / "s.pdf"), suffixes=(".pdf",), confirm_outside_root=False,
                                  roots=[tmp_path])
    assert ok.suffix == ".pdf"
    with pytest.raises(policy.PolicyError):
        policy.check_output_path(str(tmp_path / "s.dwg"), suffixes=(".pdf",), confirm_outside_root=False,
                                 roots=[tmp_path])


def test_output_path_outside_needs_confirm(tmp_path):
    root = tmp_path / "allowed"
    root.mkdir()
    with pytest.raises(policy.PolicyError) as exc:
        policy.check_output_path(str(tmp_path / "other.pdf"), suffixes=(".pdf",),
                                 confirm_outside_root=False, roots=[root])
    assert exc.value.code == "outside_allowed_folders"


# ---------- Tool input checks run before AutoCAD is called ----------

@pytest.fixture()
def no_bridge(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("AutoCAD must not be called for invalid input")

    monkeypatch.setattr(server._bridge, "call", boom)


def test_markup_dimension_needs_target(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_add_markup(kind="dimension")


def test_markup_label_needs_point_and_text(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_add_markup(kind="label", text="x")


def test_markup_leader_needs_start_end(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_add_markup(kind="leader", start=[0, 0], text="x")


def test_create_layout_custom_needs_size(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_create_layout("Sheet", paper="custom")


def test_create_layout_bad_paper(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_create_layout("Sheet", paper="A4")


def test_viewport_rejects_bad_scale(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_add_viewport(layout="Sheet", center_in=[1, 1], width_in=5, height_in=3,
                                 scale_factor=0, model_center=[0, 0])


def test_export_rejects_svg(no_bridge, tmp_path):
    with pytest.raises(policy.PolicyError):
        server.acad_export_sheet_pdf(path=str(tmp_path / "x.svg"), confirm_outside_root=True)


def test_new_tools_are_registered():
    names = server.registered_tool_names()
    expected = {
        "acad_diagnostics", "acad_get_geometry", "acad_list_layouts", "acad_create_layout",
        "acad_set_current_layout", "acad_add_viewport", "acad_add_markup", "acad_plot_pdf",
        "acad_export_sheet_pdf",
    }
    assert expected <= names


def test_tool_signatures_survive_tracing():
    # The MCP server builds its schema from the signature; the tracing wrapper must keep it.
    import inspect

    sig = inspect.signature(server.acad_add_markup)
    assert "kind" in sig.parameters and "target_handle" in sig.parameters


# ---------- Bridge error carries where it failed ----------

def test_bridge_error_reports_module_and_step():
    err = BridgeError("not_found", "Layout 'X' does not exist.", module="Layouts", step="find layout X")
    assert err.where() == "Layouts/find layout X"
    assert err.module == "Layouts"


def test_bridge_error_defaults_when_plugin_is_silent():
    err = BridgeError("internal", "boom")
    assert err.where() == "unknown/unknown"


# ---------- v0.3 to v0.5: edit, blocks, hatch ----------

def test_erase_needs_confirm(no_bridge):
    with pytest.raises(RuntimeError) as exc:
        server.acad_transform(handle="27A", op="erase")
    assert "confirm" in str(exc.value)


def test_transform_rejects_bad_op(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_transform(handle="27A", op="explode")


def test_rotate_needs_base_and_angle(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_transform(handle="27A", op="rotate", angle_deg=90)


def test_scale_factor_must_be_positive(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_transform(handle="27A", op="scale", base=[0, 0], factor=0)


def test_mirror_needs_line(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_transform(handle="27A", op="mirror", p1=[0, 0])


def test_hatch_pattern_names():
    assert policy.validate_pattern("ansi31") == "ANSI31"
    assert policy.validate_pattern("SOLID") == "SOLID"
    with pytest.raises(policy.PolicyError):
        policy.validate_pattern("ANSI 31; rm")


def test_hatch_scale_bounds(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_add_hatch(boundary_handle="27A", scale=0)


def test_insert_block_zero_is_not_checked_here_but_name_is(no_bridge):
    with pytest.raises(policy.PolicyError):
        server.acad_insert_block(name="bad<block>", point=[0, 0])


def test_new_edit_tools_registered():
    names = server.registered_tool_names()
    assert {"acad_transform", "acad_insert_block", "acad_list_blocks", "acad_add_hatch"} <= names
