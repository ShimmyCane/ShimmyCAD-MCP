"""Capability sheet renderer. Writes a multi-page PDF (or PNG pages) from AutoCAD's own geometry.

Pages:
  1. Drawing      - model space at true scale (1 drawing inch = 1 paper inch), scale bar, legend.
  2. Layout       - the paper at true scale, each viewport clipped to its frame, with its scale annotated.
  3. Capabilities - the numbered workflow (1 Connect, 2 Draw, 3 Mark up, 4 Layout, 5 Output): each capability
                    with its tools and its status from the last live run.

Module map: this file draws. Geometry comes from the plugin (Handlers.Geometry.cs). Each item is drawn in its own
try/except, so one bad item is logged and reported, not fatal.
Units: drawing units are inches (imperial). Markups (dimensions, labels, leaders) draw in red.
Fonts: Bahnschrift (headings), Segoe UI (text), Consolas (tools and log). Falls back to DejaVu if missing.
Companion, not replacement: the sheet says what the MCP did and how it tested. The drafter checks the drawing.
"""

from __future__ import annotations

import logging
import math
import textwrap
from pathlib import Path
from typing import Any, Iterable

log = logging.getLogger("shimmy_acad.sheet")

PAGE_W, PAGE_H = 8.5, 11.0
MARGIN = 0.6
INK = "#1b1b1b"
MUTED = "#5c5c5c"
RULE = "#9a9a9a"
MARKUP = "#c00000"
PASS_C, FAIL_C, WAIT_C = "#1e7b34", "#b3261e", "#7d7d7d"
ACI = {1: "#d00000", 2: "#b8a000", 3: "#00843d", 4: "#00838f", 5: "#1747c4", 6: "#a0139c", 7: INK}
MARKUP_TYPES = {"dimension", "label", "leader"}
ARC_SEGMENTS = 32
FONT_HEAD = ["Bahnschrift", "Segoe UI Semibold", "Arial", "DejaVu Sans"]
FONT_TEXT = ["Segoe UI", "Arial", "Calibri", "DejaVu Sans"]
FONT_MONO = ["Consolas", "Courier New", "DejaVu Sans Mono"]

# The workflow. A capability's status comes from the live results whose name contains one of its keywords.
# Each item: (label, keywords for matching results, tool names shown on the sheet).
WORKFLOW: list[dict[str, Any]] = [
    {"step": "1", "title": "CONNECT", "items": [
        ("Ping and status", ["ping", "status"], "acad_ping · acad_status"),
        ("Diagnostics report", ["diagnostics"], "acad_diagnostics"),
        ("Open, save, save as, close", ["save", "close", "open"], "acad_open · acad_save · acad_save_as · acad_close"),
    ]},
    {"step": "2", "title": "DRAW", "items": [
        ("Lines", ["line (", "diagonal", "line count"], "acad_add_line"),
        ("Polylines, arcs by bulge", ["polyline", "zigzag", "rectangle", "arc"], "acad_add_polyline"),
        ("Layers: create, set, list", ["layer"], "acad_create_layer · acad_set_layer · acad_list_layers"),
        ("List, count, extents", ["count", "list entities", "extents", "list 2", "list on draw"],
         "acad_list_entities · acad_count_entities · acad_get_extents"),
        ("Read back full geometry", ["get_geometry model"], "acad_get_geometry"),
    ]},
    {"step": "3", "title": "MARK UP", "items": [
        ("Dimensions, measured by AutoCAD", ["dimension"], "acad_add_markup  kind=dimension"),
        ("Text labels", ["label"], "acad_add_markup  kind=label"),
        ("Leaders with arrows", ["leader"], "acad_add_markup  kind=leader"),
    ]},
    {"step": "4", "title": "LAYOUT", "items": [
        ("Layouts: 24x36, 30x42, custom", ["layout"], "acad_create_layout · acad_list_layouts"),
        ("Viewports at a set scale", ["viewport"], "acad_add_viewport"),
        ("Switch layouts", ["set current layout"], "acad_set_current_layout"),
    ]},
    {"step": "5", "title": "OUTPUT", "items": [
        ("Save .dwg", ["save to same file", "save_as test"], "acad_save · acad_save_as"),
        ("AutoCAD PDF plot", ["plot layout"], "acad_plot_pdf"),
        ("This PDF sheet", ["export capability"], "acad_export_sheet_pdf"),
    ]},
]

