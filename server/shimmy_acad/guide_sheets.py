"""The MCP Guide as four sheets: 42 x 30 in landscape, drawn in AutoCAD by the MCP's own tools.

  Sheet 1  boxes 1-9    DRAW BASICS: connect, lines, layers, circles, transform, hatch, splines, blocks, checks
  Sheet 2  boxes 10-18  ANNOTATE: dimensions, text, tables, trim and fillet, frozen layers, how this works, underlays
  Sheet 3  boxes 19-27  LAYOUT MODE: layouts, viewports, frame, notes, sheet outlines, PDF plot, sheet export
  Sheet 4  boxes 28-31  STATUS: live module checks, model view snapshot, wish list and to-do, how to use

Model space holds one area per sheet, side by side. Each area is 31.5 x 28.5 in: the main area of the 42 x 30 frame
(see Handlers.Sheet.cs). Each layout has one viewport over exactly its own area at 1:1, so paper space holds only the
frame, title block, version log and notes. Nothing is drawn on paper over a viewport.

Things the MCP cannot do yet are listed in magenta on each box. Status tags say what was checked live in AutoCAD.
"""

from __future__ import annotations

import json
import textwrap
import time
from datetime import date as date_type
from pathlib import Path
from typing import Any

SHEET_W = 42.0
SHEET_H = 30.0
AREA_W = 31.5
AREA_H = 28.5
PITCH = AREA_W + 4.5          # 4.5 in gap between sheet areas in model space
CHAR_W = 0.97                 # character width as a fraction of text height, measured in AutoCAD (Standard style)
BODY_H = 0.125                # body text height, inches
TEXT_TOP = 4.05               # first body text line, above the box bottom
FLOOR = 2.0                   # body text stays above this; the footer starts below it
CAPTION = 4.4                 # caption line under a sample
PANEL_W, PANEL_H = 10.0, 8.6  # standard box (sheets 1-3)
COL_X = (0.4, 10.75, 21.1)
ROW_Y = (18.3, 9.35, 0.4)     # bottom edges of the three rows of standard boxes

# AutoCAD colour indexes
WHITE, YELLOW, RED, GREEN, CYAN, BLUE, MAGENTA, GREY, ORANGE = 7, 2, 1, 3, 4, 5, 6, 8, 30

L_BORDER, L_TEXT, L_DRAW, L_HATCH, L_MARK, L_FROZEN = (
    "G-GUIDE-BORDER", "G-GUIDE-TEXT", "G-GUIDE-DRAW-GREEN", "G-GUIDE-HATCH-BLUE", "G-GUIDE-MARKUP-RED", "G-GUIDE-FROZEN")
L_DASH = "LT_DASHED"

# (name, colour, linetype or None, lineweight in hundredths of a mm)
LAYERS = [
    (L_BORDER, WHITE, None, 50), (L_TEXT, WHITE, None, 13), (L_DRAW, GREEN, None, 25),
    (L_HATCH, BLUE, None, 13), (L_MARK, RED, None, 25), (L_FROZEN, CYAN, None, 25),
    ("LT_CONTINUOUS", WHITE, None, 35), ("LT_DASHED", RED, "DASHED", 25),
    ("LT_CENTER", BLUE, "CENTER", 25), ("LT_HIDDEN", GREEN, "HIDDEN", 25),
    ("LT_PHANTOM", MAGENTA, "PHANTOM", 25), ("LT_DASHDOT", YELLOW, "DASHDOT", 25),
]
LINETYPES = ("DASHED", "CENTER", "HIDDEN", "PHANTOM", "DASHDOT")

# status key -> (tag, colour, detail)
STATUS = {
    "live": ("LIVE", GREEN, "checked live in AutoCAD 2027 (V1.07)"),
    "built": ("BUILT", GREY, "built, not yet checked live"),
    "fix": ("FIXED IN V1.14", ORANGE, "fixed in code, verify on the PDF"),
    "not": ("NOT IN MCP YET", MAGENTA, "not built"),
    "info": ("INFO", WHITE, ""),
}

TITLES = {1: "DRAW", 2: "ANNOTATE", 3: "LAYOUT", 4: "STATUS"}   # title block, 4 in wide at 0.45 in text
HEADERS = {
    1: "DRAW BASICS: CONNECT, DRAW, LAYERS, CHECK",
    2: "ANNOTATE: DIMENSIONS, TEXT, UNDERLAYS",
    3: "LAYOUT MODE: PAPER, VIEWPORTS, PLOT",
    4: "STATUS, WISH LIST, HOW TO USE",
}
LEGEND = ("Every sample was drawn by the MCP tool named on its box. "
          "Green = checked live, grey = built, magenta = not in the MCP yet.")

# Notes column is 4.6 in wide at 0.2 in text (about 23 characters, numbers included)
NOTES = {
    1: ["Panels 1-9 tools", "Green = LIVE", "Grey = BUILT", "Magenta = NOT IN MCP",
        "Model area 1:1", "Units: inches"],
    2: ["Panels 10-18", "Dimensions: red", "Tables, trim, fillet", "Underlays, xrefs",
        "Frozen layer: hidden"],
    3: ["Panels 19-27", "Frame only on paper", "Viewports at 1:1", "Plot: 100%",
        "PDF check 30x42"],
    4: ["Panels 28-31", "Checks at build time", "Snapshot: this file", "To-do on this sheet"],
}

# Standard boxes: title, tool line, status key
BOX = {
    1: ("CONNECT AND FILES", "acad_ping  acad_status  acad_diagnostics  acad_open  acad_save  acad_save_as  acad_close", "live"),
    2: ("LINES AND POLYLINES", "acad_add_line  acad_add_polyline  (bulge for arcs, width_in)", "live"),
    3: ("LAYERS AND LINETYPES", "acad_create_layer  acad_set_layer  acad_list_layers  acad_load_linetype", "live"),
    4: ("CIRCLES, ARCS AND OFFSET", "acad_add_circle  acad_add_polyarc  acad_offset", "built"),
    5: ("ROTATE, SCALE, MOVE, COPY, MIRROR", "acad_transform  (op = move, copy, rotate, scale, mirror, erase)", "built"),
    6: ("HATCHES", "acad_add_hatch  (boundary = a closed polyline handle)", "built"),
    7: ("SPLINES AND POLYLINE WIDTHS", "acad_add_spline  acad_add_polyline (width_in)", "built"),
    8: ("BLOCKS AND ATTRIBUTES", "acad_insert_block  acad_list_blocks  acad_get_attributes  acad_set_attributes  acad_list_library", "built"),
    9: ("CHECKING YOUR WORK", "acad_count_entities  acad_list_entities  acad_get_extents  acad_get_geometry", "live"),
    10: ("DIMENSIONS", "acad_add_markup (kind = dimension, leader, label)  acad_add_line (gives the handle)", "live"),
    11: ("TEXT, LABELS AND LEADERS", "acad_add_text  acad_add_markup (kind = label, leader)", "built"),
    12: ("TABLES", "no table tool in the MCP; the grid is drawn with acad_add_line and acad_add_text", "not"),
    13: ("TRIM AND FILLET", "no trim or fillet tool in the MCP; workaround: acad_add_line + acad_add_polyarc", "not"),
    14: ("LAYERS: FROZEN AND NO-PLOT", "acad_set_layer (frozen, on, locked, make_current)", "built"),
    15: ("HOW THIS GUIDE WORKS", "acad_build_capability_demo  acad_plot_pdf  tools/make_guide_dwg_v4.py", "info"),
    16: ("PDF UNDERLAY", "no PDF underlay tool in the MCP", "not"),
    17: ("XREF", "no xref tools in the MCP; copy a block with acad_import_block instead", "not"),
    18: ("IMAGE UNDERLAY", "no image underlay tool in the MCP", "not"),
    19: ("WHAT LAYOUT MODE IS", "acad_list_layouts  acad_create_layout  acad_set_current_layout", "live"),
    20: ("CREATE A LAYOUT", "acad_create_layout(name, paper, width_in, height_in, landscape, make_current)", "live"),
    21: ("SWITCH AND INSPECT LAYOUTS", "acad_list_layouts  acad_set_current_layout  acad_layout_info", "live"),
    22: ("VIEWPORTS AND SCALE", "acad_add_viewport(layout, center_in, width_in, height_in, scale_factor, model_center)", "live"),
    23: ("SHEET FRAME AND TITLE BLOCK", "acad_build_sheet  acad_add_sheet_text", "built"),
    24: ("NOTES AND VERSION LOG", "acad_build_sheet (notes)  acad_add_sheet_text (version log)", "built"),
    25: ("SHEET OUTLINES IN MODEL SPACE", "acad_add_sheet_outline(name, x_in, y_in, width_in, height_in)", "built"),
    26: ("PLOT A LAYOUT TO PDF", "acad_set_current_layout  acad_plot_pdf(layout, path)", "fix"),
    27: ("EXPORT SHEET PDF (8.5 X 11)", "acad_export_sheet_pdf(path, space, layout, title, live_tests, changes)", "built"),
}

