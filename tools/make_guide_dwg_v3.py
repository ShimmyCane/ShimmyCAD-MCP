"""Build the MCP Guide, V2 series: five sheets, cells 001 to 045, title blocks, page setup, DWG and one PDF.

Run from the project folder, with AutoCAD (2026 or 2027) open on a blank drawing and SHIMMYSTART done:
    .venv\\Scripts\\python.exe tools\\make_guide_dwg_v4.py [V3.xx]
The content is in tools\\guide_cells.py (the change lists are archived). Each run writes a new file; labels are never reused.
The v5 drawing is not touched.
"""

import os
import re
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))

from shimmy_acad import server, guide_sheets as gs  # noqa: E402

# The old panel functions also write their own descriptive text. V2 writes the descriptions itself
# (CELLS below), so switch the old text off here. Their drawn samples and labels still come through.
gs._text = lambda *a, **k: None

# Outputs go under Test/ in the project. The downloaded extension sets SHIMMY_GUIDE_OUTPUT to a folder the user
# can find (see server/shimmy_acad/guide_runner.py).
TEST_ROOT = Path(os.environ["SHIMMY_GUIDE_OUTPUT"]) if os.environ.get("SHIMMY_GUIDE_OUTPUT") else ROOT / "Test"
OUT_DIR = TEST_ROOT / date.today().strftime("%y%m%d")
PROJECT = "SHIMMYCAD MCP"  # title block project field (one line, about 13 characters fit); the page headings say SHIMMYCAD MCP GUIDE
GUIDE_PREFIX = "SHIMMYCAD_MCP_GUIDE"  # file names: SHIMMYCAD_MCP_GUIDE_V3.nn.dwg / .pdf (older MCP_Guide_V3.nn files are still counted)
SHEETS = 7  # round 14: a seventh sheet (cells 055 to 063) for the geometry, dimension, hatch, block and xref tools
PITCH = gs.PITCH
import guide_samples  # round 14: live tool samples for sheet 7 (cells 055 to 063)

# Reserved cell slots 040 and 041 (sheet 5): not drawn, but their Defpoints notes still belong to them.
RESERVED_SLOTS = {40: (5, 1, 1), 41: (5, 2, 1)}  # cell number: (sheet, col, row)
AREA_W, AREA_H = gs.AREA_W, gs.AREA_H
SHEET_W, SHEET_H = gs.SHEET_W, gs.SHEET_H
TODAY = date.today().isoformat()
STATUS_DATE = "11/24/26"
V5_SHEETS = 5  # sheets 1-5 come from the v5 reference drawing; sheets 6-7 are new (V2.14 and later)

# Colours by status word (AutoCAD index)
COL = {"LIVE": 3, "BUILT": 8, "READ": 7, "FIXED": 30, "NOT IN MCP YET": 6, "INFO": 7, "WAITING FOR REVIEW": 30,
       "REVIEW": 30, "PROBLEMATIC": 1, "TO BE ADDRESSED": 30}  # round 15: REVIEW (orange) and PROBLEMATIC (red) are set by the review
# Status line rows (7.75 in below each title)
ROW_STATUS = {0: 18.55, 1: 9.6, 2: 0.65}
ROW_TITLE = {0: 26.3, 1: 17.4, 2: 8.4}
CAP_DROP, BODY_DROP = 0.55, 4.05

LAYERS = [
    ("G-TEXT-GUIDE", 4), ("G-TEXT-GUIDE-GRAY", 8), ("G-TEXT-GUIDE-GREEN", 3), ("G-TEXT-GUIDE-RED", 1),
    ("G-TEXT-GUIDE-ORANGE", 30), ("G-AI-NOTE-BAD", 6),
    ("G-GUIDE-LW-013", 7), ("G-GUIDE-LW-025", 7), ("G-GUIDE-LW-035", 7), ("G-GUIDE-LW-050", 7), ("G-GUIDE-LW-070", 7),
]
LW = {"G-GUIDE-LW-013": 13, "G-GUIDE-LW-025": 25, "G-GUIDE-LW-035": 35, "G-GUIDE-LW-050": 50, "G-GUIDE-LW-070": 70}

# ---------------------------------------------------------------- cell content: see guide_cells.py
from guide_cells import CELLS, POS5  # noqa: E402  the text table

def cell_grid(num):
    """Return (sheet, col, row) for a cell number."""
    sheet = (num - 1) // 9 + 1
    if sheet == 5:
        col, row = POS5[num]
    else:
        k = (num - 1) % 9
        col, row = k % 3, k // 3
    return sheet, col, row


def sheet_ox(sheet):
    return (sheet - 1) * PITCH


def bullets_body(bullets, nots, fixed_text=None):
    # A single backslash in MText is a format code (\S stacks, \Y and \T break the text), so escape it.
    lines = [f"- {b.replace(chr(92), chr(92) * 2)}" for b in bullets]
    if nots:
        lines += ["", "\\C6;NOT IN MCP YET:\\C4;"] + [f"- {n}" for n in nots]
    return "\\P".join(lines)


# ---------------------------------------------------------------- building blocks
def add_layers():
    """All layers of v5 (guide_v5_layers.json), with their colour, linetype and lineweight, then the extra ones."""
    import json
    v5_layers = json.loads((Path(__file__).resolve().parent / "guide_v5_layers.json").read_text(encoding="utf-8"))
    for layer in v5_layers:
        name = layer["name"]
        if name == "0":
            continue
        linetype = layer.get("linetype") if layer.get("linetype") not in (None, "", "Continuous") else None
        if linetype:
            try:
                server.acad_load_linetype(name=linetype)
            except Exception as exc:  # already loaded or not in acad.lin
                print("  linetype", linetype, "not loaded:", str(exc)[:80])
                linetype = None
        try:
            server.acad_create_layer(name=name, color_index=layer.get("color_index") or 7, linetype=linetype,
                                     lineweight_hundredths_mm=layer.get("lineweight_hundredths_mm") if (layer.get("lineweight_hundredths_mm") or 0) > 0 else None)
        except Exception as exc:  # already there
            print("  layer", name, "skipped:", str(exc)[:80])
    for name, colour in LAYERS:
        try:
            server.acad_create_layer(name=name, color_index=colour, lineweight_hundredths_mm=LW.get(name))
        except Exception as exc:  # already there
            print("  layer", name, "skipped:", str(exc)[:80])
    # Defpoints stay on and thawed in layout mode (as in v5). They do not plot, so no freeze is needed to hide them.
    server.acad_set_layer(name="Defpoints", on=True, frozen=False, locked=False)
    gs.ensure_layers(server)