# What the tool is for, in a drafter's words. Shown in the band on page 3.
BAND = [
    ("Good for", "Repetitive setup: layers, colours and linetypes. Dimension checks on lines. "
                 "Laying out sheets at a known scale. A PDF of the drawing for review."),
    ("Not for", "Design decisions, code checks, or anything that leaves the drafter out. "
                "Every result is for you to review in AutoCAD before it goes anywhere."),
    ("Needs", "AutoCAD 2027 open on this PC with the ShimmyBridge plugin loaded (SHIMMYSTART). "
              "The DWG To PDF plotter must be installed for PDF output."),
]


# ---------- Geometry helpers ----------

def bulge_arc_points(p1: tuple[float, float], p2: tuple[float, float], bulge: float,
                     segments: int = ARC_SEGMENTS) -> list[tuple[float, float]]:
    """Points along the arc from p1 to p2 with an AutoCAD bulge (= tan(sweep / 4)).
    Positive bulge sweeps counter-clockwise from p1 to p2. Zero bulge is a straight segment."""
    x1, y1 = p1
    x2, y2 = p2
    if abs(bulge) < 1e-12:
        return [p1, p2]
    dx, dy = x2 - x1, y2 - y1
    chord = math.hypot(dx, dy)
    if chord < 1e-12:
        return [p1]
    sweep = 4.0 * math.atan(bulge)
    phi = abs(sweep)
    left = (-dy / chord, dx / chord)
    mid = ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
    centre_offset = (chord / 2.0) / math.tan(phi / 2.0) * (1 if bulge > 0 else -1)
    cx = mid[0] + left[0] * centre_offset
    cy = mid[1] + left[1] * centre_offset
    radius = (chord / 2.0) / math.sin(phi / 2.0)
    a0 = math.atan2(y1 - cy, x1 - cx)
    return [(cx + radius * math.cos(a0 + sweep * k / segments),
             cy + radius * math.sin(a0 + sweep * k / segments)) for k in range(segments + 1)]


def _polyline_points(item: dict[str, Any]) -> list[tuple[float, float]]:
    verts = item.get("vertices") or []
    closed = bool(item.get("closed"))
    n = len(verts)
    pts: list[tuple[float, float]] = []
    for i in range(n):
        if i == n - 1 and not closed:
            pts.append((float(verts[i][0]), float(verts[i][1])))
            break
        p = (float(verts[i][0]), float(verts[i][1]))
        q = (float(verts[(i + 1) % n][0]), float(verts[(i + 1) % n][1]))
        bulge = float(verts[i][2]) if len(verts[i]) > 2 else 0.0
        pts.extend(bulge_arc_points(p, q, bulge)[:-1])
    if closed and n:
        pts.append(pts[0])
    return pts


def _collect_points(items: Iterable[dict[str, Any]]) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for item in items:
        kind = item.get("type")
        try:
            if kind == "line":
                pts += [tuple(item["start"][:2]), tuple(item["end"][:2])]
            elif kind == "polyline":
                pts += _polyline_points(item)
            elif kind in ("circle", "arc"):
                cx, cy = item["center"][:2]
                r = float(item["radius"])
                pts += [(cx - r, cy - r), (cx + r, cy + r)]
            elif kind in ("text", "mtext"):
                pts.append(tuple(item["position"][:2]))
            elif kind == "dimension":
                pts += [tuple(item["xline1"][:2]), tuple(item["xline2"][:2]), tuple(item["dim_line"][:2])]
        except (KeyError, TypeError, ValueError, IndexError) as exc:
            log.warning("sheet: could not read bounds of %s item %s: %s", kind, item.get("handle"), exc)
    return [(float(x), float(y)) for x, y in pts]


def _ink(color_index: Any, kind: str) -> str:
    if kind in MARKUP_TYPES:
        return MARKUP
    try:
        return ACI.get(int(color_index), INK)
    except (TypeError, ValueError):
        return INK


def _transform_item(item: dict[str, Any], fx, fy, k: float) -> dict[str, Any]:
    """Maps a model item into paper space: point p -> fx(p), fy(p); lengths scale by k."""
    kind = item.get("type")
    out = dict(item)
    if kind == "line":
        out["start"] = [fx(item["start"][0]), fy(item["start"][1])]
        out["end"] = [fx(item["end"][0]), fy(item["end"][1])]
    elif kind == "polyline":
        out["vertices"] = [[fx(v[0]), fy(v[1])] + list(v[2:3]) for v in item["vertices"]]
    elif kind in ("circle", "arc"):
        out["center"] = [fx(item["center"][0]), fy(item["center"][1])]
        out["radius"] = float(item["radius"]) * k
    elif kind in ("text", "mtext"):
        out["position"] = [fx(item["position"][0]), fy(item["position"][1])]
        out["height"] = float(item.get("height") or 0.1) * k
    elif kind == "dimension":
        out["xline1"] = [fx(item["xline1"][0]), fy(item["xline1"][1])]
        out["xline2"] = [fx(item["xline2"][0]), fy(item["xline2"][1])]
        out["dim_line"] = [fx(item["dim_line"][0]), fy(item["dim_line"][1])]
    return out