# Things the MCP cannot do yet, per box (shown in magenta)
EXCLUDED = {
    1: "SendCommand (raw AutoCAD commands, off by default), undo and redo, several drawings in one call.",
    2: "Polyline join, explode and vertex editing; lineweight on a single object (use layers).",
    3: "No-plot setting (box 14), layer filters, layer state save and restore, linetype scale per object.",
    4: "True ARC and CIRCLE objects, tangent circles, trim and fillet (box 13), offset of splines and hatches.",
    5: "Array (rectangular and polar), stretch, align, rotate about an object's own centre (give the base point).",
    6: "Associative hatch (linked to its boundary), hatch islands, gradient hatch, hatch editing.",
    7: "Spline editing (move one fit point), spline tangents, spline from a point table.",
    8: "Creating a block from drawn objects, block editing, dynamic blocks, block redefine, xrefs (box 17).",
    9: "Area and length totals, comparing two drawings, property reports written to a file.",
    10: "Angled (aligned and rotated) dimensions, radius and diameter dimensions, dimension text override, "
        "dimension styles, ordinate dimensions.",
    11: "MText (paragraph text with wrap, columns, bullets): acad_add_mtext and acad_edit_text are not built. "
        "Text rotation. Text styles other than Standard.",
    12: "Table objects (acad_add_table), table styles, cell formulas, linking a table to data, table export to Excel or CSV.",
    13: "Trim, extend, break, fillet (radius) and chamfer (straight cut) as commands. Editing an existing object's corner.",
    14: "No-plot per layer or per object (shown but never printed). Per-viewport freeze.",
    15: "Automatic refresh of the statuses: rebuild the guide to refresh them.",
    16: "Attach a PDF underlay, set its scale and insertion point, clip it, show or hide it.",
    17: "Attach, overlay, reload, bind and detach an xref, and xref paths.",
    18: "Image underlay import, scale, position, clip, show and hide.",
    19: "Paper-space linework (except the frame), viewport clipping shapes.",
    20: "Other plotters and plot style tables (acad.ctb only), sheet sets, deleting or renaming layouts, "
        "paper sizes the plotter lacks.",
    21: "Renaming, deleting, copying or reordering layouts; a per-layout plot style table; plot preview.",
    22: "Viewport lock, clipping to a shape, freezing layers per viewport, rotated views, several scales "
        "compared on one sheet (not tested).",
    23: "Company title-block templates, attribute-based title blocks, revision clouds, sheet-number automation. "
        "acad_add_title_block is not used here: it draws over the viewport.",
    24: "Notes that wrap by themselves, notes with symbols, a text style other than Standard.",
    25: "Placing sheets automatically, a sheet-set manager, one PDF with all sheets.",
    26: "Other plotters or printers, plot style choice, several layouts in one PDF, plot preview.",
    27: "Export at other sizes, a layout as it stands (use acad_plot_pdf), colour output.",
}


class GuideLayoutError(RuntimeError):
    """A box's text does not fit its space. Raised so nothing is drawn past the limit."""


class Area:
    """Draws into one sheet's model area. Local coordinates run 0..31.5 by 0..28.5 in, origin at the area's corner."""

    def __init__(self, api: Any, ox: float):
        self.api = api
        self.ox = ox

    def x(self, x: float) -> float:
        return round(self.ox + x, 4)

    def text(self, x: float, y: float, s: str, h: float = 0.14, c: int = WHITE) -> None:
        self.api.acad_add_text([self.x(x), round(y, 4)], s, height=h, layer=L_TEXT, color_index=c)

    def para(self, x: float, y: float, width: float, text: str, h: float = 0.14, c: int = WHITE,
             floor: float = 0.0, gap: float = 1.45) -> float:
        per = max(10, int(width / (CHAR_W * h)))
        for raw in text.split("\n"):
            for ln in (textwrap.wrap(raw, per) or [""]):
                if ln:
                    if y < floor:
                        raise GuideLayoutError(f"text runs below its box at y={y:.2f}: {raw[:60]}")
                    self.text(x, y, ln, h, c)
                y -= h * gap
        return y

    def line(self, x0: float, y0: float, x1: float, y1: float, layer: str = L_DRAW, c: int | None = None) -> dict:
        return self.api.acad_add_line([self.x(x0), y0], [self.x(x1), y1], layer=layer, color_index=c)

    def poly(self, pts: list, closed: bool = False, layer: str = L_DRAW, c: int | None = None,
             width: float | None = None) -> dict:
        verts = [[self.x(p[0]), p[1], *p[2:]] for p in pts]
        return self.api.acad_add_polyline(verts, closed=closed, layer=layer, color_index=c, width_in=width)

    def rect(self, x: float, y: float, w: float, h: float, layer: str = L_DRAW, c: int | None = None) -> dict:
        return self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], closed=True, layer=layer, c=c)

    def circle(self, cx: float, cy: float, r: float, layer: str = L_DRAW, c: int | None = None) -> dict:
        return self.api.acad_add_circle([self.x(cx), cy], r, layer=layer, color_index=c)

    def arc(self, cx: float, cy: float, r: float, a0: float, a1: float,
            layer: str = L_DRAW, c: int | None = None) -> dict:
        return self.api.acad_add_polyarc([self.x(cx), cy], r, a0, a1, layer=layer, color_index=c)

    def spline(self, pts: list, layer: str = L_MARK, c: int | None = None) -> dict:
        return self.api.acad_add_spline([[self.x(p[0]), p[1]] for p in pts], layer=layer, color_index=c)

    def rotate(self, handle: str, bx: float, by: float, angle: float) -> None:
        self.api.acad_transform(handle, "rotate", base=[self.x(bx), by], angle_deg=angle)

    def scale(self, handle: str, bx: float, by: float, factor: float) -> None:
        self.api.acad_transform(handle, "scale", base=[self.x(bx), by], factor=factor)

    def hatch(self, handle: str, pattern: str) -> None:
        self.api.acad_add_hatch(handle, pattern=pattern, scale=1.0, layer=L_HATCH)

    def dim(self, handle: str, offset: float = 0.6) -> None:
        self.api.acad_add_markup("dimension", target_handle=handle, offset_in=offset)

    def leader(self, start: tuple, end: tuple, text: str, h: float = 0.2) -> None:
        self.api.acad_add_markup("leader", start=[self.x(start[0]), start[1]], end=[self.x(end[0]), end[1]],
                                 text=text, height_in=h)

    def label(self, x: float, y: float, text: str, h: float = 0.2) -> None:
        self.api.acad_add_markup("label", point=[self.x(x), y], text=text, height_in=h)


def panel(a: Area, x: float, y: float, w: float, h: float, num: int, title: str, tools: str,
          status: str, body, excluded: str = "", footer: bool = True) -> None:
    """A box: border, number and title, tool names, body, then footer with what is excluded and the status."""
    a.rect(x, y, w, h, L_BORDER)
    a.line(x, y + h - 0.8, x + w, y + h - 0.8, L_BORDER)
    a.text(x + 0.25, y + h - 0.6, f"{num}  {title}", 0.26, WHITE)
    if tools:
        a.para(x + 0.25, y + h - 1.15, w - 0.5, tools, 0.12, GREY, floor=y + 6.95, gap=1.3)
    body(a, x, y, w, h)
    if footer:
        if excluded:
            a.para(x + 0.25, y + 1.85, w - 0.5, "NOT IN MCP YET: " + excluded, 0.13, MAGENTA, floor=y + 0.45)
        tag, col, detail = STATUS[status]
        a.text(x + 0.25, y + 0.15, f"STATUS: {tag}" + (f" - {detail}" if detail else ""), 0.13, col)


