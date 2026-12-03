"""The untested stubs: one row per tool, and the ordered live test cases that exercise them.

A stub is a tool whose plug-in handler and server wrapper were written without AutoCAD to test against. The tools
sit in the "stubs" tool group, which is NOT loaded by default (SHIMMY_TOOL_GROUPS=stubs or all,stubs loads it).
This file is the single list: tools/build_stubs.py writes docs/STUBS.md, tests/stub_cases.json and the ribbon rows
from it, and a test checks that every row has a plug-in handler, a server tool and at least one live test case.

Row: tool, method (the bridge method), tab, panel, AutoCAD command, drafter words, one-line summary, risk.
risk: "low" = plain AutoCAD API calls; "reflection" = a constructor or member called by name, so a wrong name fails
at run time; "writes file" = writes a new file; "destructive" = needs confirm=true.
"""

from __future__ import annotations

from typing import Any

# (tool, method, tab, panel, command, words, summary, risk)
STUBS: tuple[tuple[str, str, str, str, str, str, str, str], ...] = (
    # ---- draw ----
    ("acad_add_ellipse", "add_ellipse", "Home", "Draw", "ELLIPSE", "ellipse; oval; elliptical shape", "Draw an ellipse from a centre, a major axis end and a radius ratio", "low"),
    ("acad_add_point", "add_point", "Home", "Draw", "POINT", "point; marker point; node", "Place a point object", "low"),
    ("acad_add_xline", "add_xline", "Home", "Draw", "XLINE", "construction line; infinite line; xline", "Draw an infinite construction line through a point", "low"),
    ("acad_add_ray", "add_ray", "Home", "Draw", "RAY", "ray; half infinite line", "Draw a ray from a point in a direction", "low"),
    ("acad_add_polygon", "add_polygon", "Home", "Draw", "POLYGON", "polygon; hexagon; octagon; regular shape; sides", "Draw a regular polygon (3 to 1024 sides), inscribed or circumscribed", "low"),
    ("acad_add_donut", "add_donut", "Home", "Draw", "DONUT", "donut; ring; filled circle; annulus", "Draw a donut or filled dot", "low"),
    ("acad_add_wipeout", "add_wipeout", "Annotate", "Markup", "WIPEOUT", "wipeout; mask; cover area; blank out", "Draw a wipeout (mask) over a polygon", "reflection"),
    ("acad_add_region", "add_region", "Home", "Draw", "REGION", "region; 2d solid area; face from curves", "Make regions from closed curves", "low"),
    ("acad_add_solid2d", "add_solid2d", "Home", "Draw", "SOLID", "filled triangle; filled quad; solid fill 2d", "Draw a filled 2D solid of 3 or 4 points", "reflection"),
    ("acad_add_box", "add_box", "Home", "Modeling", "BOX", "box; cuboid; 3d block; solid box", "Make a 3D box solid", "low"),
    ("acad_add_cylinder", "add_cylinder", "Home", "Modeling", "CYLINDER", "cylinder; round column; pipe solid", "Make a 3D cylinder solid", "low"),
    ("acad_add_sphere", "add_sphere", "Home", "Modeling", "SPHERE", "sphere; ball; 3d round", "Make a 3D sphere solid", "low"),
    ("acad_add_mleader", "add_mleader", "Annotate", "Leaders", "MLEADER", "leader; callout; note with arrow; multileader", "Add a multileader with text", "reflection"),
    ("acad_add_aligned_dimension", "add_aligned_dimension", "Annotate", "Dimensions", "DIMALIGNED", "aligned dimension; dimension along a slanted line", "Dimension between two points, parallel to them", "reflection"),
    ("acad_add_angular_dimension", "add_angular_dimension", "Annotate", "Dimensions", "DIMANGULAR", "angle dimension; angular dimension; angle between lines", "Angular dimension between two lines", "reflection"),
    ("acad_add_arc_dimension", "add_arc_dimension", "Annotate", "Dimensions", "DIMARC", "arc length dimension; curved dimension", "Arc length dimension", "reflection"),
    ("acad_add_ordinate_dimension", "add_ordinate_dimension", "Annotate", "Dimensions", "DIMORDINATE", "ordinate dimension; datum dimension; coordinate dimension", "Ordinate (X or Y datum) dimension", "reflection"),
    # ---- edit ----
    ("acad_explode", "explode_entity", "Home", "Modify", "EXPLODE", "explode; break apart; ungroup block; explode block; explode polyline", "Explode an entity (block, polyline, dimension) into its parts", "destructive"),
    ("acad_join", "join_entities", "Home", "Modify", "JOIN", "join; combine lines; merge into polyline", "Join touching lines and arcs into a polyline", "destructive"),
    ("acad_lengthen_line", "lengthen_line", "Home", "Modify", "LENGTHEN", "lengthen; make longer; make shorter; extend by distance", "Lengthen or shorten a line by a distance", "low"),
    ("acad_divide_curve", "divide_curve", "Home", "Draw", "DIVIDE", "divide; equal parts; split into equal spaces", "Place points that divide a curve into equal parts", "low"),
    ("acad_measure_curve", "measure_curve", "Home", "Draw", "MEASURE", "measure; mark every distance; spacing points", "Place points at a fixed interval along a curve", "low"),
    ("acad_polyline_edit", "polyline_edit", "Home", "Modify", "PEDIT", "polyline edit; close polyline; open polyline; reverse; polyline width; convert line to polyline", "Close, open, reverse, widen a polyline, or convert a line or arc to one", "destructive"),
    ("acad_set_properties", "set_properties", "Home", "Properties", "PROPERTIES", "change layer; change colour; change linetype; lineweight; linetype scale; properties of object", "Set layer, colour, linetype, lineweight or linetype scale of one entity", "low"),
    ("acad_draw_order", "draw_order", "Home", "Modify", "DRAWORDER", "draw order; bring to front; send to back; send behind", "Bring entities to front or back, or above or below another", "low"),
    ("acad_group", "group_entities", "Home", "Groups", "GROUP", "group; make a group; select together", "Make a named group of entities", "low"),
    ("acad_ungroup", "ungroup", "Home", "Groups", "UNGROUP", "ungroup; remove group", "Remove a named group; the entities stay", "low"),
    ("acad_list_groups", "list_groups", "Home", "Groups", "GROUP", "list groups; what groups exist", "List groups and their sizes", "low"),
    ("acad_purge_unused", "purge_unused", "Manage", "Cleanup", "PURGE", "purge; clean up drawing; remove unused layers; remove unused blocks; reduce file size", "Find (dry run) or remove unused layers, blocks, linetypes and styles", "destructive"),
    ("acad_find_replace_text", "find_replace_text", "Annotate", "Text", "FIND", "find and replace text; change wording; search text; replace text", "Find, or replace, text in single-line and multiline text", "destructive"),
    ("acad_scale_to_length", "scale_to_length", "Home", "Modify", "SCALE", "make it this long; scale to length; set length", "Scale a curve so its length is a given value", "low"),
    # ---- layers, styles, settings ----
    ("acad_delete_layer", "delete_layer", "Home", "Layers", "LAYDEL", "delete layer; remove layer; layer delete", "Delete an empty layer", "destructive"),
    ("acad_rename_layer", "rename_layer", "Home", "Layers", "RENAME", "rename layer; change layer name", "Rename a layer", "low"),
    ("acad_layer_usage", "layer_usage", "Home", "Layers", "LAYER", "layer usage; how many objects on each layer; empty layers; unused layers", "Count model space entities on every layer", "low"),
    ("acad_list_text_styles", "list_text_styles", "Annotate", "Text", "STYLE", "text styles; fonts in drawing; list fonts", "List text styles and the current one", "low"),
    ("acad_create_text_style", "create_text_style", "Annotate", "Text", "STYLE", "new text style; add font style; create text style", "Create a text style from a font file", "low"),
    ("acad_set_current_text_style", "set_current_text_style", "Annotate", "Text", "STYLE", "set current text style; use this text style", "Make a text style current", "low"),
    ("acad_list_dim_styles", "list_dim_styles", "Annotate", "Dimensions", "DIMSTYLE", "dimension styles; list dimension styles", "List dimension styles and the current one", "low"),
    ("acad_create_dim_style", "create_dim_style", "Annotate", "Dimensions", "DIMSTYLE", "new dimension style; create dimension style; arrow size; dimension text height", "Create a dimension style, optionally copied from another", "reflection"),
    ("acad_set_current_dim_style", "set_current_dim_style", "Annotate", "Dimensions", "DIMSTYLE", "set current dimension style; use this dimension style", "Make a dimension style current", "reflection"),
    ("acad_list_linetypes", "list_linetypes", "Home", "Properties", "LINETYPE", "linetypes; list linetypes; loaded linetypes", "List loaded linetypes", "low"),
    ("acad_get_units", "get_units", "Manage", "Settings", "UNITS", "units; drawing units; what units; precision", "Read the drawing's units and precision", "low"),
    ("acad_set_units", "set_units", "Manage", "Settings", "UNITS", "set units; change units; architectural units; decimal units; precision", "Set insertion units, linear and angular format and precision", "reflection"),
    ("acad_set_limits", "set_limits", "Manage", "Settings", "LIMITS", "drawing limits; set limits", "Set the drawing limits", "reflection"),
    ("acad_get_variable", "get_variable", "Manage", "Settings", "SETVAR", "system variable; read setting; ltscale value", "Read an allowed system variable (LTSCALE, DIMSCALE and a few more)", "low"),
    ("acad_set_variable", "set_variable", "Manage", "Settings", "SETVAR", "set system variable; change ltscale; change dimscale; point style", "Set an allowed system variable", "low"),
    # ---- layouts and viewports ----
    ("acad_delete_layout", "delete_layout", "Layout", "Layouts", "LAYOUT", "delete layout; remove sheet tab", "Delete a layout (not Model)", "destructive"),
    ("acad_rename_layout", "rename_layout", "Layout", "Layouts", "LAYOUT", "rename layout; change sheet tab name", "Rename a layout", "low"),
    ("acad_copy_layout", "copy_layout", "Layout", "Layouts", "LAYOUT", "copy layout; duplicate sheet; clone layout", "Copy a layout under a new name", "low"),
    ("acad_set_viewport_scale", "set_viewport_scale", "Layout", "Layout Viewports", "VPSCALE", "viewport scale; set scale; 1/4 inch scale; change viewport scale", "Set a viewport's scale (paper units per model unit)", "low"),
    ("acad_lock_viewport", "lock_viewport", "Layout", "Layout Viewports", "VPLOCK", "lock viewport; unlock viewport; display lock", "Lock or unlock a viewport", "low"),
    # ---- blocks, xrefs, export, queries ----
    ("acad_block_counts", "block_counts", "Insert", "Block", "COUNT", "count blocks; how many of each block; block schedule; fixture count", "Count block inserts by name in model space", "low"),
    ("acad_rename_block", "rename_block", "Insert", "Block", "RENAME", "rename block; change block name", "Rename a block definition", "low"),
    ("acad_dynamic_block_properties", "dynamic_block_properties", "Insert", "Block", "PROPERTIES", "dynamic block; block parameters; visibility state; block properties", "List a dynamic block's properties and allowed values", "low"),
    ("acad_set_dynamic_block_property", "set_dynamic_block_property", "Insert", "Block", "PROPERTIES", "change dynamic block; set visibility state; set block size", "Set a dynamic block property", "low"),
    ("acad_list_xrefs", "list_xrefs", "Insert", "Reference", "XREF", "list xrefs; attached references; missing xref", "List xrefs with path and status", "low"),
    ("acad_set_xref_path", "set_xref_path", "Insert", "Reference", "XREF", "repath xref; change xref path; fix missing xref", "Point an xref at a new .dwg path", "destructive"),
    ("acad_export_dwg_copy", "export_dwg_copy", "Output", "Export", "WBLOCK", "export selection to dwg; wblock; save part of drawing", "Write chosen entities to a new .dwg file", "writes file"),
    ("acad_export_dxf", "export_dxf", "Output", "Export", "DXFOUT", "export dxf; save as dxf; dxf file", "Write the drawing to a new .dxf file", "writes file"),
    ("acad_entity_measure", "entity_measure", "Home", "Utilities", "MEASUREGEOM", "length of line; area of polyline; measure object; how big is this", "Length, area and extents of one entity", "low"),
    ("acad_measure_distance", "measure_distance", "Home", "Utilities", "DIST", "distance between two points; how far; angle between points", "Distance and angle between two points", "low"),
    ("acad_save_view", "save_view", "View", "Named Views", "VIEW", "save view; named view; remember this view", "Save the current view under a name", "low"),
    ("acad_restore_view", "restore_view", "View", "Named Views", "VIEW", "restore view; go to saved view; named view", "Restore a saved view", "low"),
    ("acad_list_views", "list_views", "View", "Named Views", "VIEW", "list views; saved views", "List saved views", "low"),
)


