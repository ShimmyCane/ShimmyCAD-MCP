"""Tool groups: load only the tools a job needs, so each chat pays for fewer tool descriptions.

Every tool description is sent to the model on each turn, so 103 tools cost tokens even when a chat uses five.
Set SHIMMY_TOOL_GROUPS to a comma list, for example "core,draw,edit". The default, "all", loads everything, so
nothing changes for existing setups. "core" is always loaded: it holds connection, project and save tools.
A tool that is not in any group falls into "other", so a new tool is never lost. Tests check the table is complete.
The "stubs" group (untested tools) is opt-in: "all" leaves it out. Use "all,stubs" or "stubs" to load it.
"""

from __future__ import annotations

import os

from .stub_specs import STUBS

ENV = "SHIMMY_TOOL_GROUPS"
ALWAYS = "core"
OPT_IN = frozenset({"stubs"})  # groups that "all" does not load

GROUPS: dict[str, frozenset[str]] = {
    "core": frozenset({
        "acad_ping", "acad_status", "acad_diagnostics", "acad_project_status", "acad_set_projects_folder",
        "acad_start_project", "acad_rename_project", "acad_list_open_drawings", "acad_activate_drawing",
        "acad_open", "acad_save", "acad_save_as", "acad_close", "acad_new_drawing", "acad_regen",
        "acad_list_layers", "acad_create_layer", "acad_set_layer", "acad_change_layer", "acad_set_layer_plot",
        "acad_review_depth", "acad_find_tool",
    }),
    "draw": frozenset({
        "acad_add_line", "acad_add_polyline", "acad_add_polyarc", "acad_add_spline", "acad_add_circle",
        "acad_add_arc", "acad_load_linetype", "acad_add_text", "acad_add_mtext", "acad_change_text",
        "acad_add_hatch", "acad_add_associative_hatch", "acad_refresh_hatch", "acad_evaluate_hatch",
        "acad_add_markup", "acad_convert_revision_cloud", "acad_set_transparency", "acad_add_table",
        "acad_add_radial_dimension", "acad_add_diameter_dimension", "acad_add_rotated_dimension",
        "acad_set_dimension_text", "acad_add_array", "acad_polar_array", "acad_offset",
        "acad_match_properties",
    }),
    "edit": frozenset({
        "acad_transform", "acad_fillet_lines", "acad_fillet_line_arc", "acad_fillet_arc_arc",
        "acad_fillet_polyline_corner", "acad_trim_line", "acad_trim_arc", "acad_trim_circle", "acad_extend_line",
        "acad_break_line", "acad_chamfer_lines", "acad_list_entities", "acad_count_entities",
        "acad_get_extents", "acad_entity_extents", "acad_get_geometry", "acad_quick_select",
        "acad_select_by_properties", "acad_deselect", "acad_query_properties",
    }),
    "blocks": frozenset({
        "acad_insert_block", "acad_list_blocks", "acad_get_attributes", "acad_set_attributes", "acad_create_block",
        "acad_redefine_block", "acad_list_file_blocks", "acad_import_block", "acad_list_library",
        "acad_attach_xref", "acad_detach_xref", "acad_bind_xref", "acad_reload_xref", "acad_attach_image",
        "acad_attach_pdf", "acad_list_images",
    }),
    "sheets": frozenset({
        "acad_list_layouts", "acad_create_layout", "acad_set_current_layout", "acad_add_viewport",
        "acad_set_viewport_view", "acad_layout_info", "acad_add_sheet_text", "acad_add_sheet_outline",
        "acad_add_title_block", "acad_build_sheet", "acad_build_capability_demo", "acad_get_page_setup",
        "acad_set_page_setup", "acad_create_page_setup", "acad_apply_page_setup", "acad_plot_pdf",
        "acad_export_sheet_pdf", "acad_sheet_profile", "acad_sheetset_probe", "acad_sheetset_list", "acad_sheetset_add_sheet",
        "acad_sheetset_renumber", "acad_sheetset_table", "acad_dst_inspect", "acad_list_table_styles",
    }),
    "review": frozenset({
        "acad_review_mode", "acad_review_round", "acad_review_status", "acad_review_accept", "acad_review_reject",
    }),
    "guide": frozenset({
        "acad_build_mcp_guide", "acad_mcp_guide_status", "acad_make_guide",
    }),
    "raw": frozenset({
        "acad_send_command",
    }),
    # Untested stubs: see stub_specs.py. Not loaded by the default "all".
    "stubs": frozenset(row[0] for row in STUBS),
}


def group_of(tool_name: str) -> str:
    for group, names in GROUPS.items():
        if tool_name in names:
            return group
    return "other"


def requested() -> set[str]:
    """Groups named in SHIMMY_TOOL_GROUPS. Unknown names are reported, not silently dropped."""
    raw = os.environ.get(ENV, "all").strip().lower()
    if raw in ("", "all"):
        return (set(GROUPS) - OPT_IN) | {"other"}
    names = {part.strip() for part in raw.split(",") if part.strip()}
    if "all" in names:  # "all,stubs" = every normal group plus the opt-in ones named
        names = (names - {"all"}) | (set(GROUPS) - OPT_IN) | {"other"}
    unknown = names - set(GROUPS) - {"other"}
    if unknown:
        raise ValueError(f"{ENV}: unknown group(s) {sorted(unknown)}. Known: {sorted(GROUPS)} and 'other'.")
    return names | {ALWAYS}


def enabled(tool_name: str) -> bool:
    return group_of(tool_name) in requested()