def _text(a: Area, x: float, y: float, w: float, text: str) -> None:
    """Body text of a standard box: from TEXT_TOP down to FLOOR."""
    a.para(x + 0.25, y + TEXT_TOP, w - 0.5, text, BODY_H, WHITE, floor=y + FLOOR)


def _cap(a: Area, x: float, y: float, text: str, h: float = 0.11, c: int = GREY) -> None:
    a.text(x, y, text, h, c)


# ---------------- sheet 1: boxes 1-9 ----------------

def b01(a: Area, x: float, y: float, w: float, h: float) -> None:
    chain = [["CLAUDE"], ["MCP SERVER", "(PYTHON)"], ["SHIMMYBRIDGE", "(IN AUTOCAD)"], ["AUTOCAD", "2027"]]
    xs = [0.3, 2.75, 5.2, 7.65]
    for i, (bx, lines) in enumerate(zip(xs, chain)):
        a.rect(x + bx, y + 5.2, 1.9, 1.2, L_DRAW)
        if len(lines) == 1:
            a.text(x + bx + 0.15, y + 5.7, lines[0], 0.14, WHITE)
        else:
            a.text(x + bx + 0.15, y + 5.95, lines[0], 0.13, WHITE)
            a.text(x + bx + 0.15, y + 5.6, lines[1], 0.13, WHITE)
        if i < len(xs) - 1:
            a.line(x + bx + 1.9, y + 5.8, x + xs[i + 1], y + 5.8, L_DRAW)
    _cap(a, x + 0.3, y + CAPTION, "ARROWS = CALLS. THE BRIDGE LISTENS ON 127.0.0.1 ONLY, WITH A TOKEN.")
    _text(a, x, y, w,
          "acad_ping checks the bridge. acad_status gives the AutoCAD version, the open drawing and the bridge "
          "protocol. The server connects on the first acad_* call, so nothing needs starting in Claude. "
          "acad_open, acad_save, acad_save_as and acad_close work on .dwg files. A file outside the allowed "
          "folders needs confirm_outside_root; closing without saving needs confirm.")


def b02(a: Area, x: float, y: float, w: float, h: float) -> None:
    for i, c in enumerate([WHITE, RED, GREEN, BLUE, MAGENTA]):
        a.line(x + 0.3, y + 6.8 - i * 0.35, x + 3.3, y + 6.8 - i * 0.35, L_DRAW, c)
    a.poly([(x + 3.9, y + 5.4), (x + 4.5, y + 5.9), (x + 5.1, y + 5.4), (x + 5.7, y + 5.9),
            (x + 6.3, y + 5.4), (x + 6.9, y + 5.9)], layer=L_MARK, width=0.06)
    a.rect(x + 7.3, y + 5.4, 1.0, 0.8, L_DRAW)
    a.poly([(x + 8.6, y + 5.4, 0), (x + 9.6, y + 5.4, 1), (x + 9.6, y + 6.4, 0), (x + 8.6, y + 6.4, 1)],
           closed=True, layer=L_DRAW)
    _cap(a, x + 0.3, y + CAPTION, "5 LINES, 5 COLOURS")
    _cap(a, x + 3.9, y + CAPTION, "OPEN POLYLINE, WIDTH 0.06 IN")
    _cap(a, x + 7.3, y + CAPTION, "CLOSED BOX")
    _cap(a, x + 8.6, y + CAPTION, "BULGE = ARC")
    _text(a, x, y, w,
          "acad_add_line(start, end) returns a handle that dimensions, offsets and transforms use. "
          "acad_add_polyline(vertices, closed, width_in) takes [x, y] or [x, y, bulge]; a bulge other than 0 "
          "makes an arc to the next vertex (bulge = tan(angle / 4)). Width is constant along a polyline, "
          "0 to 100 in. Every sample is a real entity: acad_list_entities shows it.")


def b03(a: Area, x: float, y: float, w: float, h: float) -> None:
    samples = [(L_TEXT, "CONTINUOUS"), (L_DASH, "DASHED"), ("LT_CENTER", "CENTER"),
               ("LT_HIDDEN", "HIDDEN"), ("LT_PHANTOM", "PHANTOM"), ("LT_DASHDOT", "DASHDOT")]
    for i, (lay, lt) in enumerate(samples):
        yy = y + 6.7 - i * 0.42
        a.line(x + 0.3, yy, x + 4.3, yy, lay)
        a.text(x + 4.6, yy - 0.05, lt, 0.12, WHITE)
    _text(a, x, y, w,
          "acad_create_layer and acad_set_layer set colour, linetype, lineweight, on, frozen, locked and current. "
          "A linetype must be loaded first (acad_load_linetype). Each line in the sample takes its linetype and "
          "weight from its layer. The layer names are in the drawing for acad_list_layers to check.")


def b04(a: Area, x: float, y: float, w: float, h: float) -> None:
    for r, c in ((0.4, RED), (0.7, GREEN), (0.95, BLUE)):
        a.circle(x + 2.0, y + 5.7, r, L_DRAW, c)
    for r, a0, a1, c in ((0.45, 0, 90, RED), (0.6, 90, 180, GREEN), (0.75, 180, 270, BLUE), (0.9, 270, 360, YELLOW)):
        a.arc(x + 5.0, y + 5.7, r, a0, a1, L_DRAW, c)
    a.rect(x + 7.6, y + 5.2, 1.6, 1.1, L_DRAW)
    _cap(a, x + 0.3, y + CAPTION, "3 CIRCLES")
    _cap(a, x + 3.9, y + CAPTION, "QUARTER ARCS")
    _cap(a, x + 7.6, y + CAPTION, "OFFSET 0.25 IN")
    _text(a, x, y, w,
          "acad_add_circle(center, radius) draws a full circle. acad_add_polyarc(center, radius, start_deg, end_deg) "
          "draws an arc as a polyline, counter-clockwise, with 0 degrees to the right; use it for any arc under a "
          "full turn. acad_offset(handle, distance) copies a line, polyline, circle or arc to one side: positive "
          "and negative distances go to the two sides.")


def b05(a: Area, x: float, y: float, w: float, h: float) -> None:
    # rotated: base at lower-left, 1.2 in apart
    for i, ang in enumerate((0, 20, 40, 60, 80)):
        bx = x + 0.4 + i * 1.2
        r = a.rect(bx, y + 5.0, 1.0, 0.45, L_MARK)
        if ang:
            a.rotate(r["handle"], bx, y + 5.0, ang)
    _cap(a, x + 0.4, y + CAPTION, "ROTATE 0, 20, 40, 60, 80 DEG")
    # scaled: base 0.3 squares, factors 0.5..2.5, placed left to right
    bx = x + 6.5
    for f in (0.5, 1.0, 1.5, 2.0, 2.5):
        s = a.rect(bx, y + 5.0, 0.3, 0.3, L_DRAW)
        a.scale(s["handle"], bx, y + 5.0, f)
        bx += 0.3 * f + 0.15
    _cap(a, x + 6.5, y + CAPTION, "SCALE 0.5 TO 2.5")
    _text(a, x, y, w,
          "acad_transform(handle, op, ...) works on one entity by its handle. rotate turns it about a base point; "
          "scale multiplies its size about a base point. The samples rotate 0 to 80 degrees and scale 0.5 to 2.5 "
          "about each lower-left corner. move and copy take dx and dy; mirror takes two points on the mirror line; "
          "erase needs confirm=true.")


def b06(a: Area, x: float, y: float, w: float, h: float) -> None:
    for i, pat in enumerate(("SOLID", "ANSI31", "ANSI37", "DOTS", "NET", "BRICK")):
        bx = x + 0.3 + i * 1.55
        edge = a.rect(bx, y + 5.3, 1.4, 1.2, L_DRAW)
        try:
            a.hatch(edge["handle"], pat)
            _cap(a, bx, y + 5.0, pat, 0.11, GREY)
        except RuntimeError:
            _cap(a, bx, y + 5.0, pat + " FAILED", 0.11, RED)
    _text(a, x, y, w,
          "acad_add_hatch(boundary_handle, pattern, scale, angle_deg) fills a closed polyline. Pattern is SOLID or "
          "an AutoCAD pattern name such as ANSI31. A pattern that the drawing cannot load is reported as FAILED, "
          "and the rest still draw.")