def case(name: str, method: str, params: dict[str, Any] | None = None, **extra: Any) -> dict[str, Any]:
    return {"name": name, "method": method, "params": params or {}, **extra}


# Ordered live test cases for tests/probe.py. "save" keeps a value from the reply for later cases as $name.
# They draw on the ACTIVE drawing: use a scratch drawing. Cases that delete things only touch what earlier cases made.
CASES: tuple[dict[str, Any], ...] = (
    case("scratch layer", "create_layer", {"name": "STUB_TEST", "color_index": 6}),
    case("ellipse", "add_ellipse", {"center": [0, 0], "major_axis": [4, 0], "radius_ratio": 0.5, "layer": "STUB_TEST"}, save={"ell": "handle"}),
    case("point", "add_point", {"point": [1, 1], "layer": "STUB_TEST"}),
    case("xline", "add_xline", {"point": [0, 0], "direction": [1, 1], "layer": "STUB_TEST"}),
    case("ray", "add_ray", {"point": [0, 0], "direction": [0, 1], "layer": "STUB_TEST"}),
    case("hexagon", "add_polygon", {"center": [10, 0], "sides": 6, "radius": 2, "layer": "STUB_TEST"}, save={"hex": "handle"}),
    case("donut", "add_donut", {"center": [14, 0], "inner_diameter": 0.5, "outer_diameter": 1, "layer": "STUB_TEST"}),
    case("wipeout", "add_wipeout", {"vertices": [[20, 0], [23, 0], [23, 3], [20, 3]], "layer": "STUB_TEST"}),
    case("closed polyline for region", "add_polyline", {"vertices": [[30, 0], [34, 0], [34, 3], [30, 3]], "closed": True, "layer": "STUB_TEST"}, save={"rect": "handle"}),
    case("region", "add_region", {"handles": ["$rect"], "layer": "STUB_TEST"}),
    case("solid2d", "add_solid2d", {"p1": [40, 0], "p2": [43, 0], "p3": [40, 3], "p4": [43, 3], "layer": "STUB_TEST"}),
    case("box", "add_box", {"origin": [50, 0, 0], "length": 2, "width": 2, "height": 2, "layer": "STUB_TEST"}),
    case("cylinder", "add_cylinder", {"origin": [55, 0, 0], "radius": 1, "height": 3, "layer": "STUB_TEST"}),
    case("sphere", "add_sphere", {"origin": [60, 0, 0], "radius": 1, "layer": "STUB_TEST"}),
    case("multileader", "add_mleader", {"tip": [0, 10], "landing": [3, 12], "text": "STUB TEST", "layer": "STUB_TEST"}),
    case("aligned dimension", "add_aligned_dimension", {"p1": [0, 20], "p2": [6, 24], "dim_point": [2, 24], "layer": "STUB_TEST"}),
    case("angular dimension", "add_angular_dimension", {"line1_start": [0, 30], "line1_end": [5, 30], "line2_start": [0, 30], "line2_end": [0, 35], "arc_point": [3, 33], "layer": "STUB_TEST"}),
    case("arc dimension", "add_arc_dimension", {"center": [0, 40], "p1": [5, 40], "p2": [0, 45], "arc_point": [4, 44], "layer": "STUB_TEST"}),
    case("ordinate dimension", "add_ordinate_dimension", {"point": [5, 50], "leader_end": [5, 53], "x_axis": True, "layer": "STUB_TEST"}),
    case("a line to edit", "add_line", {"start": [0, 60], "end": [10, 60], "layer": "STUB_TEST"}, save={"ln": "handle"}),
    case("lengthen line", "lengthen_line", {"handle": "$ln", "delta": 2}),
    case("scale line to length", "scale_to_length", {"handle": "$ln", "length": 8}),
    case("measure line", "entity_measure", {"handle": "$ln"}),
    case("divide line", "divide_curve", {"handle": "$ln", "segments": 4, "layer": "STUB_TEST"}),
    case("measure line in steps", "measure_curve", {"handle": "$ln", "interval": 3, "layer": "STUB_TEST"}),
    case("polyline for editing", "add_polyline", {"vertices": [[0, 70], [5, 70], [5, 75]], "layer": "STUB_TEST"}, save={"pl": "handle"}),
    case("close polyline", "polyline_edit", {"handle": "$pl", "op": "close"}),
    case("widen polyline", "polyline_edit", {"handle": "$pl", "op": "width", "width": 0.1}),
    case("reverse polyline", "polyline_edit", {"handle": "$pl", "op": "reverse"}),
    case("set properties", "set_properties", {"handle": "$pl", "color_index": 3, "linetype_scale": 2}),
    case("draw order", "draw_order", {"handles": ["$pl", "$ln"], "op": "top"}),
    case("group", "group_entities", {"name": "STUB_GROUP", "handles": ["$pl", "$ln"]}),
    case("list groups", "list_groups"),
    case("ungroup", "ungroup", {"name": "STUB_GROUP"}),
    case("text to find", "add_text", {"point": [0, 80], "text": "STUBWORD one", "height": 0.2, "layer": "STUB_TEST"}),
    case("find text (dry run)", "find_replace_text", {"find": "STUBWORD", "replace": "STUBDONE", "dry_run": True}),
    case("replace text", "find_replace_text", {"find": "STUBWORD", "replace": "STUBDONE", "dry_run": False}),
    case("explode the hexagon", "explode_entity", {"handle": "$hex"}),
    case("purge (dry run)", "purge_unused", {"dry_run": True}),
    case("layer usage", "layer_usage"),
    case("rename layer", "rename_layer", {"name": "STUB_TEST", "new_name": "STUB_TEST2"}),
    case("rename layer back", "rename_layer", {"name": "STUB_TEST2", "new_name": "STUB_TEST"}),
    case("list text styles", "list_text_styles"),
    case("create text style", "create_text_style", {"name": "STUB_STYLE", "font": "simplex.shx", "height": 0.125}),
    case("set text style", "set_current_text_style", {"name": "STUB_STYLE"}),
    case("list dim styles", "list_dim_styles"),
    case("create dim style", "create_dim_style", {"name": "STUB_DIM", "text_height": 0.125, "arrow_size": 0.125}),
    case("set dim style", "set_current_dim_style", {"name": "STUB_DIM"}),
    case("list linetypes", "list_linetypes"),
    case("get units", "get_units"),
    case("set units", "set_units", {"linear_precision": 4}),
    case("set limits", "set_limits", {"lower_left": [0, 0], "upper_right": [420, 297]}),
    case("get variable", "get_variable", {"name": "LTSCALE"}),
    case("set variable", "set_variable", {"name": "LTSCALE", "value": 1}),
    case("refused variable", "get_variable", {"name": "FILEDIA"}, expect_error="bad_request"),
    case("layouts for copying", "list_layouts"),
    case("block counts", "block_counts"),
    case("list xrefs", "list_xrefs"),
    case("measure distance", "measure_distance", {"p1": [0, 0], "p2": [3, 4]}),
    case("save view", "save_view", {"name": "STUB_VIEW"}),
    case("list views", "list_views"),
    case("restore view", "restore_view", {"name": "STUB_VIEW"}),
    case("delete scratch layer (in use: must refuse)", "delete_layer", {"name": "STUB_TEST"}, expect_error="in_use"),
    # Needs a drawing with the named things; run by hand (see docs/STUBS.md):
    case("rename block", "rename_block", {"name": "YOUR_BLOCK", "new_name": "YOUR_BLOCK2"}, skip=True, note="needs a block in the drawing"),
    case("dynamic block properties", "dynamic_block_properties", {"handle": "YOUR_HANDLE"}, skip=True, note="needs a dynamic block insert"),
    case("set dynamic block property", "set_dynamic_block_property", {"handle": "YOUR_HANDLE", "name": "Visibility1", "value": "State1"}, skip=True, note="needs a dynamic block insert"),
    case("repath xref", "set_xref_path", {"name": "YOUR_XREF", "path": "C:/path/new.dwg"}, skip=True, note="needs an xref and a new path"),
    case("export part to dwg", "export_dwg_copy", {"handles": ["$ln"], "path": "C:/path/not-yet-existing.dwg"}, skip=True, note="set a new file path first"),
    case("export dxf", "export_dxf", {"path": "C:/path/not-yet-existing.dxf"}, skip=True, note="set a new file path first"),
    case("copy layout", "copy_layout", {"name": "YOUR_LAYOUT", "new_name": "YOUR_LAYOUT_COPY"}, skip=True, note="needs a layout"),
    case("rename layout", "rename_layout", {"name": "YOUR_LAYOUT_COPY", "new_name": "YOUR_LAYOUT_2"}, skip=True, note="needs a layout"),
    case("delete layout", "delete_layout", {"name": "YOUR_LAYOUT_2"}, skip=True, note="needs a layout"),
    case("viewport scale", "set_viewport_scale", {"handle": "YOUR_VIEWPORT", "scale": 0.0208333}, skip=True, note="needs a viewport handle"),
    case("lock viewport", "lock_viewport", {"handle": "YOUR_VIEWPORT", "locked": True}, skip=True, note="needs a viewport handle"),
    case("join lines", "join_entities", {"handles": ["YOUR_POLYLINE", "YOUR_LINE"]}, skip=True, note="needs a polyline and a line that touch"),
    case("delete empty layer", "delete_layer", {"name": "YOUR_EMPTY_LAYER"}, skip=True, note="needs an empty layer"),
)
