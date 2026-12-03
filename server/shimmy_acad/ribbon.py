"""A ribbon catalogue of the tools: AutoCAD-style tabs and panels, with the AutoCAD command names and the words a
drafter would type. Claude (or any model) searches this with acad_find_tool, so a question such as "round a corner"
or "FILLET" finds the tool without the model having to read every description.

Each entry: (tool, tab, panel, AutoCAD command names, drafter's words). Tests check that every registered tool has
exactly one entry, and tools/build_ribbon.py writes docs/ribbon.json from this table for people and other programs.
"""

from __future__ import annotations

import re
from typing import Any

from .stub_specs import STUBS

# tool, tab, panel, AutoCAD commands, drafter's words (separated by ";")
_BASE_ENTRIES: tuple[tuple[str, str, str, str, str], ...] = (
    # Home > Draw
    ("acad_add_line", "Home", "Draw", "LINE", "draw a line; wall line; straight line; line between two points"),
    ("acad_add_polyline", "Home", "Draw", "PLINE", "polyline; closed shape; outline; boundary; rectangle; lines joined"),
    ("acad_add_polyarc", "Home", "Draw", "PLINE ARC", "arc as polyline; curved polyline; bulge arc"),
    ("acad_add_arc", "Home", "Draw", "ARC", "draw an arc; curve; part of a circle; start and end angle"),
    ("acad_add_circle", "Home", "Draw", "CIRCLE", "draw a circle; round; column; radius"),
    ("acad_add_spline", "Home", "Draw", "SPLINE", "smooth curve; spline; free curve through points"),
    # Home > Modify
    ("acad_transform", "Home", "Modify", "MOVE COPY ROTATE SCALE MIRROR ERASE",
     "move; copy; rotate; scale; mirror; flip; delete; erase; remove one object"),
    ("acad_offset", "Home", "Modify", "OFFSET", "offset; parallel line; inset; wall thickness; distance from line"),
    ("acad_add_array", "Home", "Modify", "ARRAYRECT", "rectangular array; grid of copies; repeat in rows and columns"),
    ("acad_polar_array", "Home", "Modify", "ARRAYPOLAR", "polar array; circular pattern; copies around a point"),
    ("acad_match_properties", "Home", "Modify", "MATCHPROP", "match properties; copy properties; same colour and layer"),
    ("acad_fillet_lines", "Home", "Modify", "FILLET", "fillet; round a corner; round two lines; corner radius"),
    ("acad_fillet_line_arc", "Home", "Modify", "FILLET", "fillet a line and an arc; round between line and arc"),
    ("acad_fillet_arc_arc", "Home", "Modify", "FILLET", "fillet two arcs; round between arcs"),
    ("acad_fillet_polyline_corner", "Home", "Modify", "FILLET", "round one corner of a polyline; vertex fillet"),
    ("acad_chamfer_lines", "Home", "Modify", "CHAMFER", "chamfer; cut a corner; bevel; angled corner"),
    ("acad_trim_line", "Home", "Modify", "TRIM", "trim a line; cut back at a crossing; trim to another line"),
    ("acad_trim_arc", "Home", "Modify", "TRIM", "trim an arc; cut an arc where a line crosses"),
    ("acad_trim_circle", "Home", "Modify", "TRIM", "trim a circle; cut a circle at two crossings"),
    ("acad_extend_line", "Home", "Modify", "EXTEND", "extend a line; lengthen to meet a boundary"),
    ("acad_break_line", "Home", "Modify", "BREAK", "break a line; gap in a line; remove a part of a line"),
    ("acad_set_transparency", "Home", "Modify", "TRANSPARENCY", "transparency; faded object; see through"),
    ("acad_refresh_hatch", "Home", "Modify", "HATCHEDIT", "refresh hatch; update hatch after boundary moved"),
    # Home > Layers and linetypes
    ("acad_create_layer", "Home", "Layers", "LAYER NEW", "new layer; create a layer; add a layer; layer colour"),
    ("acad_set_layer", "Home", "Layers", "LAYER", "change layer colour; layer properties; lineweight of a layer; freeze"),
    ("acad_change_layer", "Home", "Layers", "CHANGE LAYER CHPROP", "move to another layer; put on layer; change layer"),
    ("acad_list_layers", "Home", "Layers", "LAYER LIST", "list layers; what layers are there; layer names"),
    ("acad_load_linetype", "Home", "Layers", "LINETYPE", "dashed line; hidden line; centre line; linetype; load linetype"),
    ("acad_set_layer_plot", "Home", "Layers", "LAYER PLOT", "no plot; do not print; plot layer; plottable"),
    # Home > Select and inspect
    ("acad_quick_select", "Home", "Select", "QSELECT SELECT", "select objects; pick objects; window select; crossing select"),
    ("acad_select_by_properties", "Home", "Select", "SELECTSIMILAR", "select all of a type; select by layer; select similar"),
    ("acad_deselect", "Home", "Select", "", "deselect; remove from selection; keep the others"),
    ("acad_query_properties", "Home", "Inspect", "LIST PROPERTIES", "properties; what is this object; list one object; area of an object"),
    ("acad_list_entities", "Home", "Inspect", "LIST", "list objects; what is in the drawing; entities"),
    ("acad_count_entities", "Home", "Inspect", "", "count; how many lines; number of objects"),
    ("acad_get_extents", "Home", "Inspect", "EXTENTS", "extents; drawing limits; bounding box of drawing"),
    ("acad_entity_extents", "Home", "Inspect", "", "extents of one object; bounding box of an object"),
    ("acad_get_geometry", "Home", "Inspect", "", "all geometry; coordinates of everything; read the drawing"),
    # Annotate
    ("acad_add_text", "Annotate", "Text", "TEXT DTEXT", "text; single line text; note; label"),
    ("acad_add_mtext", "Annotate", "Text", "MTEXT", "multi line text; paragraph; note block; text box"),
    ("acad_change_text", "Annotate", "Text", "FIND", "find and replace text; change a word; correct text"),
    ("acad_add_table", "Annotate", "Table", "TABLE", "table; schedule; grid of text; revision table"),
    ("acad_add_radial_dimension", "Annotate", "Dimensions", "DIMRADIUS", "radius dimension; R dimension; dimension a radius"),
    ("acad_add_diameter_dimension", "Annotate", "Dimensions", "DIMDIAMETER", "diameter dimension; dimension a circle; dia"),
    ("acad_add_rotated_dimension", "Annotate", "Dimensions", "DIMLINEAR DIMALIGNED", "dimension; linear dimension; aligned dimension; angled dimension"),
    ("acad_set_dimension_text", "Annotate", "Dimensions", "DIMEDIT", "override dimension text; 4 TYP; change dimension text"),
    ("acad_add_markup", "Annotate", "Markup", "", "markup; mark up; red mark; comment on drawing"),
    ("acad_convert_revision_cloud", "Annotate", "Markup", "REVCLOUD", "revision cloud; rev cloud; cloud around; cloud shape"),
    ("acad_add_associative_hatch", "Annotate", "Hatch", "HATCH", "associative hatch; hatch that follows boundary"),
    ("acad_add_hatch", "Annotate", "Hatch", "HATCH", "hatch; fill; pattern; poché; solid fill; ANSI31"),
    ("acad_evaluate_hatch", "Annotate", "Hatch", "HATCHEDIT", "check hatch; hatch area; hatch loops"),
    # Insert
    ("acad_create_block", "Insert", "Block", "BLOCK", "make a block; create block; group into block; symbol"),
    ("acad_insert_block", "Insert", "Block", "INSERT", "insert block; place symbol; add a door symbol; put block in"),
    ("acad_list_blocks", "Insert", "Block", "-BLOCK", "list blocks; block library; what blocks are there"),
    ("acad_get_attributes", "Insert", "Block", "ATTEDIT", "attribute values; read block attributes; tag text"),
    ("acad_set_attributes", "Insert", "Block", "ATTEDIT", "set attributes; fill in tag; change block text"),
    ("acad_redefine_block", "Insert", "Block", "BEDIT", "redefine block; update block; change every instance"),
    ("acad_list_file_blocks", "Insert", "Block", "", "blocks in another drawing; list blocks in file"),
    ("acad_import_block", "Insert", "Block", "WBLOCK", "import block; copy block from another drawing"),
    ("acad_list_library", "Insert", "Block", "", "block library; library folder; drawings in library"),
    ("acad_attach_xref", "Insert", "Reference", "XREF XATTACH", "xref; attach drawing; reference another drawing; external reference"),
    ("acad_detach_xref", "Insert", "Reference", "XREF DETACH", "detach xref; remove reference"),
    ("acad_bind_xref", "Insert", "Reference", "XREF BIND", "bind xref; make xref permanent"),
    ("acad_reload_xref", "Insert", "Reference", "XREF RELOAD", "reload xref; update reference"),
    ("acad_attach_image", "Insert", "Reference", "IMAGEATTACH", "attach image; picture; photo; PNG under drawing; JPG"),
    ("acad_attach_pdf", "Insert", "Reference", "PDFATTACH", "PDF underlay; attach pdf; trace over pdf; background sketch"),
    ("acad_list_images", "Insert", "Reference", "IMAGE", "list images; pictures in drawing"),
    # Output
    ("acad_list_layouts", "Output", "Layouts", "LAYOUT", "layouts; paper space tabs; sheets in drawing"),
    ("acad_create_layout", "Output", "Layouts", "LAYOUT NEW", "new layout; new sheet; paper size; add a sheet"),
    ("acad_set_current_layout", "Output", "Layouts", "LAYOUT SET", "switch layout; go to sheet; make layout current"),
    ("acad_add_viewport", "Output", "Layouts", "MVIEW", "viewport; floating viewport; model view on sheet"),
    ("acad_set_viewport_view", "Output", "Layouts", "MVIEW", "viewport scale; view centre; 1 to 50 scale"),
    ("acad_layout_info", "Output", "Layouts", "", "layout settings; paper size of layout; plot settings"),
    ("acad_add_sheet_text", "Output", "Sheet", "", "sheet text; title on sheet; paper space text; version log"),
    ("acad_add_sheet_outline", "Output", "Sheet", "", "sheet outline; sheet border; no plot rectangle"),
    ("acad_add_title_block", "Output", "Sheet", "", "title block; title and date; version log"),
    ("acad_build_sheet", "Output", "Sheet", "", "build sheet; full sheet; border and title block and notes"),
    ("acad_build_capability_demo", "Output", "Sheet", "", "demo sheets; example sheets; sample sheets"),
    ("acad_get_page_setup", "Output", "Plot", "PAGESETUP", "page setup; plot settings; centre the plot"),
    ("acad_set_page_setup", "Output", "Plot", "PAGESETUP", "change page setup; centre the plot; landscape"),
    ("acad_create_page_setup", "Output", "Plot", "PAGESETUP", "new page setup; plotter; paper size setup"),
    ("acad_apply_page_setup", "Output", "Plot", "PAGESETUP", "apply page setup to sheets; copy setup to layouts"),
    ("acad_plot_pdf", "Output", "Plot", "PLOT", "plot to PDF; print to PDF; plot layout; PDF of sheet"),
    ("acad_export_sheet_pdf", "Output", "Plot", "EXPORTPDF", "export PDF; render sheet PDF; 8.5 by 11 sheet"),
    # File
    ("acad_status", "File", "Session", "", "status; which version; what is open; AutoCAD version"),
    ("acad_ping", "File", "Session", "", "ping; is AutoCAD connected; connection check; test connection"),
    ("acad_list_open_drawings", "File", "Drawings", "", "open drawings; which drawings are open; list open files"),
    ("acad_activate_drawing", "File", "Drawings", "", "switch drawing; make drawing active; change to another file"),
    ("acad_new_drawing", "File", "Drawings", "NEW QNEW", "new drawing; blank drawing; start a new file"),
    ("acad_open", "File", "Drawings", "OPEN", "open drawing; open file; load dwg"),
    ("acad_save", "File", "Drawings", "QSAVE", "save; save drawing; save over file"),
    ("acad_save_as", "File", "Drawings", "SAVEAS", "save as; copy of drawing; save copy to new name"),
    ("acad_close", "File", "Drawings", "CLOSE", "close drawing; close file; close without saving"),
    ("acad_regen", "File", "Display", "REGEN", "regenerate; refresh screen; screen looks wrong; REGEN"),
    # Project and setup
    ("acad_project_status", "Project", "Folders", "", "project folder; where do files go; project status"),
    ("acad_set_projects_folder", "Project", "Folders", "", "main folder; set projects folder; where projects live"),
    ("acad_start_project", "Project", "Folders", "", "start project; new project; name this chat's project"),
    ("acad_rename_project", "Project", "Folders", "", "rename project; rename folder"),
    ("acad_diagnostics", "Project", "Support", "", "diagnostics; where are the logs; versions; help with a problem"),
    ("acad_review_depth", "Review", "Checks", "", "review depth; how carefully to check; flags; confidence"),
    ("acad_find_tool", "Project", "Support", "", "find a tool; what tool does this; search tools; which command"),
    # Guide
    ("acad_build_mcp_guide", "Guide", "Build", "", "build the guide; mcp guide sheets; sample sheets"),
    ("acad_make_guide", "Guide", "Build", "", "guide PDF; make guide; list every tool"),
    ("acad_mcp_guide_status", "Guide", "Build", "", "guide status; how far is the guide build"),
    # Advanced
    ("acad_send_command", "Advanced", "Raw", "*", "raw command; type a command; send AutoCAD command; escape hatch"),
    # Review (this server's own tab, not an AutoCAD one)
    ("acad_review_mode", "Review", "Review mode", "", "review mode on; review mode off; track changes; mark up changes; tracked changes"),
    ("acad_review_round", "Review", "Review mode", "", "new review round; next request; start round; close round; draw clouds"),
    ("acad_review_status", "Review", "Review mode", "", "review status; pending changes; open rounds; what changed"),
    ("acad_review_accept", "Review", "Review mode", "", "accept changes; approve changes; erase deleted; finalize review"),
    ("acad_review_reject", "Review", "Review mode", "", "reject changes; discard changes; restore deleted; revert round"),
    ("acad_list_table_styles", "Annotate", "Tables", "TABLESTYLE", "table styles; list table styles; table style names"),
    # Sheet Set Manager
    ("acad_sheetset_probe", "View", "Sheet set", "SHEETSET", "sheet set manager available; check sheet set manager"),
    ("acad_sheetset_list", "View", "Sheet set", "SHEETSET", "list sheets in a dst; sheet set file; open sheet set; sheet list; sheet folders; sheet paths"),
    ("acad_sheetset_add_sheet", "View", "Sheet set", "SHEETSET", "add a sheet; new sheet; new drawing for sheet; sheet from template; load title block"),
    ("acad_sheetset_renumber", "View", "Sheet set", "SHEETSET", "renumber sheets; rename sheets; change sheet number; change sheet title; revision number"),
    ("acad_sheetset_table", "View", "Sheet set", "SHEETSET", "sheet list table; sheet index table; drawing list table; sheet schedule; index on cover sheet"),
    ("acad_dst_inspect", "View", "Sheet set", "SHEETSET", "inspect dst file; dst format; look at sheet set file"),
    ("acad_sheet_profile", "View", "Sheet set", "SHEETSET", "sheet numbering profile; company profile; numbering convention; sheet number formats"),
)