# ---------- Text helpers ----------

def _wrap(text: str, width_in: float, size_pt: float, mono: bool = False) -> list[str]:
    """Wraps so the text fits the box. Average glyph width is about 0.52 em (0.6 for monospace)."""
    em_in = size_pt / 72.0
    chars = max(8, int(width_in / (em_in * (0.6 if mono else 0.52))))
    out: list[str] = []
    for para in str(text).split("\n"):
        # Never split a word: tool names stay whole, and a too-long word simply runs over, rather than breaking mid-name.
        out += textwrap.wrap(para, width=chars, break_long_words=False, break_on_hyphens=False) or [""]
    return out


class _Page:
    """Figure plus helpers that place things in inches from the bottom-left of the page."""

    def __init__(self, fig, fonts: dict[str, Any]) -> None:
        self.fig = fig
        self.fonts = fonts

    def text(self, x: float, y: float, s: str, size: float = 8, *, font: str = "text", color: str = INK,
             weight: str = "normal", ha: str = "left", va: str = "baseline", **kw) -> None:
        # Bahnschrift ships without a bold weight, so headings render at normal weight instead of warning.
        if font == "head":
            weight = "normal"
        self.fig.text(x / PAGE_W, y / PAGE_H, s, fontsize=size, color=color, weight=weight,
                      ha=ha, va=va, family=self.fonts[font], **kw)

    def block(self, x: float, y_top: float, width: float, s: str, size: float = 7.5, *, font: str = "text",
              color: str = INK, leading: float = 1.4, weight: str = "normal") -> float:
        """Writes wrapped text whose top edge is y_top. Returns the y just below the last line."""
        mono = font == "mono"
        lines = _wrap(s, width, size, mono=mono)
        step = size * leading / 72.0
        y = y_top - size / 72.0
        for line in lines:
            self.text(x, y, line, size, font=font, color=color, weight=weight)
            y -= step
        return y + step - size / 72.0 * 0.35

    def rule(self, x1: float, y1: float, x2: float, y2: float, color: str = RULE, lw: float = 0.6) -> None:
        from matplotlib.lines import Line2D

        self.fig.add_artist(Line2D([x1 / PAGE_W, x2 / PAGE_W], [y1 / PAGE_H, y2 / PAGE_H],
                                   transform=self.fig.transFigure, color=color, lw=lw))

    def box(self, x: float, y: float, w: float, h: float, *, edge: str = INK, lw: float = 0.8,
            face: str = "none") -> None:
        from matplotlib.patches import Rectangle

        self.fig.add_artist(Rectangle((x / PAGE_W, y / PAGE_H), w / PAGE_W, h / PAGE_H,
                                      transform=self.fig.transFigure, fill=face != "none",
                                      facecolor=face, edgecolor=edge, linewidth=lw))

    def header(self, title: str, subtitle: str, page_no: int, total: int, run_label: str) -> None:
        self.text(MARGIN, 10.42, title, 19, font="head")
        self.text(MARGIN, 10.12, subtitle, 9, color=MUTED)
        self.rule(MARGIN, 10.02, PAGE_W - MARGIN, 10.02, color=INK, lw=0.9)
        self.text(PAGE_W - MARGIN, 10.42, run_label, 9, font="head", color=MUTED, ha="right")
        self.text(PAGE_W - MARGIN, 10.12, f"Page {page_no} of {total}", 8, color=MUTED, ha="right")

    def version_log(self, rows: list[str], x_right: float = PAGE_W - MARGIN, bottom: float = 0.45,
                    width: float = 2.95) -> float:
        """Lower-right log box. Its height grows with the rows, so nothing is cut off. Returns its top edge."""
        lines: list[str] = []
        for row in rows:
            wrapped = _wrap(row, width - 0.24, 6.8, mono=True)
            lines += [wrapped[0]] + ["  " + w for w in wrapped[1:]]
        line_h = 6.8 * 1.5 / 72.0
        height = 0.42 + line_h * len(lines) + 0.12
        x = x_right - width
        self.box(x, bottom, width, height, edge=INK, lw=0.9)
        self.text(x + 0.12, bottom + height - 0.22, "VERSION LOG", 8.5, font="head")
        self.rule(x + 0.12, bottom + height - 0.3, x_right - 0.12, bottom + height - 0.3, color=RULE)
        y = bottom + height - 0.46
        for line in lines:
            self.text(x + 0.12, y, line, 6.8, font="mono", color=INK)
            y -= line_h
        return bottom + height


