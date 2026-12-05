"""UNTESTED STUB TOOLS. Each wraps a plug-in handler that was written without AutoCAD to test against.

They live in the "stubs" tool group, which is not loaded unless asked for (SHIMMY_TOOL_GROUPS=stubs, or all,stubs).
The list of stubs, what each risks, and the live test cases are in stub_specs.py; docs/STUBS.md is generated from it.
Every tool here validates its input and keeps the same safety rules as the tested tools: destructive ones need
confirm=true, and anything that writes a file checks the path.
"""

from __future__ import annotations

from typing import Any

from . import policy
from .server import _call, _drop_none, tool

Point = list[float]


def _style(layer: str | None, color_index: int | None) -> dict[str, Any]:
    return _drop_none({
        "layer": policy.validate_layer_name(layer) if layer is not None else None,
        "color_index": policy.validate_color_index(color_index, allow_zero=True),
    })


def _pt(value: Point, name: str) -> list[float]:
    return policy.validate_point(value, name)


def _num(value: float, name: str, low: float = -1e7, high: float = 1e7) -> float:
    return policy.validate_number(value, name, low, high)


def _h(handle: str) -> str:
    return policy.validate_handle(handle)


def _hs(handles: list[str], low: int = 1, high: int = 5000) -> list[str]:
    if not isinstance(handles, list) or not low <= len(handles) <= high:
        raise policy.PolicyError("bad_request", f"Give {low} to {high} handles as a list.")
    return [policy.validate_handle(x) for x in handles]


def _confirm(confirm: bool, what: str) -> None:
    if not confirm:
        raise RuntimeError(f"{what} Ask the user, then retry with confirm=true.")


# ---------- draw ----------