# The untested stubs (stub_specs.py) are listed here from their own table, so there is one source for them.
ENTRIES: tuple[tuple[str, str, str, str, str], ...] = _BASE_ENTRIES + tuple(
    (row[0], row[2], row[3], row[4], row[5]) for row in STUBS)


STOP = frozenset({"a", "an", "the", "of", "to", "do", "does", "how", "what", "is", "this", "that", "and", "or",
                  "with", "for", "in", "on", "my", "i", "it", "me", "can", "you", "make", "get", "use"})


def _tokens(text: str) -> list[str]:
    return [t for t in re.split(r"[^a-z0-9]+", text.lower()) if t and t not in STOP]


def _stem(word: str) -> str:
    for end in ("ing", "es", "s", "ed"):
        if len(word) > len(end) + 2 and word.endswith(end):
            return word[: -len(end)]
    return word


def find(query: str, descriptions: dict[str, str], limit: int = 8) -> list[dict[str, Any]]:
    """The tools that best match a query. A command name matches exactly and counts most; a drafter's words count
    next; words in the tool's own description count least. Returns nothing for an empty query."""
    q = query.strip().lower()
    words = [_stem(w) for w in _tokens(q) if len(w) > 1]
    if not words and not q:
        return []
    scored = []
    for tool, tab, panel, commands, synonyms in ENTRIES:
        cmd_words = {c.lower() for c in commands.split()}
        phrases = [p.strip().lower() for p in synonyms.split(";")]
        score = 0.0
        if q and q in cmd_words:
            score += 10
        if q and any(q == p or q in p for p in phrases):
            score += 6
        syn_words = {_stem(w) for p in phrases for w in _tokens(p)}
        tool_words = {_stem(w) for w in _tokens(tool.replace("acad_", "").replace("_", " "))}
        desc_words = {_stem(w) for w in _tokens(descriptions.get(tool, ""))}
        for w in words:
            if w in syn_words:
                score += 3
            if w in tool_words:
                score += 2
            if w in desc_words:
                score += 1
            if w.upper() in {c.upper() for c in cmd_words}:
                score += 5
        if score > 0:
            scored.append((score, tool, tab, panel, commands, synonyms))
    scored.sort(key=lambda row: (-row[0], row[1]))
    return [
        {"tool": tool, "tab": tab, "panel": panel, "autocad_commands": commands.split(), "score": score}
        for score, tool, tab, panel, commands, _ in scored[:limit]
    ]


def as_json(descriptions: dict[str, str]) -> dict[str, Any]:
    """The catalogue as one document: tabs, then panels, then the tools in each panel."""
    tabs: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for tool, tab, panel, commands, synonyms in ENTRIES:
        tabs.setdefault(tab, {}).setdefault(panel, []).append({
            "tool": tool,
            "autocad_commands": commands.split(),
            "words": [p.strip() for p in synonyms.split(";") if p.strip()],
            "summary": descriptions.get(tool, "").split(". ")[0].strip(),
        })
    return {"schema": 1, "note": "Generated by tools/build_ribbon.py from server/shimmy_acad/ribbon.py. Do not edit.",
            "tabs": [{"tab": t, "panels": [{"panel": p, "tools": tools} for p, tools in panels.items()]}
                     for t, panels in tabs.items()]}