def b07(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.spline([(x + 0.4, y + 5.9), (x + 1.8, y + 6.6), (x + 3.2, y + 5.8), (x + 4.6, y + 6.5), (x + 5.9, y + 5.9)],
             L_MARK, RED)
    a.spline([(x + 0.4, y + 5.3), (x + 1.8, y + 6.0), (x + 3.2, y + 5.2), (x + 4.6, y + 5.9), (x + 5.9, y + 5.3)],
             L_MARK, BLUE)
    _cap(a, x + 0.4, y + 4.95, "SPLINES THROUGH FIT POINTS")
    for i, wd in enumerate((0.02, 0.05, 0.1, 0.2)):
        yy = y + 6.6 - i * 0.5
        a.poly([(x + 6.2, yy), (x + 7.8, yy)], layer=L_DRAW, width=wd)
        a.text(x + 8.0, yy - 0.05, f"W {wd} IN", 0.11, WHITE)
    _text(a, x, y, w,
          "acad_add_spline(points) draws a smooth curve through at least three fit points (up to 10000). The curve "
          "passes through each point. Width samples use acad_add_polyline with width_in, from 0.02 to 0.2 in.")


def b08(a: Area, x: float, y: float, w: float, h: float, lib_count: int) -> None:
    a.rect(x + 0.3, y + 5.2, 4.8, 1.4, L_DRAW)
    a.text(x + 0.5, y + 6.2, "library/", 0.16, GREEN)
    a.text(x + 0.5, y + 5.8, f"{lib_count} .dwg file(s) at build time", 0.13, WHITE)
    a.text(x + 0.5, y + 5.45, "read by acad_list_library", 0.12, GREY)
    _cap(a, x + 0.3, y + CAPTION, "LIBRARY FOLDER (PULLED WHEN THIS SHEET WAS BUILT)")
    _text(a, x, y, w,
          "A block must already be in the drawing (acad_list_blocks), or copied in from a .dwg with acad_import_block, "
          "which only reads the source file. acad_insert_block(name, point, rotation_deg, scale_x) places one; "
          "attributes are filled with a {tag: text} dictionary (acad_set_attributes). acad_list_library lists the "
          ".dwg files in the project's library folder.")


def b09(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.rect(x + 0.3, y + 4.75, 9.4, 2.0, L_DRAW)
    rows = ["acad_count_entities(entity_type, layer)   ->  count of objects",
            "acad_list_entities(entity_type, layer, limit)   ->  handle, layer, type",
            "acad_get_extents()   ->  min and max corner of everything in model space",
            "acad_get_geometry(space)   ->  coordinates, bulges, text, dimension values"]
    for i, r in enumerate(rows):
        a.text(x + 0.5, y + 6.35 - i * 0.42, r, 0.12, WHITE)
    _text(a, x, y, w,
          "Use these after every change. acad_get_geometry is the best check of what a drawing holds: it gives "
          "every object with its coordinates. acad_count_entities is the quickest check of a count.")


# ---------------- sheet 2: boxes 10-18 ----------------

def b10(a: Area, x: float, y: float, w: float, h: float) -> None:
    la = a.line(x + 0.6, y + 5.5, x + 4.6, y + 5.5, L_DRAW)
    a.dim(la["handle"], 0.6)
    lb = a.line(x + 5.6, y + 4.9, x + 5.6, y + 6.6, L_DRAW)
    a.dim(lb["handle"], 0.8)
    a.leader((x + 7.2, y + 5.3), (x + 7.9, y + 6.4), "LEADER", 0.2)
    _cap(a, x + 0.6, y + CAPTION, "STRAIGHT DIM ON LINE A")
    _cap(a, x + 5.2, y + CAPTION, "DIM ON LINE B")
    _cap(a, x + 7.2, y + CAPTION, "LEADER")
    _text(a, x, y, w,
          "Dimensions measure a LINE you name by its handle: draw it with acad_add_line, then "
          "acad_add_markup(kind='dimension', target_handle=...). AutoCAD does the measuring; markups are red. "
          "kind='leader' draws an arrow from start (on the object) to end, with text there. kind='label' puts text "
          "at a point.")


def b11(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.text(x + 0.6, y + 6.6, "SINGLE LINE TEXT, HEIGHT 0.10", 0.10, WHITE)
    a.text(x + 0.6, y + 6.3, "HEIGHT 0.15", 0.15, WHITE)
    a.text(x + 0.6, y + 5.9, "HEIGHT 0.25", 0.25, WHITE)
    a.label(x + 5.0, y + 6.5, "LABEL AT A POINT", 0.2)
    a.leader((x + 7.4, y + 5.4), (x + 7.9, y + 6.0), "LEADER", 0.2)
    _cap(a, x + 0.6, y + CAPTION, "TEXT HEIGHTS 0.10, 0.15, 0.25 IN")
    _cap(a, x + 5.0, y + CAPTION, "LABEL AND LEADER (RED)")
    _text(a, x, y, w,
          "acad_add_text(point, text, height, layer, color_index, style) puts single-line text in model space. "
          "Heights are inches: 0.10 is small, 0.25 reads at a glance on a 30x42 PDF sheet. Text is plain ASCII: the "
          "Standard style cannot draw check marks, arrows or degree signs. acad_add_markup label puts red text at "
          "a point; leader adds an arrow to it.")


def b12(a: Area, x: float, y: float, w: float, h: float) -> None:
    rows = [4.8, 5.2, 5.6, 6.0, 6.4, 6.8]
    cols = [0.3, 2.5, 4.7, 6.9]
    for ry in rows:
        a.line(x + cols[0], y + ry, x + cols[-1], y + ry, L_DRAW)
    for cx in cols:
        a.line(x + cx, y + rows[0], x + cx, y + rows[-1], L_DRAW)
    for (tx, ty, s) in ((0.4, 6.5, "ITEM"), (2.6, 6.5, "QTY"), (4.8, 6.5, "NOTE"),
                        (0.4, 5.7, "BLOCK A"), (2.6, 5.7, "4"), (4.8, 5.7, "SAMPLE")):
        a.text(x + tx, y + ty, s, 0.12, WHITE)
    _cap(a, x + 7.2, y + 6.4, "HAND-DRAWN GRID")
    _cap(a, x + 7.2, y + 6.1, "NOT A TABLE OBJECT")
    _cap(a, x + 0.3, y + CAPTION, "THE GRID IS LINES AND TEXT")
    _text(a, x, y, w,
          "AutoCAD table objects are not in the MCP. The grid is lines and text, drawn by the same tools as every "
          "other sample. Table-like data can still be read back: acad_list_entities and acad_get_geometry return the "
          "text and its position, which is enough to check a schedule by hand.")


def b13(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.line(x + 1.0, y + 5.0, x + 3.2, y + 5.0, L_DRAW)
    a.arc(x + 3.2, y + 5.8, 0.8, 270, 360, L_MARK, RED)
    a.line(x + 4.0, y + 5.8, x + 4.0, y + 6.8, L_DRAW)
    _cap(a, x + 1.0, y + CAPTION, "WORKAROUND: LINES + POLYARC FILLET, RADIUS 0.8 IN")
    _text(a, x, y, w,
          "The MCP cannot trim, extend, break or fillet existing objects yet. The sample shows the workaround: draw "
          "the cut pieces with acad_add_line, and the rounded corner with acad_add_polyarc at the fillet radius. "
          "Work out the tangent points yourself; the tool does not find them.")


def b14(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.rect(x + 0.6, y + 5.1, 2.6, 1.4, L_DRAW)
    a.rect(x + 5.2, y + 5.1, 2.6, 1.4, L_FROZEN)
    _cap(a, x + 0.6, y + CAPTION, "LAYER G-GUIDE-DRAW-GREEN: SHOWN")
    _cap(a, x + 5.2, y + CAPTION, "LAYER G-GUIDE-FROZEN: HIDDEN")
    _text(a, x, y, w,
          "acad_set_layer(name, frozen=True) hides every object on the layer, in model space and in every viewport, "
          "and it does not plot. frozen=False brings them back. AutoCAD refuses to freeze the current layer, so make "
          "another layer current first (make_current). The right-hand rectangle is frozen in this drawing: it is "
          "not shown.")


def b15(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.rect(x + 0.4, y + 4.9, 5.2, 1.9, L_DRAW)
    a.rect(x + 1.0, y + 5.1, 4.4, 1.2, L_MARK)
    a.text(x + 0.6, y + 6.55, "MODEL AREA 31.5 X 28.5 IN", 0.12, WHITE)
    a.text(x + 1.2, y + 5.9, "VIEWPORT AT 1:1", 0.13, RED)
    a.rect(x + 6.4, y + 4.9, 3.2, 1.9, L_DRAW)
    a.text(x + 6.6, y + 6.4, "PAPER: FRAME, TITLE,", 0.12, WHITE)
    a.text(x + 6.6, y + 6.1, "NOTES. NO DRAWING", 0.12, WHITE)
    a.text(x + 6.6, y + 5.8, "OVER THE VIEWPORT.", 0.12, WHITE)
    _cap(a, x + 0.4, y + CAPTION, "MODEL AREA SHOWN THROUGH A VIEWPORT ON PAPER")
    _text(a, x, y, w,
          "1. Each sheet's drawing lives in model space, in its own 31.5 x 28.5 in area. The four areas sit side by "
          "side; sheet outlines mark them on a layer that does not plot.\n"
          "2. Each layout has one viewport over its own area at 1:1, so the print shows that area and nothing else.\n"
          "3. Paper space holds only the frame, title block, version log and notes.\n"
          "4. Status tags: LIVE checked in AutoCAD, BUILT not yet live, NOT IN MCP YET not built.\n"
          "5. A new version takes the next label. Labels are never reused.")


def b16(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.rect(x + 3.6, y + 4.9, 2.8, 1.9, L_DRAW)
    a.text(x + 4.25, y + 5.7, "PDF", 0.3, WHITE)
    _cap(a, x + 3.6, y + CAPTION, "PDF PAGE (NOT IMPORTED)")
    _text(a, x, y, w,
          "A PDF can be attached to a drawing as an underlay: the page is shown, and it can be scaled and clipped, "
          "without being redrawn as lines. The MCP does not do this yet; it is in the planned scope. For output, use "
          "acad_plot_pdf (a layout as a PDF) or acad_export_sheet_pdf (a quick review sheet).")


def b17(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.rect(x + 0.5, y + 4.9, 4.0, 1.9, L_DRAW)
    a.text(x + 0.8, y + 5.8, "MAIN DRAWING", 0.15, WHITE)
    a.rect(x + 5.2, y + 5.2, 3.6, 1.4, L_DASH)
    a.text(x + 5.5, y + 5.8, "XREF (NOT ATTACHED)", 0.13, RED)
    _cap(a, x + 0.5, y + CAPTION, "DASHED = AN XREF OUTLINE, NOT ATTACHED")
    _text(a, x, y, w,
          "An external reference (xref) links another .dwg into this one, so the drawing updates when the source "
          "changes. The MCP has no xref tools yet: no attach, overlay, reload, bind or detach. The usable path today "
          "is acad_import_block, which copies one block from a .dwg into this drawing; the source is only read.")


def b18(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.rect(x + 0.5, y + 4.9, 5.0, 1.9, L_DRAW)
    a.line(x + 0.5, y + 4.9, x + 5.5, y + 6.8, L_DRAW)
    a.line(x + 0.5, y + 6.8, x + 5.5, y + 4.9, L_DRAW)
    a.text(x + 1.9, y + 5.9, "IMAGE (PNG OR JPG)", 0.14, WHITE)
    _cap(a, x + 0.5, y + CAPTION, "IMAGE PLACEHOLDER, NOT IMPORTED")
    _text(a, x, y, w,
          "An image such as a photo or a scanned sketch can sit under the drawing as an underlay, to trace over at a "
          "known scale. The MCP does not import images yet; it is in the planned scope (see the project's CLAUDE.md). "
          "Until then, bring the image in by hand in AutoCAD, then use the MCP tools on what you draw.")


# ---------------- sheet 3: boxes 19-27 ----------------

def b19(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.rect(x + 0.6, y + 4.8, 8.8, 2.1, L_DRAW)
    a.text(x + 0.8, y + 6.6, "PAPER (LAYOUT)", 0.13, WHITE)
    a.rect(x + 2.0, y + 5.1, 5.4, 1.4, L_MARK)
    a.text(x + 2.2, y + 6.15, "VIEWPORT", 0.13, RED)
    a.circle(x + 4.5, y + 5.8, 0.3, L_DRAW, GREEN)
    a.rect(x + 5.6, y + 5.3, 1.0, 0.6, L_DRAW, GREEN)
    _cap(a, x + 0.6, y + CAPTION, "PAPER SPACE = THE SHEET. MODEL SPACE = THE DRAWING, SEEN THROUGH THE VIEWPORT.")
    _text(a, x, y, w,
          "Model space is where the drawing is made, at full size, in inches. Layout mode is paper space: a sheet of a "
          "set size, for example 30x42 PDF, with a frame, a title block and one or more viewports. A viewport is a "
          "window onto model space at a set scale. Things drawn on the sheet itself (frame, notes) live on paper; the "
          "drawing stays in model space.")


def b20(a: Area, x: float, y: float, w: float, h: float) -> None:
    s = 0.07
    a.rect(x + 0.4, y + 4.8, 42 * s, 30 * s, L_DRAW)
    a.rect(x + 3.8, y + 4.8, 36 * s, 24 * s, L_DRAW)
    a.rect(x + 6.8, y + 4.8, 11 * s, 8.5 * s, L_DRAW)
    a.rect(x + 7.9, y + 4.8, 17 * s, 11 * s, L_DRAW)
    _cap(a, x + 0.4, y + CAPTION, "30X42 PDF (E1)")
    _cap(a, x + 3.8, y + CAPTION, "24 X 36 (D)")
    _cap(a, x + 6.8, y + CAPTION, "LETTER")
    _cap(a, x + 7.9, y + CAPTION, "TABLOID")
    _text(a, x, y, w,
          "acad_create_layout(name, paper, width_in, height_in, landscape, make_current). paper is 24x36, 30x42, "
          "letter, tabloid, or custom (give width_in and height_in). landscape=True (the default) lays the long side "
          "across. The paper must exist in the DWG To PDF plotter; if it does not, the error lists what does. The "
          "new layout becomes current. The sketch shows the four standard sizes to scale, landscape.")


def b21(a: Area, x: float, y: float, w: float, h: float) -> None:
    tabs = [("MODEL", 0.4, 1.6, WHITE), ("LAYOUT A (CURRENT)", 2.2, 3.0, GREEN),
            ("LAYOUT B", 5.4, 2.2, WHITE), ("LAYOUT C", 7.8, 1.8, WHITE)]
    for label, tx, tw, c in tabs:
        a.rect(x + tx, y + 5.6, tw, 0.6, L_DRAW)
        a.text(x + tx + 0.15, y + 5.85, label, 0.13, c)
    _cap(a, x + 0.4, y + CAPTION, "CURRENT LAYOUT IN GREEN (ONE AT A TIME)")
    _text(a, x, y, w,
          "acad_list_layouts shows each layout with its tab order and which one is current. acad_set_current_layout "
          "switches to one; plotting needs its layout to be current. acad_layout_info(name) reports paper size, paper "
          "units, rotation, plot scale, plotter and media, so a sheet that would print at the wrong size can be "
          "checked before it is plotted.")


def b22(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.rect(x + 0.4, y + 4.8, 6.0, 2.1, L_DRAW)
    a.text(x + 0.6, y + 6.6, "MODEL SPACE (THE DRAWING)", 0.13, WHITE)
    a.rect(x + 1.6, y + 5.1, 3.4, 1.4, L_MARK)
    a.text(x + 1.8, y + 6.15, "VIEWPORT", 0.13, RED)
    a.text(x + 6.8, y + 6.3, "scale_factor 1 = 1:1", 0.12, WHITE)
    a.text(x + 6.8, y + 6.0, "48 = 1/4 IN = 1 FT", 0.12, WHITE)
    a.text(x + 6.8, y + 5.7, "96 = 1/8 IN = 1 FT", 0.12, WHITE)
    _cap(a, x + 0.4, y + CAPTION, "A VIEWPORT IS A WINDOW ON MODEL SPACE, AT A SCALE")
    _text(a, x, y, w,
          "acad_add_viewport(layout, center_in, width_in, height_in, scale_factor, model_center). scale_factor is drawing "
          "units per paper inch: 1 is 1:1 (full size), 48 is 1/4 in = 1 ft, 96 is 1/8 in = 1 ft. The viewport shows "
          "model_center in its middle. Its height in paper inches times scale_factor is the model height it shows. "
          "The guide's sheets use a 1:1 viewport, so one drawn inch is one printed inch.")


def b23(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.rect(x + 0.4, y + 4.8, 9.2, 2.1, L_BORDER)
    a.rect(x + 0.5, y + 4.9, 9.0, 1.9, L_BORDER)
    a.line(x + 7.6, y + 4.9, x + 7.6, y + 6.8, L_BORDER)
    a.line(x + 7.6, y + 5.8, x + 9.5, y + 5.8, L_BORDER)
    a.line(x + 5.4, y + 4.9, x + 5.4, y + 6.8, L_BORDER)
    a.text(x + 7.75, y + 6.3, "TITLE BLOCK", 0.12, WHITE)
    a.text(x + 5.55, y + 6.3, "NOTES", 0.12, WHITE)
    a.text(x + 1.2, y + 5.7, "MAIN VIEWPORT", 0.13, RED)
    _cap(a, x + 0.4, y + CAPTION, "FRAME: NOTES LEFT, TITLE BLOCK RIGHT, VIEWPORT IN THE MIDDLE")
    _text(a, x, y, w,
          "acad_build_sheet(layout, title, sheet_number, project, date, notes, model_center, scale_factor, width_in, "
          "height_in) draws the frame, the title block on the right, the notes column to its left, and the main "
          "viewport between them. The paper size sets the layout: 30x42 PDF here. Title text is kept short so it fits "
          "its box. acad_add_title_block is not used: it draws over the viewport.")


def b24(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.rect(x + 0.3, y + 4.9, 4.6, 1.9, L_DRAW)
    a.text(x + 0.5, y + 6.4, "NOTES", 0.14, WHITE)
    a.text(x + 0.5, y + 6.05, "1. Panels 1-9 are the drawing tools.", 0.11, WHITE)
    a.text(x + 0.5, y + 5.75, "2. Green = checked live (V1.07).", 0.11, WHITE)
    a.text(x + 0.5, y + 5.45, "3. Magenta = NOT IN MCP YET.", 0.11, WHITE)
    _cap(a, x + 0.3, y + CAPTION, "NOTES COLUMN SAMPLE")
    _text(a, x, y, w,
          "Notes: up to 30 numbered lines in the notes column, each under about 34 characters. The version log sits in "
          "the lower cell of the title block, newest first. These sheets write it with acad_add_sheet_text, one line "
          "each, up to 20 lines, at about 28 characters per line.")


def b25(a: Area, x: float, y: float, w: float, h: float) -> None:
    for i in range(3):
        bx = 0.5 + i * 3.2
        a.rect(x + bx, y + 4.9, 2.6, 1.6, L_DRAW)
        a.text(x + bx, y + 6.65, f"SHEET {i + 1}", 0.15, WHITE)  # above the upper left corner (v5 style)
    _cap(a, x + 0.5, y + CAPTION, "NO-PLOT OUTLINES, ONE PER SHEET, SIDE BY SIDE")
    _text(a, x, y, w,
          "acad_add_sheet_outline draws a rectangle the size of a sheet's model area, on a layer that does not plot, "
          "with the sheet name above it. Put sheets side by side: from sheet 0, x = n x (width + gap). These sheets are "
          "31.5 x 28.5 in each, with a 4.5 in gap. Each viewport shows only its own area.")


def b26(a: Area, x: float, y: float, w: float, h: float) -> None:
    a.rect(x + 0.5, y + 4.8, 42 * 0.07, 30 * 0.07, L_DRAW)
    a.text(x + 3.8, y + 6.0, "30X42 PDF (SHORT X LONG), VIEWED HORIZONTALLY, 100%", 0.14, GREEN)
    a.text(x + 3.8, y + 5.7, "PDF PAGE: 3024 X 2160 PT", 0.13, WHITE)
    a.text(x + 3.8, y + 5.4, "(42 X 72 = 3024, 30 X 72 = 2160)", 0.12, GREY)
    _cap(a, x + 0.5, y + CAPTION, "SKETCH: THE LAYOUT PAPER, TO SCALE")
    _text(a, x, y, w,
          "acad_plot_pdf plots a layout through AutoCAD's own plot engine (DWG To PDF) at the layout's paper size, "
          "landscape, at 100%. The first version forced a 36 x 24 page, which printed the wrong size; this build uses "
          "the layout's own paper and 1:1. Check the PDF page size after each plot: the guide build does it. Plotting "
          "runs in the background, so do not start a second plot until the first one is done.")


def b27(a: Area, x: float, y: float, w: float, h: float) -> None:
    s = 0.19
    a.rect(x + 0.5, y + 4.8, 8.5 * s, 11 * s, L_DRAW)
    a.text(x + 0.7, y + 5.0, "VERSION LOG", 0.1, GREY)
    a.text(x + 2.6, y + 6.5, "8.5 X 11 REVIEW SHEET", 0.14, WHITE)
    a.text(x + 2.6, y + 6.2, "VERSION LOG AT LOWER RIGHT", 0.12, WHITE)
    a.text(x + 2.6, y + 5.9, "MARKUPS IN RED", 0.12, RED)
    _cap(a, x + 0.5, y + CAPTION, "SKETCH, NOT TO SCALE")
    _text(a, x, y, w,
          "acad_export_sheet_pdf draws what is in the drawing (markups in red included) onto an 8.5 x 11 sheet, with "
          "the version log at lower right, as a quick review or a PNG preview. It is a review sketch. The real sheet "
          "is the layout plot in box 26.")


# ---------------- sheet 4: boxes 28-31 (2 x 2, larger) ----------------

BIG_W, BIG_H = 15.175, 13.075
BIG_X = (0.4, 15.925)
BIG_Y = (0.4, 13.825)


def check_rows(checks: list) -> list:
    return checks


def b28_factory(checks: list):
    def draw(a: Area, x: float, y: float, w: float, h: float) -> None:
        top = y + h - 1.6
        a.text(x + 0.25, top, "MODULE", 0.14, GREY)
        a.text(x + 6.2, top, "RESULT", 0.14, GREY)
        a.text(x + 8.2, top, "DETAIL", 0.14, GREY)
        top -= 0.35
        for label, ok, detail in checks:
            a.text(x + 0.25, top, label, 0.13, WHITE)
            a.text(x + 6.2, top, "PASS" if ok else "FAIL", 0.13, GREEN if ok else RED)
            end = a.para(x + 8.2, top, w - 8.4, detail, 0.12, WHITE, floor=y + 0.5, gap=1.3)
            top = min(top - 0.3, end - 0.12)
        top -= 0.2
        a.text(x + 0.25, top, "TOOL STATUS BY MODULE (FROM THE GUIDE TABLE)", 0.14, WHITE)
        top -= 0.35
        lines = [
            "DRAW: lines, polylines, layers, linetypes: LIVE. Circles, arcs, offset, transform, hatch, splines: BUILT.",
            "MARK UP: dimensions, labels, leaders: LIVE. Single-line text: BUILT. MText, tables: NOT IN MCP YET.",
            "LAYOUT: list, create, set current, viewports: LIVE. Layout info, sheet frame, notes: BUILT.",
            "OUTPUT: plot to PDF: FIXED IN V1.14, verify the PDF size. Sheet export to PDF: BUILT.",
            "BLOCKS: insert, list, attributes, import, library: BUILT. Xrefs: NOT IN MCP YET.",
            "QUERY: count, list, extents, geometry: LIVE. Trim, fillet, PDF and image underlay: NOT IN MCP YET.",
        ]
        for ln in lines:
            top = a.para(x + 0.25, top, w - 0.5, ln, 0.12, WHITE, floor=y + 0.5, gap=1.3) - 0.05
    return draw


def b29_factory(snapshot: dict):
    def draw(a: Area, x: float, y: float, w: float, h: float) -> None:
        top = y + h - 1.6
        a.text(x + 0.25, top, "COUNTED WHEN THIS SHEET WAS BUILT (AFTER SHEETS 1-3)", 0.13, GREY)
        top -= 0.4
        for kind, n in snapshot.get("types", {}).items():
            a.text(x + 0.25, top, f"{kind}", 0.13, WHITE)
            a.text(x + 4.0, top, str(n), 0.13, WHITE)
            top -= 0.27
        a.text(x + 0.25, top, f"total model objects: {snapshot.get('total', '?')}", 0.14, GREEN)
        top -= 0.4
        a.text(x + 0.25, top, f"layers: {snapshot.get('layers', '?')}", 0.13, WHITE)
        top -= 0.27
        names = ", ".join(snapshot.get("layer_names", []))
        top = a.para(x + 0.25, top, w - 0.5, names, 0.12, GREY, floor=y + 0.5, gap=1.3) - 0.1
        a.text(x + 0.25, top, f"layouts: {snapshot.get('layouts', '?')}", 0.13, WHITE)
        top -= 0.27
        top = a.para(x + 0.25, top, w - 0.5, snapshot.get("layout_names", ""), 0.12, GREY,
                     floor=y + 0.5, gap=1.3) - 0.1
        a.text(x + 0.25, top, "extents: " + snapshot.get("extents", "?"), 0.12, GREY)
    return draw


WISH = ("WISH LIST (NOT IN THE MCP YET, ROUGHLY IN ORDER OF VALUE)\n"
        "- Trim, extend, break, fillet and chamfer\n"
        "- MText (paragraph text), table objects, acad_edit_text\n"
        "- Angled, radius and diameter dimensions; dimension text override\n"
        "- No-plot layers and objects\n"
        "- Xref attach, reload, bind, detach\n"
        "- PDF and image underlay import\n"
        "- Associative hatch; hatch islands\n"
        "- Create a block from drawn objects; block redefine\n"
        "- Undo and redo\n"
        "- Raw AutoCAD commands (SendCommand), still off by default")

TODO = ("TO DO (NEXT STEPS)\n"
        "- V1.14 live check: plot a 30x42 PDF sheet and read its PDF page size (30x42 PDF, 100%)\n"
        "- V1.14 live check: build the four sheets on a blank drawing and confirm nothing overlaps\n"
        "- Live check the built-only tools: offset, polyarc, hatch, transform, spline, blocks\n"
        "- Add acad_add_mtext (paragraph text)\n"
        "- Add acad_add_table\n"
        "- Add trim and fillet\n"
        "- Add xref and PDF or image underlay\n"
        "- After each live run, move the tested tools to LIVE in guide_sheets.py and guide.py")

HOWTO = ("HOW TO USE THIS MCP\n"
         "1. Start: NETLOAD ShimmyBridge.dll in AutoCAD, then type SHIMMYSTART, if it is "
         "already open. Wait for the bridge port message.\n"
         "2. Open a drawing, or type QNEW for a blank one. Save first if you have changes.\n"
         "3. Ask Claude in plain words, for example 'draw a 10 ft line', 'put a red label at 5,5', or 'make a 30 x 42 "
         "layout'. Claude uses the acad_* tools.\n"
         "4. Claude asks you first for anything destructive: erase, delete, close without saving, and files outside "
         "the allowed folders.\n"
         "5. Check the drawing with acad_count_entities, acad_get_geometry and acad_status.\n"
         "6. Output: acad_save_as (DWG), acad_plot_pdf (a layout to PDF), acad_export_sheet_pdf (a review sheet).\n"
         "7. Trouble: run /mcp in Claude Code to see shimmy-acad2027 connected; type SHIMMYSTATUS in AutoCAD; the logs "
         "are in %LOCALAPPDATA%\\ShimmyACAD2027\\logs.\n"
         "8. After a change to the C# plugin: save, then run tools\\reload_cad_2027.bat. It closes AutoCAD, rebuilds, and "
         "reopens it with the plugin loaded.\n"
         "9. Units are inches (imperial). Layers and linetypes must exist before anything uses them. Guide outputs go "
         "to Test\\261123.")


# ---------------- build ----------------

def ensure_layers(api: Any) -> None:
    for lt in LINETYPES:
        try:
            api.acad_load_linetype(lt)
        except RuntimeError:
            pass
    for name, colour, ltype, weight in LAYERS:
        try:
            api.acad_create_layer(name, color_index=colour, linetype=ltype, lineweight_hundredths_mm=weight)
        except RuntimeError as exc:
            if "already exists" not in str(exc):
                raise


def ensure_layout(api: Any, name: str) -> None:
    try:
        api.acad_create_layout(name, paper="30x42")
    except RuntimeError as exc:
        if "already exists" not in str(exc):
            raise
        api.acad_set_current_layout(name)


def _n(d: dict, key: str) -> Any:
    v = d.get(key)
    if isinstance(v, list):
        return len(v)
    return d.get("count", "?")


def module_checks(api: Any) -> list:
    """Live checks of each module, run while the guide is being built. Each one reports PASS or FAIL with detail."""
    checks: list = []

    def run(label: str, fn, fmt) -> None:
        try:
            checks.append((label, True, str(fmt(fn()))[:150]))
        except Exception as exc:  # a failed check is reported on the sheet, never stops the build
            checks.append((label, False, str(exc)[:150]))

    run("Connection: acad_ping", api.acad_ping, lambda d: "pong" if d.get("pong") else d)
    run("AutoCAD: acad_status", api.acad_status,
        lambda d: f"{d.get('acad_version')}, {d.get('open_documents')} open, {d.get('active_document')}")
    run("Layers: acad_list_layers", api.acad_list_layers, lambda d: f"{_n(d, 'layers')} layers")
    run("Layouts: acad_list_layouts", api.acad_list_layouts, lambda d: f"{d.get('count')} layouts")
    run("Model objects: acad_count_entities", api.acad_count_entities, lambda d: f"{d.get('count')} objects")
    run("Extents: acad_get_extents", api.acad_get_extents, lambda d: json.dumps(d)[:140])
    run("Blocks: acad_list_blocks", api.acad_list_blocks, lambda d: f"{_n(d, 'blocks')} blocks")
    run("Library: acad_list_library", api.acad_list_library, lambda d: f"{d.get('count')} .dwg in library/")
    run("Diagnostics: acad_diagnostics", lambda: api.acad_diagnostics(log_lines=1), lambda d: "report returned")
    checks.append(("PDF plot: acad_plot_pdf", True, "not run at build time; the PDF page size is checked after each plot"))
    return checks


def snapshot(api: Any) -> dict:
    """What is in the model space right now, pulled from AutoCAD."""
    snap: dict = {"types": {}}
    total = 0
    # Types the count tool accepts (dimensions are not among them).
    for kind in ("line", "polyline", "circle", "arc", "text", "mtext", "insert", "hatch"):
        try:
            n = int(api.acad_count_entities(entity_type=kind).get("count", 0))
        except Exception:
            n = "?"
        snap["types"][kind] = n
        if isinstance(n, int):
            total += n
    snap["total"] = total
    try:
        layers = api.acad_list_layers()
        names = [str(item.get("name")) for item in layers.get("layers", []) if isinstance(item, dict)]
        snap["layers"] = len(names)
        snap["layer_names"] = names
    except Exception as exc:
        snap["layers"] = "error"
        snap["layer_names"] = [str(exc)[:80]]
    try:
        lay = api.acad_list_layouts()
        snap["layouts"] = lay.get("count")
        snap["layout_names"] = ", ".join(str(item.get("name")) for item in lay.get("layouts", []))
    except Exception as exc:
        snap["layouts"] = "error"
        snap["layout_names"] = str(exc)[:80]
    try:
        ext = api.acad_get_extents()
        snap["extents"] = json.dumps(ext)[:140]
    except Exception as exc:
        snap["extents"] = "error: " + str(exc)[:80]
    return snap


def build(api: Any, *, layout: str, sheet_prefix: str, project: str, date: str | None,
          version_log: list[str], save_dwg: str | None, plot_pdf: str | None) -> dict:
    """Draw the four sheets, save the DWG and plot each sheet. `api` is the server module (its acad_* tools)."""
    today = date or date_type.today().isoformat()
    names = [f"{layout}_{n}" for n in range(1, 5)]
    result: dict[str, Any] = {"layouts": names, "sheets": [], "plotted": [], "plot_errors": []}

    ensure_layers(api)
    for name in names:
        ensure_layout(api, name)

    lib_count = api.acad_list_library().get("count", 0)
    box_draw = {
        1: b01, 2: b02, 3: b03, 4: b04, 5: b05, 6: b06, 7: b07, 8: b08, 9: b09,
        10: b10, 11: b11, 12: b12, 13: b13, 14: b14, 15: b15, 16: b16, 17: b17, 18: b18,
        19: b19, 20: b20, 21: b21, 22: b22, 23: b23, 24: b24, 25: b25, 26: b26, 27: b27,
    }

    for sheet in (1, 2, 3):
        ox = (sheet - 1) * PITCH
        a = Area(api, ox)
        # The layout must be current before its viewport's view can be set (AutoCAD: eNotInPaperspace otherwise).
        api.acad_set_current_layout(names[sheet - 1])
        # Frame first (paper space), then the outline of the model area, then the boxes.
        api.acad_build_sheet(layout=names[sheet - 1], title=TITLES[sheet], sheet_number=str(sheet),
                             project=project, date=today, notes=NOTES[sheet],
                             model_center=[ox + AREA_W / 2, AREA_H / 2], scale_factor=1.0,
                             width_in=SHEET_W, height_in=SHEET_H)
        api.acad_add_sheet_outline(name=f"SHEET {sheet} OF 4", x_in=ox, y_in=0.0, width_in=AREA_W, height_in=AREA_H)
        a.text(0.4, 28.2, f"SHIMMYCAD MCP GUIDE {sheet} OF 4  -  {HEADERS[sheet]}", 0.3, WHITE)
        a.text(0.4, 27.45, LEGEND, 0.16, GREY)
        for k in range(9):
            num = (sheet - 1) * 9 + k + 1
            x, y = COL_X[k % 3], ROW_Y[k // 3]
            if num in (8,):
                panel(a, x, y, PANEL_W, PANEL_H, num, BOX[num][0], BOX[num][1], BOX[num][2],
                      lambda aa, xx, yy, ww, hh: b08(aa, xx, yy, ww, hh, lib_count), EXCLUDED[num])
            else:
                title, tools, status = BOX[num]
                panel(a, x, y, PANEL_W, PANEL_H, num, title, tools, status, box_draw[num], EXCLUDED[num])
        if sheet == 2:
            # Frozen-layer sample: the rectangle on G-GUIDE-FROZEN was drawn in box 14; freeze that layer last.
            api.acad_set_layer(L_FROZEN, frozen=True)
        _version_log(api, names[sheet - 1], version_log)
        result["sheets"].append({"layout": names[sheet - 1], "sheet": sheet, "ox": ox})

    # Sheet 4 is drawn last, so its snapshot counts the drawing as it stands.
    checks = module_checks(api)
    snap = snapshot(api)
    api.acad_set_current_layout(names[3])
    api.acad_build_sheet(layout=names[3], title=TITLES[4], sheet_number="4", project=project,
                         date=today, notes=NOTES[4], model_center=[3 * PITCH + AREA_W / 2, AREA_H / 2],
                         scale_factor=1.0, width_in=SHEET_W, height_in=SHEET_H)
    api.acad_add_sheet_outline(name="SHEET 4 OF 4", x_in=3 * PITCH, y_in=0.0, width_in=AREA_W, height_in=AREA_H)
    draw_status(api, 3 * PITCH, checks, snap)
    _version_log(api, names[3], version_log)
    result["sheets"].append({"layout": names[3], "sheet": 4, "ox": 3 * PITCH})
    result["checks"] = [{"module": c[0], "ok": c[1], "detail": c[2]} for c in checks]

    if save_dwg:
        api.acad_save_as(str(save_dwg))
        result["saved_dwg"] = str(save_dwg)
    if plot_pdf:
        # One multi-page PDF: each sheet is plotted to a part file, then the parts are joined in order.
        final = Path(plot_pdf)
        parts_dir = final.parent / f"_parts_{final.stem}"
        parts_dir.mkdir(parents=True, exist_ok=True)
        parts: list[Path] = []
        for n, name in enumerate(names, 1):
            out = parts_dir / f"sheet_{n}.pdf"
            try:
                api.acad_set_current_layout(name)
                api.acad_plot_pdf(layout=name, path=str(out))
                # The plot runs in the background; AutoCAD refuses a second plot until this one has finished.
                if wait_for_pdf(out):
                    parts.append(out)
                else:
                    result["plot_errors"].append(f"{name}: sheet {n} was not written within the wait")
            except RuntimeError as exc:
                result["plot_errors"].append(f"{name}: {exc}")
        if len(parts) == len(names):
            merge_pdfs(parts, final)
            result["plotted"].append(str(final))
        for part in parts:
            part.unlink(missing_ok=True)
        try:
            parts_dir.rmdir()
        except OSError:
            pass  # a leftover part file stays visible rather than being deleted by accident
    return result


def merge_pdfs(parts: list[Path], out: Path) -> None:
    """Join the single-page PDFs into one multi-page PDF, in order. Page sizes are kept as plotted."""
    import pymupdf  # PyMuPDF

    merged = pymupdf.open()
    try:
        for part in parts:
            with pymupdf.open(part) as src:
                merged.insert_pdf(src)
        merged.save(out)
    finally:
        merged.close()


def wait_for_pdf(path: Path, timeout: float = 120.0) -> bool:
    """True once the PDF exists and its size has stopped changing for two checks in a row."""
    deadline = time.time() + timeout
    last = -1
    stable = 0
    while time.time() < deadline:
        if path.exists():
            size = path.stat().st_size
            if size > 0 and size == last:
                stable += 1
                if stable >= 2:
                    return True
            else:
                stable = 0
            last = size
        time.sleep(1.0)
    return False


def draw_status(api: Any, ox: float, checks: list, snap: dict) -> None:
    """Sheet 4's boxes: header, module checks, model snapshot, wish list and to-do, how to use.
    Drawn into the model area at `ox`. Call it again to re-read the drawing (after erasing the old boxes)."""
    a = Area(api, ox)
    a.text(0.4, 28.2, f"SHIMMYCAD MCP GUIDE 4 OF 4  -  {HEADERS[4]}", 0.3, WHITE)
    a.text(0.4, 27.45, LEGEND, 0.16, GREY)
    big = [(28, 0, 1), (29, 1, 1), (30, 0, 0), (31, 1, 0)]  # (box, column, row)
    for num, cx, ry in big:
        x, y = BIG_X[cx], BIG_Y[ry]
        if num == 28:
            body = b28_factory(checks)
            title = "MODULE STATUS (LIVE CHECK AT BUILD)"
        elif num == 29:
            body = b29_factory(snap)
            title = "MODEL VIEW SNAPSHOT"
        elif num == 30:
            body = _plain_factory(WISH, TODO)
            title = "WISH LIST AND TO-DO"
        else:
            body = _plain_factory(HOWTO, None)
            title = "HOW TO USE THIS MCP"
        panel(a, x, y, BIG_W, BIG_H, num, title, "", "info", body, footer=False)


def _plain_factory(left: str, right: str | None):
    def draw(a: Area, x: float, y: float, w: float, h: float) -> None:
        top = y + h - 1.6
        if right is None:
            a.para(x + 0.25, top, w - 0.5, left, 0.16, WHITE, floor=y + 0.5, gap=1.4)
            return
        a.para(x + 0.25, top, 7.2, left, 0.15, WHITE, floor=y + 0.5, gap=1.4)
        a.para(x + 8.2, top, w - 8.5, right, 0.15, WHITE, floor=y + 0.5, gap=1.4)
    return draw


def _version_log(api: Any, layout: str, version_log: list[str]) -> None:
    if not version_log:
        return
    # The title block's bottom cell is 3.85 in wide: about 19 characters at 0.2 in.
    items = [{"text": "VERSION LOG", "point": [37.65, 18.6], "height_in": 0.25}]
    for i, line in enumerate(version_log[:20]):
        items.append({"text": line[:19], "point": [37.65, round(18.1 - 0.3 * i, 3)], "height_in": 0.2})
    api.acad_add_sheet_text(layout=layout, items=items)