def cell_status(num, c, x, row):
    if c.get("status_raw"):  # the template's status line is written exactly as in v5 (no date)
        server.acad_add_text(point=[x, ROW_STATUS[row]], text=c["status_raw"], height=0.125, layer="G-TEXT-GUIDE-GREEN", style="Annotative")
        return
    status = c["status"]
    text = c.get("fixed_text") or status
    date_text = c.get("status_date", STATUS_DATE)  # a cell can carry its own date (for example 038)
    layer = c.get("layer", "G-TEXT-GUIDE")
    colour = COL.get(status, 7)
    if layer == "G-TEXT-GUIDE-ORANGE":
        server.acad_add_text(point=[x, ROW_STATUS[row]], text=f"STATUS: {text} - {date_text}", height=0.125,
                             layer=layer, style="Annotative")
    else:
        server.acad_add_text(point=[x, ROW_STATUS[row]], text=f"STATUS: {text} - {date_text}", height=0.125,
                             layer="G-TEXT-GUIDE", style="Annotative", color_index=colour)


V5_CONTENT = Path(__file__).resolve().parent / "guide_v5_content.json"
# The small drawing attached as an xref in cells 024 and 031. Made once, kept beside the guides.
XREF_SAMPLE = TEST_ROOT / "xref_samples" / "GUIDE_XREF_SAMPLE.dwg"


def make_xref_sample():
    """Save a 3 x 2 in outline with a label as the xref sample (only if it does not exist yet)."""
    if XREF_SAMPLE.exists():
        return
    XREF_SAMPLE.parent.mkdir(parents=True, exist_ok=True)
    server.acad_new_drawing()
    server.acad_add_polyline(vertices=[[0, 0], [3, 0], [3, 2], [0, 2]], closed=True, layer="0")
    server.acad_add_text(point=[0.3, 0.8], text="XREF SAMPLE", height=0.25, layer="0", style="Standard")
    server.acad_save_as(path=str(XREF_SAMPLE))
    server.acad_close(save=True)
    print("  xref sample saved:", XREF_SAMPLE)


def replay_v5_sample(ox, bx, by):
    """Draw the v5 line, polyline and circle geometry that sits inside one cell box (text and frames are skipped)."""
    import json
    items = json.loads(V5_CONTENT.read_text(encoding="utf-8"))["model"]
    x0, y0 = ox + bx, by
    x1, y1 = x0 + gs.PANEL_W, y0 + gs.PANEL_H

    def inside(x, y):
        return x0 - 0.05 <= x <= x1 + 0.05 and y0 - 0.05 <= y <= y1 + 0.05

    for item in items:
        layer = item.get("layer", "0")
        if layer in ("G-CELL-BORDER", "G-CELL-BORDER-NPLT", "Defpoints"):
            continue  # cell frames are replayed by replay_v5_frames()
        kind = item.get("type")
        if kind == "line" and inside(*item["start"][:2]):
            server.acad_add_line(start=item["start"][:2], end=item["end"][:2], layer=layer)
        elif kind == "polyline" and item["vertices"] and inside(item["vertices"][0][0], item["vertices"][0][1]):
            verts = [[v[0], v[1], v[2]] if len(v) > 2 and v[2] else [v[0], v[1]] for v in item["vertices"]]
            server.acad_add_polyline(vertices=verts, closed=bool(item.get("closed")), layer=layer)
        elif kind == "circle" and inside(*item["center"][:2]):
            server.acad_add_circle(center=item["center"][:2], radius=item["radius"], layer=layer)


def replay_v5_frames():
    """Every cell frame and title divider from v5 (layers G-CELL-BORDER and G-CELL-BORDER-NPLT), at its v5 position."""
    import json
    items = json.loads(V5_CONTENT.read_text(encoding="utf-8"))["model"]
    count = 0
    for item in items:
        layer = item.get("layer", "")
        if layer not in ("G-CELL-BORDER", "G-CELL-BORDER-NPLT"):
            continue
        if item.get("type") == "line":
            server.acad_add_line(start=item["start"][:2], end=item["end"][:2], layer=layer)
        elif item.get("type") == "polyline":
            verts = [[v[0], v[1], v[2]] if len(v) > 2 and v[2] else [v[0], v[1]] for v in item["vertices"]]
            server.acad_add_polyline(vertices=verts, closed=bool(item.get("closed")), layer=layer)
        else:
            continue
        count += 1
    print("  cell frames replayed from v5:", count)


# Defpoints notes (round 9): each v5 note belongs to one cell and sits at that cell's lower right, as in v5.
# The v5 point is the note's bottom edge: 6.25 in from the cell's left edge and 0.25 in above its bottom edge.
# The text wraps to the room left to the cell's right edge, so it stays inside its own cell. Defpoints do not plot.
DEFPOINT_LINE = 0.2         # one text line at height 0.125
DEFPOINT_CHAR_IN = 0.082    # about the width of one character at height 0.125, in inches (for wrapping)
DEFPOINT_RIGHT_PAD = 0.2    # keep the text this far from the cell's right edge
DEFPOINT_MAX_WIDTH = 9.6    # a note far to the left (cell 045) may use most of its cell


def _cell_for_point(x, y):
    """(cell number, left x, bottom y) of the cell whose box holds the point, or None (sheet labels, stray text)."""
    slots = [cell_grid(num) for num, c in CELLS.items() if c is not None] + list(RESERVED_SLOTS.values())
    for sheet, col, row in slots:
        left = sheet_ox(sheet) + gs.COL_X[col]
        bottom = gs.ROW_Y[row]
        if left - 0.05 <= x <= left + gs.PANEL_W + 0.05 and bottom - 0.05 <= y <= bottom + gs.PANEL_H + 0.05:
            return sheet, left, bottom
    return None