def _fonts() -> dict[str, Any]:
    """Pick installed fonts. Falls back quietly to DejaVu, which ships with matplotlib."""
    from matplotlib import font_manager

    installed = {f.name for f in font_manager.fontManager.ttflist}

    def pick(options: list[str]) -> str:
        return next((name for name in options if name in installed), "DejaVu Sans")

    chosen = {"head": pick(FONT_HEAD), "text": pick(FONT_TEXT), "mono": pick(FONT_MONO)}
    log.debug("sheet fonts: %s", chosen)
    return chosen


# ---------- Page 1: drawing at true scale ----------

def _draw_drawing_page(fig, geometry: dict[str, Any], meta: dict[str, Any], fonts: dict[str, Any],
                       page_no: int, total: int) -> dict[str, Any]:
    page = _Page(fig, fonts)
    page.header("Drawing", "Model space, drawn in AutoCAD 2027, shown at true scale",
                page_no, total, meta.get("run_label", ""))

    items = list(geometry.get("items") or [])
    pts = _collect_points(items)
    box_x, box_y, box_w, box_h = MARGIN, 2.85, PAGE_W - 2 * MARGIN, 6.95
    drawn, failed = 0, []

    if not pts:
        page.text(PAGE_W / 2, box_y + box_h / 2, "No geometry in this drawing yet", 11, color=MUTED, ha="center")
    else:
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
        span_x = max(max_x - min_x, 1e-6)
        span_y = max(max_y - min_y, 1e-6)
        s = min(box_w / span_x, box_h / span_y) * 0.9          # paper inches per drawing inch (true scale)
        ax_w, ax_h = span_x * s, span_y * s
        ax_x = box_x + (box_w - ax_w) / 2
        ax_y = box_y + (box_h - ax_h) / 2
        ax = fig.add_axes([ax_x / PAGE_W, ax_y / PAGE_H, ax_w / PAGE_W, ax_h / PAGE_H])
        ax.set_axis_off()
        ax.set_xlim(min_x, max_x)
        ax.set_ylim(min_y, max_y)
        ax.set_aspect("equal", adjustable="box")
        pt_per_unit = s * 72.0

        for index, item in enumerate(items):
            kind = item.get("type", "?")
            try:
                _draw_item(ax, item, pt_per_unit)
                drawn += 1
            except Exception as exc:  # per-item trap
                failed.append(f"{index}:{kind}:{item.get('handle')}")
                log.warning("sheet: item %d (%s, handle %s) failed: %s", index, kind, item.get("handle"), exc,
                            exc_info=True)

        # Scale bar in true drawing units, so it measures the sheet.
        bar_len = _nice_length(span_x / 4)
        bx, by = ax_x, ax_y - 0.22
        page.rule(bx, by, bx + bar_len * s, by, color=INK, lw=1.2)
        for tick in (0, bar_len):
            page.rule(bx + tick * s, by - 0.04, bx + tick * s, by + 0.04, color=INK, lw=0.8)
        page.text(bx, by - 0.14, "0", 6.8, color=MUTED)
        page.text(bx + bar_len * s, by - 0.14, f'{bar_len:g} in', 6.8, color=MUTED, ha="right")
        page.text(bx + bar_len * s + 0.12, by - 0.02, "True scale: drawing inches = paper inches",
                  6.8, color=MUTED)

        # Panel title bar under the drawing, spanning its full extent (the grid convention in the references).
        bar_y = ax_y + ax_h + 0.14
        page.rule(ax_x, bar_y, ax_x + ax_w, bar_y, color=INK, lw=1.2)
        page.text(ax_x, bar_y + 0.07, "1   MODEL SPACE  ·  TRUE SCALE  ·  DRAWING INCHES", 7.5, font="head")

    _legend(page, MARGIN, 2.62)
    return {"drawn": drawn, "failed": failed}