@tool()
def acad_add_ellipse(center: Point, major_axis: Point, radius_ratio: float, layer: str | None = None,
                     color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Draw an ellipse. major_axis is the vector from the centre to the end of the major axis; radius_ratio
    is minor over major (above 0, at most 1)."""
    return _call("add_ellipse", {"center": _pt(center, "center"), "major_axis": _pt(major_axis, "major_axis"),
                                 "radius_ratio": _num(radius_ratio, "radius_ratio", 1e-6, 1.0), **_style(layer, color_index)})


@tool()
def acad_add_point(point: Point, layer: str | None = None, color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Place a point object."""
    return _call("add_point", {"point": _pt(point, "point"), **_style(layer, color_index)})


@tool()
def acad_add_xline(point: Point, direction: Point, layer: str | None = None, color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Draw an infinite construction line through point, along direction (a vector)."""
    return _call("add_xline", {"point": _pt(point, "point"), "direction": _pt(direction, "direction"), **_style(layer, color_index)})


@tool()
def acad_add_ray(point: Point, direction: Point, layer: str | None = None, color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Draw a ray from point along direction (a vector)."""
    return _call("add_ray", {"point": _pt(point, "point"), "direction": _pt(direction, "direction"), **_style(layer, color_index)})


@tool()
def acad_add_polygon(center: Point, sides: int, radius: float, inscribed: bool = True, rotation_deg: float = 0.0,
                     layer: str | None = None, color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Draw a regular polygon as a closed polyline. inscribed=true: radius reaches the corners; false:
    radius reaches the middle of each side."""
    return _call("add_polygon", {"center": _pt(center, "center"), "sides": int(_num(sides, "sides", 3, 1024)),
                                 "radius": _num(radius, "radius", 1e-6, 1e6), "inscribed": bool(inscribed),
                                 "rotation_deg": _num(rotation_deg, "rotation_deg", -3600, 3600), **_style(layer, color_index)})


@tool()
def acad_add_donut(center: Point, inner_diameter: float, outer_diameter: float, layer: str | None = None,
                   color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Draw a donut (ring), or a filled dot when inner_diameter is 0."""
    return _call("add_donut", {"center": _pt(center, "center"), "inner_diameter": _num(inner_diameter, "inner_diameter", 0, 1e6),
                               "outer_diameter": _num(outer_diameter, "outer_diameter", 1e-6, 1e6), **_style(layer, color_index)})


@tool()
def acad_add_wipeout(vertices: list[Point], layer: str | None = None, color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Draw a wipeout (a mask that hides what is under it) over the polygon given by vertices."""
    if not isinstance(vertices, list) or not 3 <= len(vertices) <= 1000:
        raise policy.PolicyError("bad_request", "vertices must be 3 to 1000 [x, y] points.")
    return _call("add_wipeout", {"vertices": [_pt(v, "vertex")[:2] for v in vertices], **_style(layer, color_index)})


@tool()
def acad_add_region(handles: list[str], layer: str | None = None, color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Make regions from closed curves (by handle). The source curves are kept."""
    return _call("add_region", {"handles": _hs(handles), **_style(layer, color_index)})


@tool()
def acad_add_solid2d(p1: Point, p2: Point, p3: Point, p4: Point | None = None, layer: str | None = None,
                     color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Draw a filled 2D solid from 3 or 4 points. Note AutoCAD's order: p1, p2, then p3 and p4 cross over."""
    return _call("add_solid2d", _drop_none({"p1": _pt(p1, "p1"), "p2": _pt(p2, "p2"), "p3": _pt(p3, "p3"),
                                            "p4": _pt(p4, "p4") if p4 is not None else None, **_style(layer, color_index)}))


@tool()
def acad_add_box(origin: Point, length: float, width: float, height: float, layer: str | None = None,
                 color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Make a 3D box solid centred on origin."""
    return _call("add_box", {"origin": _pt(origin, "origin"), "length": _num(length, "length", 1e-6, 1e6),
                             "width": _num(width, "width", 1e-6, 1e6), "height": _num(height, "height", 1e-6, 1e6),
                             **_style(layer, color_index)})


@tool()
def acad_add_cylinder(origin: Point, radius: float, height: float, layer: str | None = None,
                      color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Make a 3D cylinder solid. origin is the centre of the solid."""
    return _call("add_cylinder", {"origin": _pt(origin, "origin"), "radius": _num(radius, "radius", 1e-6, 1e6),
                                  "height": _num(height, "height", 1e-6, 1e6), **_style(layer, color_index)})


@tool()
def acad_add_sphere(origin: Point, radius: float, layer: str | None = None, color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Make a 3D sphere solid centred on origin."""
    return _call("add_sphere", {"origin": _pt(origin, "origin"), "radius": _num(radius, "radius", 1e-6, 1e6),
                                **_style(layer, color_index)})


@tool()
def acad_add_mleader(tip: Point, landing: Point, text: str, text_height: float = 0.125, layer: str | None = None,
                     color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Add a multileader: an arrow at tip, a leader line to landing, and text there."""
    if not isinstance(text, str) or not text.strip() or len(text) > 2000:
        raise policy.PolicyError("bad_request", "text must be 1 to 2000 characters.")
    return _call("add_mleader", {"tip": _pt(tip, "tip"), "landing": _pt(landing, "landing"), "text": text,
                                 "text_height": _num(text_height, "text_height", 0.01, 100), **_style(layer, color_index)})


@tool()
def acad_add_aligned_dimension(p1: Point, p2: Point, dim_point: Point, layer: str | None = None,
                               color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Dimension from p1 to p2, parallel to the line between them, with the dimension line through dim_point."""
    return _call("add_aligned_dimension", {"p1": _pt(p1, "p1"), "p2": _pt(p2, "p2"), "dim_point": _pt(dim_point, "dim_point"),
                                           **_style(layer, color_index)})


@tool()
def acad_add_angular_dimension(line1_start: Point, line1_end: Point, line2_start: Point, line2_end: Point,
                               arc_point: Point, layer: str | None = None, color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Angle between two lines (each by two points). arc_point is where the dimension arc passes."""
    return _call("add_angular_dimension", {"line1_start": _pt(line1_start, "line1_start"), "line1_end": _pt(line1_end, "line1_end"),
                                           "line2_start": _pt(line2_start, "line2_start"), "line2_end": _pt(line2_end, "line2_end"),
                                           "arc_point": _pt(arc_point, "arc_point"), **_style(layer, color_index)})


@tool()
def acad_add_arc_dimension(center: Point, p1: Point, p2: Point, arc_point: Point, layer: str | None = None,
                           color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Arc length dimension about center, from p1 to p2, with the dimension arc through arc_point."""
    return _call("add_arc_dimension", {"center": _pt(center, "center"), "p1": _pt(p1, "p1"), "p2": _pt(p2, "p2"),
                                       "arc_point": _pt(arc_point, "arc_point"), **_style(layer, color_index)})


@tool()
def acad_add_ordinate_dimension(point: Point, leader_end: Point, x_axis: bool = True, layer: str | None = None,
                                color_index: int | None = None) -> dict[str, Any]:
    """UNTESTED. Ordinate dimension for point: its X value (x_axis=true) or Y value, with a leader to leader_end."""
    return _call("add_ordinate_dimension", {"point": _pt(point, "point"), "leader_end": _pt(leader_end, "leader_end"),
                                            "x_axis": bool(x_axis), **_style(layer, color_index)})


# ---------- edit ----------

@tool()
def acad_explode(handle: str, confirm: bool = False) -> dict[str, Any]:
    """UNTESTED. Explode one entity (block, polyline, dimension...) into its parts. The original is erased, so it
    needs confirm=true; ask the user first."""
    _confirm(confirm, "Exploding replaces the entity with its parts.")
    return _call("explode_entity", {"handle": _h(handle)})


@tool()
def acad_join(handles: list[str], confirm: bool = False) -> dict[str, Any]:
    """UNTESTED. Join lines and arcs onto the first handle, which must be a polyline (use acad_polyline_edit with
    op=convert first if it is a line). The others are erased, so it needs confirm=true; ask the user first."""
    _confirm(confirm, "Joining erases the other entities.")
    return _call("join_entities", {"handles": _hs(handles, 2)})


@tool()
def acad_lengthen_line(handle: str, delta: float, end: str = "end") -> dict[str, Any]:
    """UNTESTED. Lengthen (positive delta) or shorten (negative) a line by a distance, at its 'end' or 'start'."""
    if end not in ("start", "end"):
        raise policy.PolicyError("bad_request", "end must be 'start' or 'end'.")
    return _call("lengthen_line", {"handle": _h(handle), "delta": _num(delta, "delta"), "end": end})


@tool()
def acad_divide_curve(handle: str, segments: int, layer: str | None = None) -> dict[str, Any]:
    """UNTESTED. Place points that divide a curve into equal segments (2 to 5000)."""
    return _call("divide_curve", {"handle": _h(handle), "segments": int(_num(segments, "segments", 2, 5000)), **_style(layer, None)})


@tool()
def acad_measure_curve(handle: str, interval: float, layer: str | None = None) -> dict[str, Any]:
    """UNTESTED. Place points every interval along a curve (at most 5000 points)."""
    return _call("measure_curve", {"handle": _h(handle), "interval": _num(interval, "interval", 1e-6, 1e7), **_style(layer, None)})


@tool()
def acad_polyline_edit(handle: str, op: str, width: float | None = None, confirm: bool = False) -> dict[str, Any]:
    """UNTESTED. Edit a polyline: op is close, open, reverse, width (give width) or convert (a line or arc becomes a
    polyline; the original is erased, so convert needs confirm=true; ask the user first)."""
    if op not in ("close", "open", "reverse", "width", "convert"):
        raise policy.PolicyError("bad_request", "op must be close, open, reverse, width or convert.")
    if op == "convert":
        _confirm(confirm, "Converting replaces the original line or arc.")
    if op == "width" and width is None:
        raise policy.PolicyError("bad_request", "op=width needs a width.")
    return _call("polyline_edit", _drop_none({"handle": _h(handle), "op": op, "width": _num(width, "width", 0, 1e6) if width is not None else None}))


@tool()
def acad_set_properties(handle: str, layer: str | None = None, linetype: str | None = None, color_index: int | None = None,
                        lineweight_hundredths_mm: int | None = None, linetype_scale: float | None = None) -> dict[str, Any]:
    """UNTESTED. Set the layer, linetype (must be loaded), colour, lineweight or linetype scale of one entity."""
    return _call("set_properties", _drop_none({
        "handle": _h(handle), "layer": policy.validate_layer_name(layer) if layer is not None else None,
        "linetype": policy.validate_layer_name(linetype) if linetype is not None else None,
        "color_index": policy.validate_color_index(color_index, allow_zero=True),
        "lineweight_hundredths_mm": policy.validate_lineweight(lineweight_hundredths_mm),
        "linetype_scale": _num(linetype_scale, "linetype_scale", 1e-6, 1e6) if linetype_scale is not None else None}))


@tool()
def acad_draw_order(handles: list[str], op: str, target: str | None = None) -> dict[str, Any]:
    """UNTESTED. Change draw order: op is top, bottom, above or below (above and below need a target handle)."""
    if op not in ("top", "bottom", "above", "below"):
        raise policy.PolicyError("bad_request", "op must be top, bottom, above or below.")
    if op in ("above", "below") and not target:
        raise policy.PolicyError("bad_request", f"op={op} needs a target handle.")
    return _call("draw_order", _drop_none({"handles": _hs(handles), "op": op, "target": _h(target) if target else None}))


@tool()
def acad_group(name: str, handles: list[str]) -> dict[str, Any]:
    """UNTESTED. Make a named group of entities."""
    return _call("group_entities", {"name": policy.validate_layer_name(name), "handles": _hs(handles)})


@tool()
def acad_ungroup(name: str) -> dict[str, Any]:
    """UNTESTED. Remove a named group. The entities stay."""
    return _call("ungroup", {"name": policy.validate_layer_name(name)})


@tool()
def acad_list_groups() -> dict[str, Any]:
    """UNTESTED. List groups and how many entities each holds."""
    return _call("list_groups")


@tool()
def acad_purge_unused(dry_run: bool = True, confirm: bool = False) -> dict[str, Any]:
    """UNTESTED. Find unused layers, blocks, linetypes, text styles and dimension styles. dry_run=true (the default)
    only lists them. dry_run=false removes them, and needs confirm=true; ask the user first."""
    if not dry_run:
        _confirm(confirm, "Purging removes unused definitions from the drawing.")
    return _call("purge_unused", {"dry_run": bool(dry_run)})


@tool()
def acad_find_replace_text(find: str, replace: str = "", dry_run: bool = True, case_sensitive: bool = False,
                           layer: str | None = None, confirm: bool = False) -> dict[str, Any]:
    """UNTESTED. Find text in single-line and multiline text in model space, and optionally replace it. dry_run=true
    (the default) only counts. dry_run=false replaces, and needs confirm=true; ask the user first."""
    if not isinstance(find, str) or not find or len(find) > 500 or not isinstance(replace, str) or len(replace) > 500:
        raise policy.PolicyError("bad_request", "find must be 1 to 500 characters; replace at most 500.")
    if not dry_run:
        _confirm(confirm, "Replacing changes the text in the drawing.")
    return _call("find_replace_text", _drop_none({"find": find, "replace": replace, "dry_run": bool(dry_run),
                                                  "case_sensitive": bool(case_sensitive), **_style(layer, None)}))


@tool()
def acad_scale_to_length(handle: str, length: float) -> dict[str, Any]:
    """UNTESTED. Scale a curve, from its start point, so its length is the given value."""
    return _call("scale_to_length", {"handle": _h(handle), "length": _num(length, "length", 1e-6, 1e7)})


# ---------- layers, styles, settings ----------

@tool()
def acad_delete_layer(name: str, confirm: bool = False) -> dict[str, Any]:
    """UNTESTED. Delete a layer that is empty and not current. Refuses layer 0, Defpoints, and a layer with objects.
    Needs confirm=true; ask the user first. (Review mode uses this to remove its review layers.)"""
    _confirm(confirm, "Deleting a layer cannot be undone from here.")
    return _call("delete_layer", {"name": policy.validate_layer_name(name)})


@tool()
def acad_rename_layer(name: str, new_name: str) -> dict[str, Any]:
    """UNTESTED. Rename a layer (not layer 0)."""
    return _call("rename_layer", {"name": policy.validate_layer_name(name), "new_name": policy.validate_layer_name(new_name)})


@tool()
def acad_layer_usage() -> dict[str, Any]:
    """UNTESTED. Count the model space entities on every layer, including layers with none."""
    return _call("layer_usage")


@tool()
def acad_list_text_styles() -> dict[str, Any]:
    """UNTESTED. List text styles with font file, height and width factor, and the current one."""
    return _call("list_text_styles")


@tool()
def acad_create_text_style(name: str, font: str, height: float = 0.0, width_factor: float = 1.0,
                           oblique_deg: float = 0.0) -> dict[str, Any]:
    """UNTESTED. Create a text style. font is a font file such as simplex.shx or arial.ttf. height 0 means variable."""
    return _call("create_text_style", {"name": policy.validate_layer_name(name), "font": policy.validate_layer_name(font),
                                       "height": _num(height, "height", 0, 1000), "width_factor": _num(width_factor, "width_factor", 0.01, 100),
                                       "oblique_deg": _num(oblique_deg, "oblique_deg", -85, 85)})


@tool()
def acad_set_current_text_style(name: str) -> dict[str, Any]:
    """UNTESTED. Make a text style current."""
    return _call("set_current_text_style", {"name": policy.validate_layer_name(name)})


@tool()
def acad_list_dim_styles() -> dict[str, Any]:
    """UNTESTED. List dimension styles and the current one."""
    return _call("list_dim_styles")


@tool()
def acad_create_dim_style(name: str, copy_from: str | None = None, text_height: float | None = None,
                          arrow_size: float | None = None, overall_scale: float | None = None,
                          extension_offset: float | None = None, extension_beyond: float | None = None,
                          text_gap: float | None = None, decimals: int | None = None) -> dict[str, Any]:
    """UNTESTED. Create a dimension style, optionally copied from an existing one, with any of the settings given."""
    def n(v: float | None, label: str) -> float | None:
        return _num(v, label, 0, 1e5) if v is not None else None
    return _call("create_dim_style", _drop_none({
        "name": policy.validate_layer_name(name),
        "copy_from": policy.validate_layer_name(copy_from) if copy_from else None,
        "text_height": n(text_height, "text_height"), "arrow_size": n(arrow_size, "arrow_size"),
        "overall_scale": n(overall_scale, "overall_scale"), "extension_offset": n(extension_offset, "extension_offset"),
        "extension_beyond": n(extension_beyond, "extension_beyond"), "text_gap": n(text_gap, "text_gap"),
        "decimals": int(_num(decimals, "decimals", 0, 8)) if decimals is not None else None}))


@tool()
def acad_set_current_dim_style(name: str) -> dict[str, Any]:
    """UNTESTED. Make a dimension style current."""
    return _call("set_current_dim_style", {"name": policy.validate_layer_name(name)})


@tool()
def acad_list_linetypes() -> dict[str, Any]:
    """UNTESTED. List the loaded linetypes."""
    return _call("list_linetypes")


@tool()
def acad_get_units() -> dict[str, Any]:
    """UNTESTED. Read the drawing's insertion units, linear and angular format and precision."""
    return _call("get_units")


@tool()
def acad_set_units(insertion_units: str | None = None, linear_format: int | None = None, linear_precision: int | None = None,
                   angular_format: int | None = None, angular_precision: int | None = None) -> dict[str, Any]:
    """UNTESTED. Set units. insertion_units like Inches, Feet, Millimeters. linear_format 1 scientific, 2 decimal,
    3 engineering, 4 architectural, 5 fractional. angular_format 0 degrees, 1 deg/min/sec, 2 grads, 3 radians, 4 surveyor.
    Precisions 0 to 8. Changing units changes how existing sizes read, not the geometry."""
    def i(v: int | None, label: str, lo: int, hi: int) -> int | None:
        return int(_num(v, label, lo, hi)) if v is not None else None
    return _call("set_units", _drop_none({
        "insertion_units": insertion_units.strip() if isinstance(insertion_units, str) and insertion_units.strip() else None,
        "linear_format": i(linear_format, "linear_format", 1, 5), "linear_precision": i(linear_precision, "linear_precision", 0, 8),
        "angular_format": i(angular_format, "angular_format", 0, 4), "angular_precision": i(angular_precision, "angular_precision", 0, 8)}))


@tool()
def acad_set_limits(lower_left: Point, upper_right: Point) -> dict[str, Any]:
    """UNTESTED. Set the drawing limits."""
    return _call("set_limits", {"lower_left": _pt(lower_left, "lower_left"), "upper_right": _pt(upper_right, "upper_right")})


@tool()
def acad_get_variable(name: str) -> dict[str, Any]:
    """UNTESTED. Read a system variable. Only LTSCALE, PSLTSCALE, CELTSCALE, PDMODE, PDSIZE, DIMSCALE, TEXTSIZE,
    MIRRTEXT, MEASUREMENT and LWDISPLAY are allowed."""
    return _call("get_variable", {"name": str(name).strip()})


@tool()
def acad_set_variable(name: str, value: float) -> dict[str, Any]:
    """UNTESTED. Set a system variable from the same short allowed list as acad_get_variable."""
    return _call("set_variable", {"name": str(name).strip(), "value": _num(value, "value")})


# ---------- layouts and viewports ----------

@tool()
def acad_delete_layout(name: str, confirm: bool = False) -> dict[str, Any]:
    """UNTESTED. Delete a layout (never Model). Needs confirm=true; ask the user first."""
    _confirm(confirm, "Deleting a layout removes its viewports and sheet contents.")
    return _call("delete_layout", {"name": policy.validate_layer_name(name)})


@tool()
def acad_rename_layout(name: str, new_name: str) -> dict[str, Any]:
    """UNTESTED. Rename a layout."""
    return _call("rename_layout", {"name": policy.validate_layer_name(name), "new_name": policy.validate_layer_name(new_name)})


@tool()
def acad_copy_layout(name: str, new_name: str) -> dict[str, Any]:
    """UNTESTED. Copy a layout, with its viewports and contents, under a new name."""
    return _call("copy_layout", {"name": policy.validate_layer_name(name), "new_name": policy.validate_layer_name(new_name)})


@tool()
def acad_set_viewport_scale(handle: str, scale: float) -> dict[str, Any]:
    """UNTESTED. Set a viewport's custom scale: paper units per model unit. For 1/4" = 1'-0" that is 1/48 = 0.0208333.
    The viewport must not be locked."""
    return _call("set_viewport_scale", {"handle": _h(handle), "scale": _num(scale, "scale", 1e-6, 1e6)})


@tool()
def acad_lock_viewport(handle: str, locked: bool = True) -> dict[str, Any]:
    """UNTESTED. Lock or unlock a viewport's display."""
    return _call("lock_viewport", {"handle": _h(handle), "locked": bool(locked)})


# ---------- blocks, xrefs, export, queries ----------

@tool()
def acad_block_counts() -> dict[str, Any]:
    """UNTESTED. Count block inserts by name in model space (dynamic blocks count under their base name)."""
    return _call("block_counts")


@tool()
def acad_rename_block(name: str, new_name: str) -> dict[str, Any]:
    """UNTESTED. Rename a block definition (not an xref, layout or anonymous block)."""
    return _call("rename_block", {"name": policy.validate_layer_name(name), "new_name": policy.validate_layer_name(new_name)})


@tool()
def acad_dynamic_block_properties(handle: str) -> dict[str, Any]:
    """UNTESTED. List a dynamic block insert's properties with value, read-only flag and allowed values."""
    return _call("dynamic_block_properties", {"handle": _h(handle)})


@tool()
def acad_set_dynamic_block_property(handle: str, name: str, value: str) -> dict[str, Any]:
    """UNTESTED. Set one dynamic block property (a visibility state, a size). Use acad_dynamic_block_properties first."""
    return _call("set_dynamic_block_property", {"handle": _h(handle), "name": str(name).strip(), "value": str(value)})


@tool()
def acad_list_xrefs() -> dict[str, Any]:
    """UNTESTED. List xrefs with path, status, overlay flag and whether the file exists."""
    return _call("list_xrefs")


@tool()
def acad_set_xref_path(name: str, path: str, confirm: bool = False, confirm_outside_root: bool = False) -> dict[str, Any]:
    """UNTESTED. Point an xref at another .dwg file (repath). Needs confirm=true; a file outside the project folder
    also needs confirm_outside_root=true. Ask the user first. Reload the xref afterwards."""
    _confirm(confirm, "Repathing changes which file the drawing references.")
    checked = policy.check_dwg_path(path, must_exist=True, confirm_outside_root=confirm_outside_root)
    return _call("set_xref_path", {"name": policy.validate_layer_name(name), "path": str(checked)})


@tool()
def acad_export_dwg_copy(handles: list[str], path: str, base_point: Point | None = None,
                         confirm_outside_root: bool = False) -> dict[str, Any]:
    """UNTESTED. Write chosen entities to a NEW .dwg file (WBLOCK). Never overwrites. A folder outside the project
    needs confirm_outside_root=true; ask the user first."""
    checked = policy.check_dwg_path(path, must_exist=False, confirm_outside_root=confirm_outside_root)
    return _call("export_dwg_copy", _drop_none({"handles": _hs(handles), "path": str(checked),
                                                "base_point": _pt(base_point, "base_point") if base_point is not None else None}))


@tool()
def acad_export_dxf(path: str, precision: int = 16, confirm_outside_root: bool = False) -> dict[str, Any]:
    """UNTESTED. Write the drawing, as it is now, to a NEW .dxf file. Never overwrites. A folder outside the project
    needs confirm_outside_root=true; ask the user first."""
    checked = policy.check_output_path(path, suffixes=(".dxf",), confirm_outside_root=confirm_outside_root)
    return _call("export_dxf", {"path": str(checked), "precision": int(_num(precision, "precision", 0, 16))})


@tool()
def acad_entity_measure(handle: str) -> dict[str, Any]:
    """UNTESTED. Length and area (where they exist) and extents of one entity."""
    return _call("entity_measure", {"handle": _h(handle)})


@tool()
def acad_measure_distance(p1: Point, p2: Point) -> dict[str, Any]:
    """UNTESTED. Distance, dx, dy, dz and angle between two points."""
    return _call("measure_distance", {"p1": _pt(p1, "p1"), "p2": _pt(p2, "p2")})


@tool()
def acad_save_view(name: str) -> dict[str, Any]:
    """UNTESTED. Save the current view under a name (replaces a view of that name)."""
    return _call("save_view", {"name": policy.validate_layer_name(name)})


@tool()
def acad_restore_view(name: str) -> dict[str, Any]:
    """UNTESTED. Restore a saved view."""
    return _call("restore_view", {"name": policy.validate_layer_name(name)})


@tool()
def acad_list_views() -> dict[str, Any]:
    """UNTESTED. List saved views."""
    return _call("list_views")


# ---------- tables ----------

def _rc(value: int, name: str, high: int = 200) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= high:
        raise policy.PolicyError("bad_request", f"{name} must be a whole number from 0 to {high} (counting from 0).")
    return value


def _count(value: int, high: int) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= high:
        raise policy.PolicyError("bad_request", f"count must be a whole number from 1 to {high}.")
    return value


@tool()
def acad_table_read(handle: str) -> dict[str, Any]:
    """UNTESTED. Read a table: rows, columns, every cell's text, row heights and column widths. Rows and columns
    count from 0. Get the handle from acad_add_table or acad_list_entities."""
    return _call("table_read", {"handle": _h(handle)})


@tool()
def acad_table_set_cells(handle: str, cells: list[dict[str, Any]]) -> dict[str, Any]:
    """UNTESTED. Change cells in an existing table. Each cell: row, col (from 0) and any of text, text_height,
    color_index (text colour), background_index, alignment (for example MiddleCenter, TopLeft, BottomRight)."""
    if not isinstance(cells, list) or not 1 <= len(cells) <= 1000:
        raise policy.PolicyError("bad_request", "Give 1 to 1000 cells as a list.")
    clean = []
    for c in cells:
        if not isinstance(c, dict):
            raise policy.PolicyError("bad_request", "Each cell must be an object with row and col.")
        item: dict[str, Any] = {"row": _rc(c.get("row"), "row"), "col": _rc(c.get("col"), "col", 50)}
        if c.get("text") is not None:
            item["text"] = policy.validate_mtext_text(str(c["text"])) if c["text"] != "" else ""  # "" clears the cell
        if c.get("text_height") is not None:
            item["text_height"] = _num(c["text_height"], "text_height", 0.001, 1000)
        for key in ("color_index", "background_index"):
            if c.get(key) is not None:
                item[key] = policy.validate_color_index(c[key], allow_zero=True)
        if c.get("alignment") is not None:
            align = str(c["alignment"])
            if not align.isalpha() or len(align) > 20:
                raise policy.PolicyError("bad_request", "alignment must be a name such as MiddleCenter.")
            item["alignment"] = align
        clean.append(item)
    return _call("table_set_cells", {"handle": _h(handle), "cells": clean})


@tool()
def acad_table_insert_rows(handle: str, row: int, count: int = 1, height: float = 0.3) -> dict[str, Any]:
    """UNTESTED. Insert count rows before row (counting from 0; row equal to the row count adds at the end)."""
    return _call("table_insert_rows", {"handle": _h(handle), "row": _rc(row, "row"), "count": _count(count, 50),
                                       "height": _num(height, "height", 0.01, 1000)})


@tool()
def acad_table_delete_rows(handle: str, row: int, count: int = 1, confirm: bool = False) -> dict[str, Any]:
    """UNTESTED. Delete count rows from row. The text in them is lost, so it needs confirm=true; ask the user first."""
    _confirm(confirm, "Deleting rows removes their text.")
    return _call("table_delete_rows", {"handle": _h(handle), "row": _rc(row, "row"), "count": _count(count, 50)})


@tool()
def acad_table_insert_columns(handle: str, col: int, count: int = 1, width: float = 1.5) -> dict[str, Any]:
    """UNTESTED. Insert count columns before col (counting from 0)."""
    return _call("table_insert_columns", {"handle": _h(handle), "col": _rc(col, "col", 50), "count": _count(count, 20),
                                          "width": _num(width, "width", 0.01, 1000)})


@tool()
def acad_table_delete_columns(handle: str, col: int, count: int = 1, confirm: bool = False) -> dict[str, Any]:
    """UNTESTED. Delete count columns from col. The text in them is lost, so it needs confirm=true; ask the user first."""
    _confirm(confirm, "Deleting columns removes their text.")
    return _call("table_delete_columns", {"handle": _h(handle), "col": _rc(col, "col", 50), "count": _count(count, 20)})


@tool()
def acad_table_merge_cells(handle: str, row1: int, col1: int, row2: int, col2: int, unmerge: bool = False) -> dict[str, Any]:
    """UNTESTED. Merge the block of cells from (row1, col1) to (row2, col2), or split a merged block with unmerge=true."""
    return _call("table_merge_cells", {"handle": _h(handle), "row1": _rc(row1, "row1"), "col1": _rc(col1, "col1", 50),
                                       "row2": _rc(row2, "row2"), "col2": _rc(col2, "col2", 50), "unmerge": bool(unmerge)})


@tool()
def acad_table_set_size(handle: str, col_widths: list[float] | None = None, row_heights: list[float] | None = None) -> dict[str, Any]:
    """UNTESTED. Set the width of every column and or the height of every row. The list lengths must match the table
    (use acad_table_read to see its size)."""
    if col_widths is None and row_heights is None:
        raise policy.PolicyError("bad_request", "Give col_widths, row_heights or both.")
    params: dict[str, Any] = {"handle": _h(handle)}
    for key, values, limit in (("col_widths", col_widths, 50), ("row_heights", row_heights, 200)):
        if values is not None:
            if not isinstance(values, list) or not 1 <= len(values) <= limit:
                raise policy.PolicyError("bad_request", f"{key} must be a list of 1 to {limit} numbers.")
            params[key] = [_num(v, key, 0.01, 1000) for v in values]
    return _call("table_set_size", params)