def _note_height(text, width):
    """Height of a note at this width: one line per \\P, more when a line is longer than the width allows."""
    chars = max(20, int(width / DEFPOINT_CHAR_IN))
    lines = 0
    for raw in text.split("\\P"):
        lines += max(1, -(-len(raw) // chars))
    return lines * DEFPOINT_LINE


def replay_v5_defpoints():
    """Every Defpoints note and sheet label from v5 (layer Defpoints), each note in its own cell at its v5 position.
    Sheet labels ('SHEET n OF 5') keep their v5 position and read the sheet count. The stray 'NEW' text is left out."""
    import json
    items = json.loads(V5_CONTENT.read_text(encoding="utf-8"))["model"]
    count = 0
    for item in items:
        if item.get("layer") != "Defpoints" or item.get("type") not in ("text", "mtext"):
            continue
        x, y = item["position"][0], item["position"][1]
        if item.get("text") == "NEW" and abs(x + 3.89) < 0.05:
            continue
        if item["type"] == "text":
            server.acad_add_text(point=[x, y], text=item["text"].replace(" OF 5", f" OF {SHEETS}"),
                                 height=item.get("height", 0.125), layer="Defpoints", style="Annotative")
            count += 1
            continue
        owner = _cell_for_point(x, y)
        if owner is None:
            print(f"  WARNING: defpoint at {x:.2f},{y:.2f} is outside every cell; placed at its v5 point")
            server.acad_add_mtext(point=[round(x, 2), round(y, 2)], text=item["text"], height=0.125,
                                  width=DEFPOINT_MAX_WIDTH, layer="Defpoints", style="Annotative")
            count += 1
            continue
        num, left, _bottom = owner
        width = min(DEFPOINT_MAX_WIDTH, left + gs.PANEL_W - x - DEFPOINT_RIGHT_PAD)
        # The text is top-left anchored: its top sits one note-height above the v5 point, so its bottom edge is at v5's y.
        top = y + _note_height(item["text"], width)
        server.acad_add_mtext(point=[round(x, 2), round(top, 2)], text=item["text"], height=0.125,
                              width=round(width, 2), layer="Defpoints", style="Annotative")
        count += 1
    print("  defpoints replayed from v5, each in its cell:", count)


def draw_sample(kind, ox, col, row):
    a = gs.Area(server, ox)
    bx, by = gs.COL_X[col], gs.ROW_Y[row]
    if kind.startswith("g:"):  # round 14: live tool samples (guide_samples.py)
        guide_samples.draw(server, kind, ox, bx, by, XREF_SAMPLE)
        return a
    if kind == "v5":
        replay_v5_sample(ox, bx, by)
    elif kind.startswith("gs:"):
        getattr(gs, kind[3:])(a, bx, by, gs.PANEL_W, gs.PANEL_H)
    elif kind == "table2":
        pass  # filled from the live module checks in draw_cell
    elif kind == "snapshot":
        pass  # filled from the snapshot in draw_cell
    elif kind == "lineweights":
        for idx, name in enumerate(["G-GUIDE-LW-013", "G-GUIDE-LW-025", "G-GUIDE-LW-035", "G-GUIDE-LW-050", "G-GUIDE-LW-070"]):
            y = by + 5.1 + idx * 0.3
            server.acad_add_line(start=[ox + bx + 0.3, y], end=[ox + bx + 5.1, y], layer=name)
            server.acad_add_text(point=[ox + bx + 5.6, round(y - 0.04, 2)], text=f"{LW[name] / 100:.2f} MM", height=0.11,
                                 layer="G-GUIDE-TEXT", style="Annotative")
        server.acad_add_polyline(vertices=[[ox + bx + 0.3, by + 6.5], [ox + bx + 1.9, by + 6.8], [ox + bx + 3.5, by + 6.5], [ox + bx + 5.1, by + 6.8]],
                                 closed=False, width_in=0.05, layer="G-GUIDE-DRAW-GREEN")
        server.acad_add_text(point=[ox + bx + 5.6, by + 6.6], text="POLYLINE 0.05 IN", height=0.11, layer="G-GUIDE-TEXT", style="Annotative")
    elif kind == "textstyles":
        for k, h in enumerate([0.10, 0.15, 0.25]):
            server.acad_add_text(point=[ox + bx + 0.6, by + 6.0 - k * 0.45], text=f"STANDARD {h:.2f} IN", height=h,
                                 layer="G-GUIDE-TEXT", style="Standard")
        server.acad_add_text(point=[ox + bx + 5.0, by + 5.8], text="ANNOTATIVE SAMPLE", height=0.15, layer="G-GUIDE-TEXT", style="Annotative")
    elif kind == "array":
        # One rectangle, then the real array tool: 2 rows x 3 columns, 1.6 in across and 1.0 in up.
        x0, y0 = ox + bx + 0.8, by + 5.0
        rect = server.acad_add_polyline(vertices=[[x0, y0], [x0 + 1.0, y0], [x0 + 1.0, y0 + 0.6], [x0, y0 + 0.6]],
                                        closed=True, layer="G-GUIDE-DRAW-GREEN")
        server.acad_add_array(handle=rect["handle"], rows=2, cols=3, dx=1.6, dy=1.0)
        # Polar array (round 5): one small square turned into a ring of six about its centre.
        cx, cy = ox + bx + 7.0, by + 5.4
        small = server.acad_add_polyline(vertices=[[cx + 0.9 - 0.25, cy - 0.25], [cx + 0.9 + 0.25, cy - 0.25],
                                                   [cx + 0.9 + 0.25, cy + 0.25], [cx + 0.9 - 0.25, cy + 0.25]],
                                         closed=True, layer="G-GUIDE-DRAW-GREEN")
        server.acad_polar_array(handle=small["handle"], center=[cx, cy], count=6)
    elif kind == "match":
        # Round 5: a red source line, a blue target that is matched (turns red), and a blue one left alone.
        x0, y0 = ox + bx + 0.8, by + 6.1  # top line; the lowest sits 1.6 in under it, clear of the bullet text
        src = server.acad_add_line(start=[x0, y0], end=[x0 + 2.0, y0], layer="G-GUIDE-DRAW-GREEN", color_index=1)
        tgt = server.acad_add_line(start=[x0, y0 - 0.8], end=[x0 + 2.0, y0 - 0.8], layer="G-GUIDE-DRAW-GREEN", color_index=5)
        server.acad_add_line(start=[x0, y0 - 1.6], end=[x0 + 2.0, y0 - 1.6], layer="G-GUIDE-DRAW-GREEN", color_index=5)
        server.acad_match_properties(source_handle=src["handle"], target_handles=[tgt["handle"]])
        server.acad_add_text(point=[x0 + 2.4, y0 - 0.1], text="SOURCE (RED)", height=0.12, layer="G-GUIDE-TEXT", style="Annotative")
        server.acad_add_text(point=[x0 + 2.4, y0 - 0.9], text="MATCHED: NOW RED", height=0.12, layer="G-GUIDE-TEXT", style="Annotative")
        server.acad_add_text(point=[x0 + 2.4, y0 - 1.7], text="NOT MATCHED (BLUE)", height=0.12, layer="G-GUIDE-TEXT", style="Annotative")
    elif kind == "noplot":
        # Round 5: one line on a plotting layer, one on a no-plot layer. Only the first prints in the PDF.
        x0, y0 = ox + bx + 0.8, by + 6.1
        np_layer = "G-GUIDE-NOPLOT"
        try:
            server.acad_create_layer(name=np_layer, color_index=1)
        except Exception as exc:  # already there
            print("  layer", np_layer, "skipped:", str(exc)[:80])
        server.acad_add_line(start=[x0, y0], end=[x0 + 2.0, y0], layer="G-GUIDE-DRAW-GREEN", color_index=5)
        server.acad_add_line(start=[x0, y0 - 0.8], end=[x0 + 2.0, y0 - 0.8], layer=np_layer)
        server.acad_set_layer_plot(layer=np_layer, plottable=False)
        server.acad_add_text(point=[x0 + 2.4, y0 - 0.1], text="PLOTS (G-GUIDE-DRAW-GREEN)", height=0.12, layer="G-GUIDE-TEXT", style="Annotative")
        server.acad_add_text(point=[x0 + 2.4, y0 - 0.9], text="NO PLOT: SCREEN ONLY", height=0.12, layer="G-GUIDE-TEXT", style="Annotative")
    elif kind == "block":
        # Lines drawn, made into one block (originals erased, so only the block remains), then a scaled insert.
        x0, y0 = ox + bx + 0.8, by + 4.6
        house = [([x0, y0], [x0 + 1.6, y0]), ([x0 + 1.6, y0], [x0 + 1.6, y0 + 1.2]), ([x0 + 1.6, y0 + 1.2], [x0, y0 + 1.2]),
                 ([x0, y0 + 1.2], [x0, y0]), ([x0, y0 + 1.2], [x0 + 0.8, y0 + 1.9]), ([x0 + 0.8, y0 + 1.9], [x0 + 1.6, y0 + 1.2])]
        handles = [server.acad_add_line(start=s0, end=e0, layer="G-GUIDE-DRAW-GREEN")["handle"] for s0, e0 in house]
        server.acad_create_block(name=f"GUIDE_HOUSE_{ox:.0f}_{bx:.0f}", handles=handles, base_point=[x0, y0],
                                 erase_originals=True, insert=True, confirm=True)
        server.acad_insert_block(name=f"GUIDE_HOUSE_{ox:.0f}_{bx:.0f}", point=[x0 + 2.6, y0], scale_x=1.5)
    elif kind == "table":
        server.acad_add_table(point=[ox + bx + 0.8, by + 6.4], rows=3, cols=3,
                              values=[["ITEM", "QTY", "NOTE"], ["BLOCK A", "4", "OK"], ["", "", ""]],
                              row_height=0.4, col_width=1.6, text_height=0.13, layer="G-GUIDE-DRAW-GREEN")
    elif kind in ("xref", "xref2"):
        # A main drawing outline on the left, the sample file attached on the right (the xref).
        x0, y0 = ox + bx + 0.8, by + 4.6
        server.acad_add_polyline(vertices=[[x0, y0], [x0 + 3.0, y0], [x0 + 3.0, y0 + 2.0], [x0, y0 + 2.0]],
                                 closed=True, layer="G-GUIDE-DRAW-GREEN")
        server.acad_add_text(point=[x0 + 0.2, y0 + 0.9], text="MAIN DRAWING", height=0.13, layer="G-GUIDE-TEXT", style="Annotative")
        name = "GUIDE_XREF_SAMPLE" if kind == "xref" else "GUIDE_XREF_SAMPLE_2"
        server.acad_attach_xref(path=str(XREF_SAMPLE), point=[x0 + 4.2, y0], name=name, confirm_outside_root=True)
        server.acad_add_text(point=[x0 + 4.2, y0 + 2.3], text="XREF (ATTACHED)", height=0.13, layer="G-GUIDE-TEXT", style="Annotative")
    elif kind == "bind":
        # Round 5: an xref attached, then bound with confirm. The label shows the result (a plain block now).
        x0, y0 = ox + bx + 0.8, by + 4.6
        server.acad_add_text(point=[x0, y0 + 2.4], text="BEFORE: ATTACHED XREF", height=0.12, layer="G-GUIDE-TEXT", style="Annotative")
        server.acad_attach_xref(path=str(XREF_SAMPLE), point=[x0, y0], name="GUIDE_XREF_BIND", confirm_outside_root=True)
        server.acad_bind_xref(name="GUIDE_XREF_BIND", confirm=True)
        server.acad_add_text(point=[x0 + 4.2, y0 + 2.4], text="AFTER: PART OF THIS DRAWING", height=0.12, layer="G-GUIDE-TEXT", style="Annotative")
        server.acad_add_polyline(vertices=[[x0 + 3.2, y0 + 0.9], [x0 + 4.0, y0 + 0.9], [x0 + 3.9, y0 + 1.1], [x0 + 4.0, y0 + 0.9],
                                           [x0 + 3.9, y0 + 0.7]], closed=False, layer="G-GUIDE-DRAW-GREEN")
    elif kind == "table037":
        pass  # the table is drawn in draw_cell
    elif kind == "template":
        a.rect(bx + 0.2, by + 1.0, 9.0, 6.4, "G-GUIDE-BORDER")
    return a


def draw_cell(num, c):
    sheet, col, row = cell_grid(num)
    ox = sheet_ox(sheet)
    bx, by = gs.COL_X[col], gs.ROW_Y[row]
    tx = ox + bx + 0.3
    ty = ROW_TITLE[row]
    # Frame, title, caption
    # 037 is the tall left panel on sheet 5: its frame runs the full height so the table fits.
    frame_h = 26.5 if num == 37 else gs.PANEL_H
    frame_y = 0.4 if num == 37 else by  # the tall panel starts at the bottom of the sheet
    # Sheet 6 frames are drawn by make_guide_dwg_v4.stage_frames (moved out in round 9).
    # The cell frames of sheets 1 to 5 come from v5 (replay_v5_frames), so no frame is drawn here.
    if num == 37:
        row = 2  # its status line sits at the bottom-left, as in v5
    server.acad_add_text(point=[tx, ty], text=c["title"], height=0.25, layer="G-TEXT-GUIDE", style="Annotative")
    server.acad_add_mtext(point=[tx, round(ty - CAP_DROP, 2)], text=c["caption"], height=0.12, width=9.0,
                          layer="G-TEXT-GUIDE-GRAY", style="Annotative")
    # Sample
    kind = c.get("sample")
    if kind:
        draw_sample(kind, ox, col, row)
    if kind == "table2":
        rows = []
        for ok_label in gs.module_checks(server):
            label, ok, detail = ok_label[0], ok_label[1], ok_label[2]
            rows.append(f"{label}\t\\C{3 if ok else 6};{'PASS' if ok else 'FAIL'}\\C4;\t{detail}")
        server.acad_add_mtext(point=[tx, round(by + 6.6, 2)],
                              text="\\pt3.45,4.95;MODULE\tRESULT\tDETAIL\\P" + "\\P".join(rows),
                              height=0.125, width=9.0, layer="G-TEXT-GUIDE", style="Annotative")
    if kind == "snapshot":
        snap = gs.snapshot(server)
        gs.b29_factory(snap)(gs.Area(server, ox), bx, by, gs.PANEL_W, gs.PANEL_H)
    # Body
    if c.get("raw"):
        pass  # 001 and 006 are written verbatim in write_raw_cells
    elif c.get("special") == "versions":
        pass  # version list written by write_special
    elif c.get("special") == "todo":
        pass  # to-do list written by write_special
    elif c.get("special") in ("commands", "research", "sanity"):
        pass  # written by write_special
    elif c["bullets"] or c["nots"]:
        server.acad_add_mtext(point=[tx, round(by + BODY_DROP, 2)], text=bullets_body(c["bullets"], c["nots"]),
                              height=0.125, width=9.0, layer="G-TEXT-GUIDE", style="Annotative")
    cell_status(num, c, tx, row)


def high_priority_lines(limit=8, width=92):
    """The bullets under '## HIGH PRIORITY' in todo.md, so cell 005 always shows the current high-priority items."""
    todo_path = ROOT / "todo.md"
    fallback = ["- SEE TODO.MD: HIGH PRIORITY SECTION MISSING"]
    if not todo_path.exists():
        return fallback
    items, inside = [], False
    for raw in todo_path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if line.startswith("## "):
            inside = line.upper().startswith("## HIGH PRIORITY")
            continue
        if inside and line.startswith("- "):
            # MText reads a single backslash as a code, so escape it.
            items.append(line[:width].replace("\\", "\\\\"))
    return items[:limit] or fallback


# AutoCAD's internal release number -> the product year (acad_status returns for example "25.1.0.0").
ACAD_YEARS = {"25.0": "2025", "25.1": "2026", "26.0": "2027"}
# The file name this run is writing, set by the builder before the cells are drawn. File name only, never the folder.
OUTPUT_NAME = None


def acad_product(version):
    """'AUTOCAD 2026 (RELEASE 25.1)'. An unknown release is shown as its number, never guessed."""
    release = ".".join(re.findall(r"\d+", str(version or ""))[:2])
    if not release:
        return "NOT REPORTED"
    year = ACAD_YEARS.get(release)
    return f"AUTOCAD {year} (RELEASE {release})" if year else f"AUTOCAD RELEASE {release}"


def sanity_text(status, diagnostics, tool_count, now=None):
    """Cell 045. status is acad_status(), diagnostics is acad_diagnostics(). The AI lines come from the optional
    environment variables SHIMMY_AI_MODEL and SHIMMY_AI_CONVERSATION; without them they read NOT RECORDED."""
    plugin = diagnostics.get("plugin") or {}
    server_info = diagnostics.get("server") or {}

    def clean(value):
        # A backslash is a format code in MText, and braces group text.
        return str(value).upper().replace("\\", "/").replace("{", "(").replace("}", ")")

    lines = [
        "\\C6;LIST INFO:\\C4;",
        f"- BUILD TIME: {(now or datetime.now()):%Y-%m-%d %H:%M}",
        f"- CAD: {acad_product(status.get('acad_version'))}",
        f"- PLUGIN BUILD: {clean(plugin.get('plugin_build') or 'NOT REPORTED')}",
        f"- SERVER VERSION: {clean(server_info.get('server_version') or 'NOT REPORTED')}",
        f"- PYTHON: {clean(server_info.get('python') or 'NOT REPORTED')}",
        f"- MCP TOOLS: {tool_count}",
        f"- FILE NAME: {clean(OUTPUT_NAME or 'NOT SET')}",
        "",
        "\\C6;AI INFO:\\C4;",
        f"- MODEL NAME: {clean(os.environ.get('SHIMMY_AI_MODEL') or 'NOT RECORDED')}",
        f"- CONVERSATION NAME: {clean(os.environ.get('SHIMMY_AI_CONVERSATION') or 'NOT RECORDED')}",
    ]
    return "\\P".join(lines)


def write_special(num, c):
    """Cells whose text is longer or structured (see the change list)."""
    sheet, col, row = cell_grid(num)
    ox = sheet_ox(sheet)
    bx, by = gs.COL_X[col], gs.ROW_Y[row]
    tx = ox + bx + 0.3
    if c.get("special") == "versions":
        # Round 15: the last 10 guide builds (V2 series), newest first. Update this list with each build.
        v = ["\\C6;LAST 10 PREVIOUS VERSIONS\\C4;"] + [
            f"V2.{n:02d} - {tag} - {desc}" for n, tag, desc in [
                (27, "BUILT", "SHEET 7 SAMPLES, REVIEW STATUS"), (26, "BUILT", "SHEET 7 LABELS MOVED"),
                (25, "BUILT", "SHEET 7 ADDED (CELLS 055-063)"), (24, "BUILT", "SHEET HEADERS, CELL 035 PICTURE"),
                (23, "BUILT", "CELL 005 LIST READABLE"), (22, "BUILT", "HATCH REFRESH, FILLETS"),
                (21, "BUILT", "CELL 005 FROM TODO.MD"), (19, "BUILT", "STAGED BUILDER (V4)"),
                (17, "BUILT", "027 TABLE HEADER FIXED"), (14, "BUILT", "SHEET 6, NEW TOOLS")]]
        v += ["", "PREVIOUS MAJOR MILESTONES (UP TO 5)"] + [
            f"V{tag_ver}: {desc}" for tag_ver, desc in [
                ("1.14 - FIXED", "PLOT TO 30X42 PDF FIXED"), ("1.11 - BUILT", "GUIDE WITH FULL TOOL INVENTORY"),
                ("1.07 - LIVE", "CHECKED LIVE IN AUTOCAD 2027"), ("1.01 - LIVE", "FIRST LIVE RUN, 33 OF 34 STEPS"),
                ("2.10 - BUILT", "V2 SERIES: FRAMES, SAMPLES, LAYOUTS")]]
        text = "\\P".join(v)
        text = text.replace("\\C4;", "\\C4;")
        # Round 16: the version list sits 2 in higher than the other body text (as set on the reviewed drawing).
        server.acad_add_mtext(point=[tx, round(by + BODY_DROP + 2.0, 2)], text=text, height=0.125, width=9.0, layer="G-TEXT-GUIDE", style="Annotative")
    elif c.get("special") == "todo":
        todo = ["TO DOS (HIGH PRIORITY, FROM TODO.MD)"] + high_priority_lines() + ["FULL LIST, MEDIUM AND LOW: TODO.MD IN THE PROJECT FOLDER"]
        server.acad_add_mtext(point=[tx, round(by + BODY_DROP, 2)], text="\\P".join(todo), height=0.125, width=9.0, layer="G-TEXT-GUIDE", style="Annotative")
    elif c.get("special") == "commands":
        pass  # 037 table is drawn in draw_037
    elif c.get("special") == "research":
        text = "\\C6;RESEARCH / QUESTIONS:\\C4;\\P- CAN THE MCP SEARCH WITHIN A RECTANGLE? DRAW A RECTANGLE, WORK ONLY INSIDE IT, COUNT THE FILES.\\P- WOULD IT BE ABLE TO DO THAT?\\P\\P\\C6;WORKFLOW IDEA:\\C4;\\P- MOVE THINGS TO THE SIDE IN A WORKING REGION INSTEAD OF DELETING THEM."
        server.acad_add_mtext(point=[tx, round(by + BODY_DROP, 2)], text=text, height=0.125, width=9.0, layer="G-TEXT-GUIDE", style="Annotative")
    elif c.get("special") == "sanity":
        # Every line is read at build time. No user, PC or folder names: the guide is published.
        text = sanity_text(server.acad_status(), server.acad_diagnostics(log_lines=0), len(server.TOOL_DOCS))
        server.acad_add_mtext(point=[tx, round(by + BODY_DROP, 2)], text=text, height=0.125, width=9.0, layer="G-TEXT-GUIDE", style="Annotative")
    if c.get("special") == "commands" or c.get("sample") == "table037":
        draw_037(ox, bx, by, tx)


def write_raw_cells():
    """001, 003 and 006: the v5 wording (make_guide2_changes.md appendices and the v5 drawing)."""
    # 001 template, sheet 1 cell 1
    ox = sheet_ox(1)
    tx = ox + gs.COL_X[0] + 0.3
    labels = [(1.2, 24.9, "PAPER (LAYOUT)"), (2.6, 24.45, "VIEWPORT")]
    for x, y, text in labels:
        server.acad_add_text(point=[x, y], text=text, height=0.13, layer="G-GUIDE-TEXT", style="Annotative")
    server.acad_add_mtext(point=[1.0, 21.7], text="[DESCRIPTION OF IMAGE/ EXAMPLE ABOVE, SKIP SECTION IF THERE ARE NO REFERENCES.]",
                          height=0.12, width=9.0, layer="G-TEXT-GUIDE-GRAY", style="Annotative")
    server.acad_add_mtext(point=[0.66, 21.48], text="[NO TITLE]\\P\\pxi-3,l4,t4;-\\t[DESCRIPTION OF FEATURE\\P-\\tUSE BULLET POINTS\\P-\\tADD CLARIFICATIONS\\P-\\tASSUME THAT MCP USERS ARE POWER USERS BY DEFAULT\\P-\\tUSE UPPER CASE]",
                          height=0.125, width=9.0, layer="G-TEXT-GUIDE", style="Annotative")
    server.acad_add_mtext(point=[0.66, 19.78], text="NOT IN MCP YET: \\P\\pxi-3,l4,t4;-\\t[FEATURE] - [REASON, IF ANY]",
                          height=0.125, width=9.0, layer="G-TEXT-GUIDE", style="Annotative")
    # Defpoints notes (001 internal note, previews) are replayed from v5 by replay_v5_defpoints().
    # 003 how this guide works, sheet 1 cell 3
    tx3 = gs.COL_X[2] + 0.3
    server.acad_add_mtext(point=[tx3 + 0.0, 21.5], text="\\pxi-3,l3,t3;1.\\tEACH SHEET'S DRAWING LIVES IN MODEL SPACE, IN ITS OWN 31.5 X 28.5 IN AREA.  THE FOUR AREAS SIT SIDE BY SIDE; SHEET OUTLINES MARK THEM ON A LAYER THAT DOES NOT PLOT.\\P2.\\tEACH LAYOUT HAS ONE VIEWPORT OVER ITS OWN AREA AT 1:1, SO THE PRINT SHOWS THAT AREA AND NOTHING ELSE.\\P3.\\tPAPER SPACE HOLDS ONLY THE FRAME, TITLE BLOCK, VERSION LOG AND NOTES.\\P4.\\tSTATUS TAGS: LIVE CHECKED IN AUTOCAD, BUILT NOT YET LIVE, NOT IN MCP YET NOT BUILT.\\P5.\\tA NEW VERSION TAKES THE NEXT LABEL. LABELS ARE NEVER REUSED.",
                          height=0.125, width=9.0, layer="G-TEXT-GUIDE", style="Annotative")
    # The 003 diagram labels (MODEL AREA, VIEWPORT AT 1:1, PAPER: FRAME..., caption) come from the gs:b15 sample
    # in draw_cell. Writing them here as well printed every label twice, so they are not written again.
    server.acad_add_mtext(point=[tx3 + 0.0, 19.8], text="NOT IN MCP YET: \\P\\pxi-3,l4,t4;-\\tAUTOMATIC REFRESH OF THE STATUSES: REBUILD THE GUIDE TO REFRESH THEM.",
                          height=0.125, width=9.0, layer="G-TEXT-GUIDE", style="Annotative")
    # 006 responsibilities: see the next block (kept from before)
    _write_006()


def _write_006():
    """006: the disclaimer body (emphasis and Arial code kept as reviewed)."""
    # 006 (sheet 1, from the cell grid: col 2, row 1). Body sits 0.87 in under the title, as in v5.
    sheet6, col6, row6 = cell_grid(6)
    tx = sheet_ox(sheet6) + gs.COL_X[col6] + 0.3
    server.acad_add_mtext(point=[tx, round(ROW_TITLE[row6] - 0.87, 2)],
                          text="IT'S FINE TO DOODLE AND HAVE FUN, BUT ARCHITECTURE WORK SHOULD BE PERFORMED BY OR UNDER SUPERVISION OF LICENSED ARCHITECT\\P\\pxi-3,l3,t3;\\PTHIS IS IN BETA MODE, \\P\\pi0,l0,tz;TESTING ON CAD 2026, 2027\\PSAVE OFTEN, EXPECT CRASHES.\\P\\pi-3,l3,t3;\\P\\pi0,l0,tz;{\\fArial|b1|i0|c0|p34;DO NOT TRUST THIS WITH ANYTHING\\PASSUME NO SECURITY FOR NOW.}\\P\\POBSERVATIONS: AI LIKES TITLE CASE\\P\\P\\pi-3,l3,t3;11/24/26",
                          height=0.25, width=9.0, layer="G-TEXT-GUIDE", style="Annotative")


def draw_037(ox, bx, by, tx):
    """Hand-drawn table of tool groups, status on the left (see the change list, section 037)."""
    X0, XS, X1 = ox + bx + 0.2, ox + bx + 3.2, ox + bx + 9.8
    ROW = 1.3  # 16 rows fit between the top line (25.1) and the bottom of the cell
    rows = [
        ("REVIEWED", "SESSION: PING, STATUS, DIAGNOSTICS"),
        ("REVIEWED", "FILES: OPEN, SAVE, SAVE AS, CLOSE (SAVE WAS BLOCKED ONCE BY A LOCK FILE)"),
        ("REVIEWED", "LAYERS: CREATE, SET, LIST, LINETYPES"),
        ("REVIEWED", "ENTITIES AND QUERY: LINES, POLYLINES, CIRCLES, SPLINES, COUNT, EXTENTS, GEOMETRY"),
        ("REVIEWED", "LAYOUTS: LIST, CREATE, SET CURRENT, VIEWPORTS, LAYOUT INFO"),
        ("LIVE", "MARKUP: DIMENSIONS, LABELS, LEADERS"),
        ("BUILT", "EDIT: TRANSFORM (MOVE, COPY, ROTATE, SCALE, MIRROR, ERASE), OFFSET"),
        ("BUILT", "HATCH AND SPLINE"),
        ("REVIEWED", "BLOCKS: INSERT, LIST, ATTRIBUTES, IMPORT, LIBRARY"),
        ("REVIEWED", "TEXT: ADD TEXT, ADD MTEXT, FIND AND REPLACE"),
        ("FIXED", "PLOT TO PDF (FIXED IN V1.14; VERIFY THE PDF SIZE)"),
        ("BUILT", "NEW DRAWING (ACAD.DWT), REGEN, CHANGE LAYER OF AN OBJECT, SET VIEWPORT VIEW"),
        ("BUILT", "PAGE SETUP: GET, SET CENTRE AND PLOT TYPE, CREATE AND APPLY A NAMED SETUP"),
        ("REVIEWED", "LAYOUT FRAMES: BUILD SHEET, SHEET OUTLINE, SHEET VIEWPORT, PAPER TEXT"),
        ("NOT IN MCP", "PDF UNDERLAY; TRIM AND FILLET OF CURVES AND POLYLINES; UNDO AND ZOOM (REMOVED)"),
    ]
    colour = {"LIVE": 3, "BUILT": 8, "REVIEWED": 5, "FIXED": 30, "NOT IN MCP": 6}
    n = len(rows)
    ys = [25.1 - k * ROW for k in range(n + 2)]  # absolute sheet y, top line first
    for y in ys:
        server.acad_add_line(start=[X0, y], end=[X1, y], layer="G-GUIDE-BORDER")
    for x in (X0, XS, X1):
        server.acad_add_line(start=[x, ys[0]], end=[x, ys[-1]], layer="G-GUIDE-BORDER")
    server.acad_add_mtext(point=[X0 + 0.2, ys[0] - 0.2], text="STATUS", height=0.125, width=2.8, layer="G-TEXT-GUIDE", style="Annotative")
    server.acad_add_mtext(point=[XS + 0.2, ys[0] - 0.2], text="TOOL GROUP", height=0.125, width=6.3, layer="G-TEXT-GUIDE", style="Annotative")
    for k, (status, tools) in enumerate(rows, start=1):
        y = ys[k] - 0.2
        server.acad_add_mtext(point=[X0 + 0.2, y], text=f"\\C{colour[status]};{status}\\C4;", height=0.125, width=2.8, layer="G-TEXT-GUIDE", style="Annotative")
        server.acad_add_mtext(point=[XS + 0.2, y], text=tools, height=0.125, width=6.3, layer="G-TEXT-GUIDE", style="Annotative")


def draw_sheet_headers(sheet, topic):
    """The two header lines at the top of each sheet in model space, as in v5 (positions copied from v5):
    the title line (height 0.5) at 0.4 in from the sheet's left edge and 27.65 in up, and a key line under it."""
    ox = sheet_ox(sheet)
    server.acad_add_text(point=[round(ox + 0.4, 2), 27.65],
                         text=f"SHIMMYCAD MCP GUIDE [PAGE {sheet} OF {SHEETS}] - {topic}",
                         height=0.5, layer="G-TEXT-GUIDE", style="Annotative")
    server.acad_add_text(point=[round(ox + 0.4, 2), 27.15],
                         text="EVERY SAMPLE WAS DRAWN BY THE MCP TOOL NAMED ON ITS BOX. GREEN = CHECKED LIVE, GRAY = BUILT, RED = BAD/ NEEDS ATTENTION",
                         height=0.125, layer="G-TEXT-GUIDE-GRAY", style="Annotative")


def build_sheet_layout(sheet, notes, topic, version_lines):
    name = f"MCP_GUIDE_{sheet}"
    gs.ensure_layout(server, name)
    ox = sheet_ox(sheet)
    server.acad_set_current_layout(name)
    server.acad_build_sheet(layout=name, title=topic, sheet_number=str(sheet), project=PROJECT, date=TODAY,
                            notes=[], model_center=[ox + AREA_W / 2, AREA_H / 2], scale_factor=1.0,
                            width_in=SHEET_W, height_in=SHEET_H)
    # Sheet outline: sheets 1-5 already have their border from the v5 replay (G-CELL-BORDER-NPLT), so no second
    # outline is drawn there (it was a duplicate). Sheets 6-7 get one, moved from the plugin's layer to G-CELL-BORDER-NPLT.
    if sheet > V5_SHEETS:
        outline = server.acad_add_sheet_outline(name=f"SHEET {sheet} OF {SHEETS}", x_in=ox, y_in=0.0,
                                                width_in=AREA_W, height_in=AREA_H)
        server.acad_change_layer(handle=outline["handle"], layer="G-CELL-BORDER-NPLT")
        # The tool returns only the outline's handle. Move its name label too: it is the text left on the plugin's layer.
        for left in server.acad_list_entities(entity_type="text", layer="SHIMMY_SHEET_OUTLINE")["entities"]:
            server.acad_change_layer(handle=left["handle"], layer="G-CELL-BORDER-NPLT")
    # Point the sheet viewport at its own sheet area at 1:1 (explicit, so it does not depend on the defaults).
    for item in server.acad_get_geometry(space=name, limit=5000)["items"]:
        if item.get("type") == "viewport" and abs(item.get("width", 0) - AREA_W) < 0.05 and abs(item.get("height", 0) - AREA_H) < 0.05:
            server.acad_set_viewport_view(handle=item["handle"], view_center=[ox + AREA_W / 2, AREA_H / 2], scale=1.0)
    # The builder leaves extra viewports behind (a full-paper one and a zoomed-out one).
    # Keep only the sheet viewport (31.5 x 28.5 in) so each layout shows just its own sheet.
    for item in server.acad_get_geometry(space=name, limit=5000)["items"]:
        if item.get("type") != "viewport":
            continue
        is_sheet = abs(item.get("width", 0) - AREA_W) < 0.05 and abs(item.get("height", 0) - AREA_H) < 0.05
        if not is_sheet:
            try:
                server.acad_transform(handle=item["handle"], op="erase", confirm=True)
            except Exception as exc:
                print("  could not remove viewport", item["handle"], str(exc)[:80])
    # The sheet builder writes its own title, number, version and notes as single-line text.
    # Remove those so only the MText below remains (labels PROJECT, TITLE, SHEET, DATE, VERSION LOG stay).
    geo = server.acad_get_geometry(space=name, limit=5000)
    for item in geo["items"]:
        if item.get("type") != "text" or "position" not in item:
            continue
        x, y = item["position"][0], item["position"][1]
        builder_value = abs(x - 37.65) < 0.05 and any(abs(y - v) < 0.05 for v in (26.9, 22.8, 18.1, 17.8, 17.5))
        builder_notes = abs(x - 32.7) < 0.05 and 26.0 < y < 29.5
        if builder_value or builder_notes:
            server.acad_transform(handle=item["handle"], op="erase", confirm=True)
    # Title block as MText, 3.5 in wide so titles wrap inside the box (v5 layout)
    W = 3.5
    server.acad_add_mtext(layout=name, point=[37.65, 26.9], text=topic, height=0.4, width=W, layer="G-TEXT-GUIDE", style="Annotative", color_index=7)
    server.acad_add_mtext(layout=name, point=[37.65, 22.8], text=str(sheet), height=1.4, width=W, layer="G-TEXT-GUIDE", style="Annotative", color_index=7)
    server.acad_add_mtext(layout=name, point=[37.65, 21.15], text=f"OF {SHEETS}", height=0.4, width=W, layer="G-TEXT-GUIDE", style="Annotative", color_index=7)
    server.acad_add_sheet_text(layout=name, items=[{"text": "VERSION LOG", "point": [37.65, 18.6], "height_in": 0.25}])
    server.acad_add_mtext(layout=name, point=[37.65, 18.1], text="\\P".join(version_lines), height=0.2, width=W, layer="G-TEXT-GUIDE", style="Annotative", color_index=7)
    server.acad_add_mtext(layout=name, point=[32.7, 28.9], text="\\P".join(notes), height=0.2, width=4.2, layer="G-TEXT-GUIDE", style="Annotative", color_index=7)
    return name


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else next_label()
    dwg = OUT_DIR / f"{GUIDE_PREFIX}_{label}.dwg"
    pdf = OUT_DIR / f"{GUIDE_PREFIX}_{label}.pdf"
    if dwg.exists() or pdf.exists() or any(TEST_ROOT.glob(f"*/*_{label}.*")):
        sys.exit(f"{label} already exists under {TEST_ROOT}. Labels are never reused; pass a new one.")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Building MCP Guide {label}: {SHEETS} sheets, cells 001 to 045")

    make_xref_sample()
    print("  new drawing:", server.acad_new_drawing()["name"])
    add_layers()
    print("  layers ok")

    topics = {1: "BASICS", 2: "DRAW AND EDIT", 3: "ANNOTATE", 4: "PAPER SPACE", 5: "MISC. TOOLS", 6: "NEW TOOLS"}
    ranges = {1: "1-9", 2: "10-18", 3: "19-27", 4: "28-36", 5: "37-45", 6: "46-54"}
    version_lines = ["V1.18 4 sheets", "V1.18 plot 42x30", "V1.18 1:1 layouts", "V5 5 sheets, cells 001-045",
                     "V2.14 sheet 6 added, cells 046-048",
                     "V5 page setup 30x42 PDF", f"{label} built by make_guide_dwg_v4.py"]
    global OUTPUT_NAME
    OUTPUT_NAME = dwg.name
    names = []
    for sheet in range(1, SHEETS + 1):
        notes = ["\\C6;NOTES\\C4;", "", f"1. Panels {ranges[sheet]} tools", "2. Green = LIVE", "3. Grey = BUILT",
                 "4. Magenta = NOT IN MCP", "5. Model area 1:1"]
        names.append(build_sheet_layout(sheet, notes, topics[sheet], version_lines))
        print("  layout", names[-1], "ok")

    for num, c in CELLS.items():
        if c is None:
            continue
        draw_cell(num, c)
        if c.get("special") or c.get("sample") == "table037":
            write_special(num, c)
    write_raw_cells()
    replay_v5_frames()
    replay_v5_defpoints()
    print("  cells ok")

    # Final pass: remove any viewport that is not the sheet viewport (the builder can add one after the layout is drawn).
    for name in names:
        for item in server.acad_get_geometry(space=name, limit=5000)["items"]:
            if item.get("type") == "viewport" and not (abs(item.get("width", 0) - AREA_W) < 0.05 and abs(item.get("height", 0) - AREA_H) < 0.05):
                try:
                    server.acad_transform(handle=item["handle"], op="erase", confirm=True)
                except Exception as exc:
                    print("  could not remove viewport", name, item["handle"], str(exc)[:80])
    print("  stray viewports removed")

    server.acad_create_page_setup(name="30x42 PDF", plotter="DWG To PDF.pc3", paper="ARCH_E1_(30.00_x_42.00_Inches)", centred=False)
    server.acad_apply_page_setup(name="30x42 PDF", layouts=names)
    print("  page setup applied")

    server.acad_save_as(str(dwg))
    print("OK saved DWG:", dwg)

    parts_dir = OUT_DIR / f"_parts_{GUIDE_PREFIX}_{label}"
    parts_dir.mkdir(parents=True, exist_ok=True)
    parts = []
    for n, name in enumerate(names, 1):
        out = parts_dir / f"sheet_{n}.pdf"
        server.acad_set_current_layout(name)
        strip_stray_viewports(name)  # making a layout current can recreate the default viewport
        set_sheet_view(name, sheet_ox(n))  # making a layout current can also reset the sheet view centre
        server.acad_plot_pdf(layout=name, path=str(out))
        if gs.wait_for_pdf(out):
            parts.append(out)
        else:
            print("  plot not finished:", name)
    if len(parts) == len(names):
        gs.merge_pdfs(parts, pdf)
        for part in parts:
            part.unlink(missing_ok=True)
        try:
            parts_dir.rmdir()
        except OSError:
            pass
        print("OK PDF:", pdf)
    print(f"Done. MCP Guide {label}.")


def set_sheet_view(name, ox):
    """Put the sheet viewport on its own sheet area at 1:1 (centre at the sheet's middle)."""
    for item in server.acad_get_geometry(space=name, limit=5000)["items"]:
        if item.get("type") == "viewport" and abs(item.get("width", 0) - AREA_W) < 0.05 and abs(item.get("height", 0) - AREA_H) < 0.05:
            server.acad_set_viewport_view(handle=item["handle"], view_center=[ox + AREA_W / 2, AREA_H / 2], scale=1.0)


def strip_stray_viewports(name):
    """Erase every viewport on a layout that is not the 31.5 x 28.5 in sheet viewport."""
    for item in server.acad_get_geometry(space=name, limit=5000)["items"]:
        if item.get("type") != "viewport":
            continue
        if abs(item.get("width", 0) - AREA_W) < 0.05 and abs(item.get("height", 0) - AREA_H) < 0.05:
            continue
        try:
            server.acad_transform(handle=item["handle"], op="erase", confirm=True)
        except Exception as exc:
            print("  could not remove viewport", name, item["handle"], str(exc)[:80])


def next_label():
    """Next V3.nn after the highest one used in any dated folder under Test (the V3 series starts at V3.01).
    Counts both the older MCP_Guide_V3.nn names and the SHIMMYCAD_MCP_GUIDE_V3.nn names."""
    pattern = re.compile(r"(?:MCP_Guide|SHIMMYCAD_MCP_GUIDE)_V3\.(\d+)\.(dwg|pdf)$")
    used = [int(m.group(1)) for f in TEST_ROOT.glob("*/*_V3.*") if (m := pattern.search(f.name))]
    return f"V3.{max(used, default=0) + 1:02d}"


if __name__ == "__main__":
    main()