def _title_block(page: _Page, meta: dict[str, Any], sheet_name: str, page_no: int, total: int) -> None:
    """Lower-left title block: project, sheet, run and sheet number, ruled in cells like a drawing title block."""
    x, y, w, h = MARGIN, 0.45, 4.2, 1.2
    page.box(x, y, w, h, edge=INK, lw=0.9)
    rows = [
        ("PROJECT", "Shimmy ACAD2027 MCP · companion for drafters"),
        ("SHEET", sheet_name.upper()),
        ("RUN", str(meta.get("run_label", ""))),
        ("SHEET NO", f"{page_no} OF {total}"),
    ]
    row_h = h / len(rows)
    for i, (label, value) in enumerate(rows):
        top = y + h - i * row_h
        if i:
            page.rule(x, top, x + w, top, color=INK, lw=0.5)
        page.text(x + 0.1, top - 0.2, label, 6.5, font="head", color=MUTED)
        page.text(x + 1.0, top - 0.2, value, 8, font="head")


def _nice_length(raw: float) -> float:
    if raw <= 0:
        return 1.0
    magnitude = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 5, 10):
        if m * magnitude >= raw:
            return m * magnitude
    return 10 * magnitude


def _legend(page: _Page, x: float, top: float) -> None:
    page.text(x, top, "How to read this sheet", 9, font="head")
    rows = [
        (INK, "Black: geometry as AutoCAD holds it (coloured by its colour index)."),
        (MARKUP, "Red: markups, with dimensions measured by AutoCAD."),
        ("#00843d", "Green, blue, magenta: other colour indices from the drawing."),
    ]
    y = top - 0.26
    for colour, text in rows:
        page.rule(x, y + 0.04, x + 0.35, y + 0.04, color=colour, lw=1.4)
        y = page.block(x + 0.48, y + 0.08, 3.7, text, 7.5) - 0.08


# ---------- Page 2: layout at true scale ----------

def _draw_layout_page(fig, layout: dict[str, Any], meta: dict[str, Any], fonts: dict[str, Any],
                      page_no: int, total: int) -> dict[str, Any]:
    from matplotlib.patches import Rectangle

    page = _Page(fig, fonts)
    paper = layout.get("paper_size") or {}
    pw, ph = float(paper.get("width", 24)), float(paper.get("height", 36))
    name = layout.get("space", "Layout")
    page.header("Layout", f"{name} · paper {pw:g} x {ph:g} in · viewports clipped to their frames",
                page_no, total, meta.get("run_label", ""))

    box_x, box_y, box_w, box_h = MARGIN, 2.85, PAGE_W - 2 * MARGIN, 6.95
    s = min(box_w / pw, box_h / ph) * 0.92
    px = box_x + (box_w - pw * s) / 2
    py = box_y + (box_h - ph * s) / 2

    ax = fig.add_axes([px / PAGE_W, py / PAGE_H, pw * s / PAGE_W, ph * s / PAGE_H])
    ax.set_axis_off()
    ax.set_xlim(0, pw)
    ax.set_ylim(0, ph)
    ax.set_aspect("equal", adjustable="box")
    # The paper outline lives inside the axes, so the sheet's own artists draw over it.
    ax.add_patch(Rectangle((0, 0), pw, ph, fill=False, edgecolor=INK, linewidth=1.4, zorder=5))
    pt_per_paper_in = s * 72.0
    drawn, failed = 0, []

    viewports = [i for i in layout.get("items", []) if i.get("type") == "viewport" and i.get("number") != 1]
    model_items = list(layout.get("model_items") or [])
    for vi, vp in enumerate(viewports, start=1):
        try:
            cx, cy = vp["center"][:2]
            w, h = float(vp["width"]), float(vp["height"])
            vcx, vcy = vp["view_center"][:2]
            k = float(vp.get("custom_scale") or 1.0)      # paper inches per drawing inch
            clip = Rectangle((cx - w / 2, cy - h / 2), w, h, transform=ax.transData)
            ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h, fill=False, edgecolor=RULE,
                                   linestyle=(0, (4, 3)), linewidth=0.8, zorder=4))
            fx = lambda x, cx=cx, vcx=vcx, k=k: cx + (x - vcx) * k
            fy = lambda y, cy=cy, vcy=vcy, k=k: cy + (y - vcy) * k
            for index, item in enumerate(model_items):
                try:
                    mapped = _transform_item(item, fx, fy, k)
                    artists = _draw_item(ax, mapped, pt_per_paper_in, return_artists=True)
                    for art in artists or []:
                        art.set_clip_path(clip)
                    drawn += 1
                except Exception as exc:
                    failed.append(f"vp{vi}:{index}:{item.get('handle')}")
                    log.warning("sheet: layout item %d in viewport %d failed: %s", index, vi, exc, exc_info=True)
            scale_txt = f"VIEWPORT {vi}   SCALE 1:{1 / k:g}" if k else f"VIEWPORT {vi}"
            ax.text(cx - w / 2, cy - h / 2 - 0.12 / s, scale_txt, fontsize=6.8, family=fonts["mono"],
                    color=MUTED, ha="left", va="top")
        except Exception as exc:
            failed.append(f"vp{vi}")
            log.warning("sheet: viewport %d failed: %s", vi, exc, exc_info=True)

    if not viewports:
        ax.text(pw / 2, ph / 2, "No viewports on this layout yet", fontsize=10, color=MUTED, ha="center")
    page.text(px, py - 0.22, f"Paper {pw:g} x {ph:g} in  ·  shown at true size on this sheet",
              6.8, color=MUTED)
    _layout_notes(page, MARGIN, 2.3, layout, viewports)
    return {"drawn": drawn, "failed": failed, "viewports": len(viewports)}


