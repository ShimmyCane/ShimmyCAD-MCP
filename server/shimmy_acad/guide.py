"""The MCP Guide: a PDF of every tool the server exposes, organized by workflow step and status.

Matches the capability_sheet design system: workflow steps (CONNECT, DRAW, MARK UP, LAYOUT, OUTPUT), drafter-focused
companion tone, color palette (INK, PASS, FAIL, WAIT), and fonts (Bahnschrift, Segoe UI, Consolas).

Called by the acad_make_guide tool, so Claude can make it from Claude Code. Writes only the PDF. Never prints,
because the MCP stdio transport uses stdout. Tool names and descriptions come from the server's own registry.
"""

from __future__ import annotations

import re
import textwrap
from datetime import date
from pathlib import Path

LABEL_RE = re.compile(r"V\d+\.\d+")

# Design system (matches sheet.py)
INK = "#1b1b1b"
MUTED = "#5c5c5c"
RULE = "#9a9a9a"
PASS_C = "#1e7b34"  # green
FAIL_C = "#b3261e"  # red
WAIT_C = "#7d7d7d"  # gray
FONT_HEAD = ["Bahnschrift", "Segoe UI Semibold", "Arial", "DejaVu Sans"]
FONT_TEXT = ["Segoe UI", "Arial", "Calibri", "DejaVu Sans"]
FONT_MONO = ["Consolas", "Courier New", "DejaVu Sans Mono"]

# Status by tool, from the live runs. Update after each live suite run.
LIVE_TESTED_V107 = {
    "acad_ping", "acad_status", "acad_diagnostics", "acad_list_layers", "acad_create_layer", "acad_set_layer",
    "acad_add_line", "acad_add_polyline", "acad_list_entities", "acad_count_entities", "acad_get_extents",
    "acad_list_layouts", "acad_create_layout", "acad_add_viewport", "acad_add_markup", "acad_get_geometry",
    "acad_set_current_layout", "acad_save_as", "acad_save",
}
FAILED_LIVE = {"acad_plot_pdf": "failed in V1.07 (plot needs the layout current; fix pushed, not yet tested)"}

# Workflow structure (matches sheet.py WORKFLOW)
WORKFLOW_GROUPS = [
    ("1  CONNECT", ("acad_ping", "acad_status", "acad_diagnostics", "acad_open", "acad_save", "acad_save_as", "acad_close")),
    ("2  DRAW", ("acad_add_line", "acad_add_polyline", "acad_add_spline", "acad_transform", "acad_add_hatch",
                 "acad_list_entities", "acad_count_entities", "acad_get_extents", "acad_get_geometry",
                 "acad_list_layers", "acad_create_layer", "acad_set_layer", "acad_load_linetype")),
    ("3  MARK UP", ("acad_add_text", "acad_add_mtext", "acad_add_markup", "acad_edit_text")),
    ("4  LAYOUT", ("acad_list_layouts", "acad_create_layout", "acad_set_current_layout", "acad_add_viewport",
                   "acad_add_sheet_text", "acad_add_title_block", "acad_add_sheet_outline",
                   "acad_build_sheet", "acad_build_capability_demo", "acad_layout_info")),
    ("5  OUTPUT", ("acad_plot_pdf", "acad_export_sheet_pdf", "acad_save", "acad_save_as")),
    ("BLOCKS & ATTRIBUTES", ("acad_insert_block", "acad_list_blocks", "acad_get_attributes", "acad_set_attributes",
                              "acad_list_file_blocks", "acad_import_block", "acad_list_library")),
]


def status_for(name: str) -> str:
    if name in FAILED_LIVE:
        return "FAILED: " + FAILED_LIVE[name]
    if name in LIVE_TESTED_V107:
        return "checked live (V1.07)"
    return "built, not live tested"



def status_for(name: str) -> str:
    if name in FAILED_LIVE:
        return "FAILED: " + FAILED_LIVE[name]
    if name in LIVE_TESTED_V107:
        return "checked live (V1.07)"
    return "built, not live tested"


def page(pdf: PdfPages, lines: list[tuple[str, dict]]) -> None:
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=(8.5, 11))
    fig.patch.set_facecolor("white")
    y = 0.98
    for text, style in lines:
        # Font family: use the font list from style, fallback to FONT_TEXT
        if style.get("mono"):
            font_family = FONT_MONO
        elif style.get("heading"):
            font_family = FONT_HEAD
        else:
            font_family = style.get("fonts", FONT_TEXT)

        # Try each font in the list, matplotlib will pick the first available
        family = font_family[0] if isinstance(font_family, list) else font_family
        color = style.get("color", INK)

        fig.text(style.get("x", 0.05), y, text, fontsize=style.get("size", 10), weight=style.get("weight", "normal"),
                 family=family, va="top", color=color)
        y -= style.get("gap", 0.028)
    pdf.savefig(fig)
    plt.close(fig)


def write_guide(label: str, rows: list[tuple[str, str]], out_dir: Path) -> Path:
    """Write out_dir/MCP_Guide_<label>.pdf. rows = [(tool name, description)].
    Design matches capability_sheet: workflow steps, drafter tone, color palette, fonts. Refuses to overwrite a label."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt  # noqa: F401  (used by page)
    from matplotlib.backends.backend_pdf import PdfPages

    if not LABEL_RE.fullmatch(label or ""):
        raise ValueError("label must look like V1.08")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"MCP_Guide_{label}.pdf"
    if out.exists():
        raise FileExistsError(f"{out.name} already exists. Use the next label.")
    rows = sorted(rows)
    known = {n for _, names in WORKFLOW_GROUPS for n in names}
    today = date.today().isoformat()

    def color_for_status(name: str) -> str:
        if name in FAILED_LIVE:
            return FAIL_C
        if name in LIVE_TESTED_V107:
            return PASS_C
        return WAIT_C

    with PdfPages(out) as pdf:
        # Title page
        page(pdf, [
            ("Shimmy ACAD2027 MCP", {"size": 24, "weight": "bold", "heading": True, "gap": 0.08, "color": INK}),
            ("Tool Guide", {"size": 18, "heading": True, "gap": 0.06, "color": MUTED}),
            ("", {"gap": 0.04}),
            (f"Version {label}  •  {today}", {"size": 10, "color": MUTED, "gap": 0.08}),
            ("Companion guide for drafters using Claude with AutoCAD 2027.", {"size": 11, "gap": 0.05, "color": INK}),
            ("Status of each tool is noted: checked live (green), built but not tested (gray), or failed (red).", {"size": 10, "gap": 0.08, "color": MUTED}),
            ("How it works", {"size": 14, "weight": "bold", "heading": True, "gap": 0.03, "color": INK}),
            ("Claude → Python MCP server → ShimmyBridge plugin (inside AutoCAD) → AutoCAD 2027", {"size": 10, "mono": True, "gap": 0.02, "color": MUTED}),
            ("Nothing leaves your PC. The plugin listens on 127.0.0.1 with a per-run token.", {"size": 10, "gap": 0.08, "color": MUTED}),
            ("To use: in AutoCAD, NETLOAD ShimmyBridge.dll and type SHIMMYSTART, then use an acad_* tool.", {"size": 10, "gap": 0.05, "color": INK}),
        ])

        # Workflow pages
        for title, names in WORKFLOW_GROUPS:
            for start in range(0, len(names), 5):
                chunk = names[start:start + 5]
                heading = title if start == 0 else f"{title} (continued)"
                lines: list[tuple[str, dict]] = [(heading, {"size": 16, "weight": "bold", "heading": True, "gap": 0.05, "color": INK})]
                for name in chunk:
                    desc = next((d for n, d in rows if n == name), "(not in the server)")
                    s = status_for(name)
                    color = color_for_status(name)
                    lines.append((f"{name}", {"size": 11, "weight": "bold", "gap": 0.015, "color": color, "mono": True}))
                    for piece in textwrap.wrap(desc, 95) or [""]:
                        lines.append(("  " + piece, {"size": 9, "gap": 0.012, "color": INK}))
                    lines.append((f"  → {s}", {"size": 8, "gap": 0.025, "color": color, "mono": True}))
                page(pdf, lines)

        # Other tools (not in workflow)
        extra = [n for n, _ in rows if n not in known]
        if extra:
            for start in range(0, len(extra), 12):
                lines = [("Other tools", {"size": 16, "weight": "bold", "heading": True, "gap": 0.05, "color": INK})]
                for name in extra[start:start + 12]:
                    desc = next(d for n, d in rows if n == name)
                    s = status_for(name)
                    color = color_for_status(name)
                    lines.append((f"{name}  ({s})", {"size": 10, "weight": "bold", "gap": 0.015, "color": color, "mono": True}))
                    lines.append(("  " + desc[:100], {"size": 8, "gap": 0.025, "color": INK}))
                page(pdf, lines)
    return out