def _layout_notes(page: _Page, x: float, top: float, layout: dict[str, Any], viewports: list[dict]) -> None:
    page.text(x, top, "What this page shows", 9, font="head")
    lines = [
        f"Layout '{layout.get('space', '')}' with {len(viewports)} viewport(s), each at its own scale.",
        "Model geometry is shown inside each viewport frame, scaled from the drawing.",
        "Viewport 1 (the main one AutoCAD creates) is not drawn.",
    ]
    y = top - 0.26
    for line in lines:
        y = page.block(x, y + 0.08, 3.9, line, 7.5) - 0.06


# ---------- Page 3: capabilities ----------

def _status_for(keywords: list[str], results: list[dict[str, Any]]) -> tuple[str, int, int]:
    matched = [r for r in results if any(k in str(r.get("name", "")).lower() for k in keywords)]
    if not matched:
        return "NOT RUN", 0, 0
    passed = sum(1 for r in matched if r.get("passed"))
    fails = len(matched) - passed
    return ("PASS" if fails == 0 else "FAIL"), passed, fails


def _draw_capability_page(fig, meta: dict[str, Any], fonts: dict[str, Any], results: list[dict[str, Any]],
                          page_no: int, total: int) -> dict[str, Any]:
    page = _Page(fig, fonts)
    passed_all = sum(1 for r in results if r.get("passed"))
    page.header("Capabilities", "Five steps, one connection: what the MCP does, and how each part tested",
                page_no, total, meta.get("run_label", ""))
    summary = (f"{passed_all} of {len(results)} live checks passed in the last run" if results
               else "No live results supplied: every status shows NOT RUN")
    page.text(MARGIN, 9.78, summary, 8.5, color=MUTED)

    gap = 0.1
    col_w = (PAGE_W - 2 * MARGIN - 4 * gap) / 5
    top = 9.55
    head_h = 0.62
    item_pad = 0.14
    text_w = col_w - 0.2

    # Measure every column first, so all five boxes share one height.
    def item_height(label: str, tools: str) -> float:
        label_lines = len(_wrap(label, text_w, 7.6))
        tool_lines = len(_wrap(tools, text_w, 6.2, mono=True))
        return label_lines * 7.6 * 1.4 / 72 + tool_lines * 6.2 * 1.4 / 72 + 0.22 + item_pad

    tallest = max(
        sum(item_height(label, tools) for label, _, tools in step["items"]) + 0.4
        for step in WORKFLOW
    )
    col_h = head_h + tallest + 0.25
    bottom = top - col_h

    for col, step in enumerate(WORKFLOW):
        x = MARGIN + col * (col_w + gap)
        page.box(x, bottom, col_w, col_h, edge=INK, lw=0.8)
        page.box(x, top - head_h, col_w, head_h, edge=INK, lw=0.8, face=INK)
        page.text(x + 0.1, top - 0.4, step["step"], 22, font="head", color="white")
        page.text(x + 0.42, top - 0.3, step["title"], 9, font="head", color="white")

        y = top - head_h - 0.18
        for label, keywords, tools in step["items"]:
            status, ok, bad = _status_for(keywords, results)
            colour = PASS_C if status == "PASS" else FAIL_C if status == "FAIL" else WAIT_C
            y = page.block(x + 0.1, y, text_w, label, 7.6, font="text", weight="bold")
            y = page.block(x + 0.1, y - 0.01, text_w, tools, 6.2, font="mono", color=MUTED)
            count = f"  {ok}/{ok + bad}" if results and status != "NOT RUN" else ""
            page.text(x + 0.1, y - 0.1, f"{status}{count}", 6.8, font="mono", color=colour, weight="bold")
            y -= 0.22 + item_pad

    band_top = bottom - 0.35
    page.text(MARGIN, band_top, "What this can and cannot do", 9.5, font="head")
    cell_w = (PAGE_W - 2 * MARGIN - 2 * 0.2) / 3
    for i, (head, body) in enumerate(BAND):
        bx = MARGIN + i * (cell_w + 0.2)
        page.rule(bx, band_top - 0.14, bx + cell_w, band_top - 0.14, color=INK, lw=0.8)
        page.text(bx, band_top - 0.32, head, 8, font="head")
        page.block(bx, band_top - 0.42, cell_w, body, 7.4)

    _legend_caps(page, MARGIN, 2.25)
    return {"drawn": len(WORKFLOW), "failed": []}


def _legend_caps(page: _Page, x: float, top: float) -> None:
    page.text(x, top, "Status", 8.5, font="head")
    page.text(x, top - 0.22, "PASS: every live check for this capability passed in the last run.", 7.2)
    page.text(x, top - 0.42, "FAIL: at least one live check failed. The live results JSON has the detail.", 7.2)
    page.text(x, top - 0.62, "NOT RUN: no live check covers this capability in the results supplied.", 7.2)


# ---------- Drawing rules ----------

def _draw_item(ax, item: dict[str, Any], pt_per_unit: float, return_artists: bool = False):
    kind = item.get("type")
    color = _ink(item.get("color_index"), kind or "")
    # Line-weight hierarchy: markups heavier than geometry so they read first; dimensions lighter (see _draw_dimension).
    width = 0.9 if kind in MARKUP_TYPES else 0.7
    made: list = []

    if kind == "line":
        (sx, sy), (ex, ey) = item["start"][:2], item["end"][:2]
        made += ax.plot([sx, ex], [sy, ey], color=color, lw=width, solid_capstyle="butt")
    elif kind == "polyline":
        pts = _polyline_points(item)
        if pts:
            made += ax.plot([p[0] for p in pts], [p[1] for p in pts], color=color, lw=width)
    elif kind == "circle":
        cx, cy = item["center"][:2]
        r = float(item["radius"])
        t = [2 * math.pi * k / 128 for k in range(129)]
        made += ax.plot([cx + r * math.cos(a) for a in t], [cy + r * math.sin(a) for a in t], color=color, lw=width)
    elif kind == "arc":
        cx, cy = item["center"][:2]
        r = float(item["radius"])
        a0, a1 = float(item["start_angle"]), float(item["end_angle"])
        sweep = (a1 - a0) % (2 * math.pi)
        t = [a0 + sweep * k / 64 for k in range(65)]
        made += ax.plot([cx + r * math.cos(a) for a in t], [cy + r * math.sin(a) for a in t], color=color, lw=width)
    elif kind in ("text", "mtext"):
        x, y = item["position"][:2]
        height = float(item.get("height") or 0.1)
        rotation = math.degrees(float(item.get("rotation") or 0.0))
        made.append(ax.text(x, y, str(item.get("text") or ""), fontsize=max(3.0, height * pt_per_unit),
                            color=color, rotation=rotation, ha="left", va="baseline", family="Segoe UI"))
    elif kind == "dimension":
        made += _draw_dimension(ax, item, color, pt_per_unit)
    elif kind == "viewport":
        from matplotlib.patches import Rectangle

        cx, cy = item["center"][:2]
        w, h = float(item["width"]), float(item["height"])
        ax.add_patch(Rectangle((cx - w / 2, cy - h / 2), w, h, fill=False, edgecolor=RULE, linestyle="--", lw=0.6))
    else:
        log.debug("sheet: no drawing rule for %s", kind)
    return made if return_artists else None


def _draw_dimension(ax, item: dict[str, Any], color: str, pt_per_unit: float) -> list:
    x1, y1 = item["xline1"][:2]
    x2, y2 = item["xline2"][:2]
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy)
    if length < 1e-12:
        return []
    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux
    dlx, dly = item["dim_line"][:2]
    offset = (dlx - x1) * nx + (dly - y1) * ny
    e1 = (x1 + nx * offset, y1 + ny * offset)
    e2 = (x2 + nx * offset, y2 + ny * offset)
    made = []
    # Dimensions are the lightest line on the sheet: extension lines and dimension line, with 45-degree ticks.
    made += ax.plot([x1, e1[0]], [y1, e1[1]], color=color, lw=0.35)
    made += ax.plot([x2, e2[0]], [y2, e2[1]], color=color, lw=0.35)
    made += ax.plot([e1[0], e2[0]], [e1[1], e2[1]], color=color, lw=0.5)
    tick = 0.06
    for ex, ey in (e1, e2):
        made += ax.plot([ex - tick * (ux + nx) / 1.414, ex + tick * (ux + nx) / 1.414],
                        [ey - tick * (uy + ny) / 1.414, ey + tick * (uy + ny) / 1.414], color=color, lw=0.6)
    text = (item.get("text") or "").strip()
    measurement = item.get("measurement")
    if text and text != "<>":
        label = text
    elif measurement is not None:
        label = f'{float(measurement):.3f}"'
    else:
        label = f'{length:.3f}"'
    mx, my = (e1[0] + e2[0]) / 2, (e1[1] + e2[1]) / 2
    made.append(ax.text(mx + nx * 0.1, my + ny * 0.1, label, color=color,
                        fontsize=max(3.5, 0.1 * pt_per_unit), ha="center", va="center", family="Segoe UI"))
    return made


# ---------- Entry point ----------

def render_sheet(geometry: dict[str, Any], out_path: Path, meta: dict[str, Any],
                 layout_geometry: dict[str, Any] | None = None,
                 results: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Write the sheet and return a summary (pages, drawn, failed).

    geometry: model-space geometry (acad_get_geometry, space='model').
    layout_geometry: paper-space geometry of a layout, including paper_size and the model items used for its
        viewports (model_items). Optional: without it there is no layout page.
    results: live test results [{name, passed}] for the capability page. Optional.
    Output: .pdf (all pages in one file) or .png (page 1 at out_path, the rest as _p2.png, _p3.png).
    """
    from matplotlib.figure import Figure

    fmt = out_path.suffix.lower().lstrip(".") or "pdf"
    if fmt not in ("pdf", "png"):
        raise ValueError(f"sheet output must be .pdf or .png, not .{fmt}")

    fonts = _fonts()
    builders = []
    builders.append(("Drawing", lambda fig, n, t: _draw_drawing_page(fig, geometry, meta, fonts, n, t)))
    if layout_geometry and (layout_geometry.get("paper_size") is not None):
        builders.append(("Layout", lambda fig, n, t: _draw_layout_page(fig, layout_geometry, meta, fonts, n, t)))
    builders.append(("Capabilities", lambda fig, n, t: _draw_capability_page(fig, meta, fonts, results or [], n, t)))
    total = len(builders)

    pages: list[dict[str, Any]] = []
    figures = []
    for number, (name, build) in enumerate(builders, start=1):
        fig = Figure(figsize=(PAGE_W, PAGE_H))
        fig.patch.set_facecolor("white")
        try:
            info = build(fig, number, total)
        except Exception as exc:
            log.error("sheet: page %d (%s) failed: %s", number, name, exc, exc_info=True)
            info = {"drawn": 0, "failed": [f"page:{name}"]}
        try:
            page_helper = _Page(fig, fonts)
            _title_block(page_helper, meta, name, number, total)
            page_helper.version_log(meta.get("log_rows", []))
        except Exception as exc:
            log.warning("sheet: title block or version log on page %d failed: %s", number, exc, exc_info=True)
        pages.append({"page": number, "name": name, **info})
        figures.append(fig)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    written = []
    if fmt == "pdf":
        from matplotlib.backends.backend_pdf import PdfPages

        with PdfPages(out_path) as pdf:
            pdf.infodict().update({
                "Title": meta.get("title", "Shimmy ACAD2027 MCP sheet"),
                "Author": "Shimmy ACAD2027 MCP",
                "Subject": meta.get("subtitle", ""),
            })
            for fig in figures:
                pdf.savefig(fig)
        written.append(str(out_path))
    else:
        for number, fig in enumerate(figures, start=1):
            target = out_path if number == 1 else out_path.with_name(f"{out_path.stem}_p{number}.png")
            fig.savefig(target, format="png", dpi=150)
            written.append(str(target))

    drawn = sum(int(p.get("drawn", 0)) for p in pages)
    failed = [f for p in pages for f in p.get("failed", [])]
    summary = {"path": written[0], "files": written, "pages": pages, "drawn": pages[0].get("drawn", 0),
               "failed": failed, "total_drawn": drawn}
    log.info("sheet: wrote %d page(s) to %s (drawn %d, failed %d)", total, out_path, drawn, len(failed))
    return summary
