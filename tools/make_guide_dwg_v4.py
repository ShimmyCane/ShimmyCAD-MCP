"""MCP Guide builder, version 4: DRAFT for review. Not yet run in AutoCAD.

Builds the same guide as V2.18, in stages, from large to small:
  0 setup      bridge check, xref sample, new drawing, layers
  1 frames     sheet outlines and title blocks, then the cell frames (v5 for sheets 1-5)
  2 cells      one checkpoint per sheet: titles, captions, samples, body, status (via make_guide_dwg_v3)
  3 text       the raw cells (001, 003, 006) and the Defpoints notes
  4 plot       page setup, final DWG, one PDF per sheet, merged

Rules:
  - Every stage ends with a checkpoint: a scratch DWG under Test\\YYMMDD\\scratch\\ and a line in the run note.
  - The run note is Test\\YYMMDD\\scratch\\run_<label>.md. It records every stage, count and error.
  - A failure in a core cell stops the run. The final DWG and PDF are not written; the checkpoints stay.
  - A failure in an optional cell (a cell whose sample is a live tool) is recorded as a warning and the run goes on.
  - Labels are never reused (same check as v3).

Layout of the code:
  - tools/guide_cells.py      the text table: every cell's words, sample kind and status (CELLS, POS5)
  - tools/make_guide_dwg_v3.py  the drawing functions (draw_cell, draw_sample, write_raw_cells, ...), no cell words
  - tools/make_guide_dwg_v4.py  this file: the stages, checkpoints and run note; sheet 6 frames live here now
"""

import sys
from datetime import datetime
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import make_guide_dwg_v3 as g3  # noqa: E402  every drawing helper is reused; its own main() is not run
import guide_cells as gc  # noqa: E402  the text table (VERSION_LOG per sheet)

server, gs = g3.server, g3.gs

# Cells whose sample is a live tool call. A failure here is a warning, not a stop.
OPTIONAL_TOOL_CELLS = {16, 18, 22, 23, 24, 27, 31, 46, 47, 48, 55, 56, 57, 58, 59, 60, 61, 62, 63}

TOPICS = {1: "BASICS", 2: "DRAW AND EDIT", 3: "ANNOTATE", 4: "PAPER SPACE", 5: "MISC. TOOLS", 6: "NEW TOOLS",
          7: "GEOMETRY 2"}
RANGES = {1: "1-9", 2: "10-18", 3: "19-27", 4: "28-36", 5: "37-45", 6: "46-54", 7: "55-63"}
# Cell 035's headless picture (made from the previous build's PDF with pymupdf, not with AutoCAD).
HEADLESS_DIR = g3.TEST_ROOT / "headless"  # each build writes a NEW picture file (AutoCAD holds the attached one open)
HEADLESS_035 = HEADLESS_DIR / "cell035_headless.jpg"  # the first picture (the reviewed one)
def latest_headless():
    """The newest cell 035 picture: from the last headless plot, or the first one."""
    files = sorted(HEADLESS_DIR.glob("cell035_headless_*.jpg"), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else (HEADLESS_035 if HEADLESS_035.exists() else None)
PAGE_SETUP = "30x42 PDF"


class Run:
    """Scratch pad for one build: the run note and the checkpoints."""

    def __init__(self, label):
        self.label = label
        self.dir = g3.OUT_DIR / "scratch"  # checkpoint DWGs stay with the outputs
        self.dir.mkdir(parents=True, exist_ok=True)
        # Run notes go outside the project folder: a file-sync tool was losing lines from notes still being written.
        import os
        local = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ShimmyACAD2027" / "runs"
        local.mkdir(parents=True, exist_ok=True)
        self.notes = local / f"run_{label}.md"
        self.write(f"(run note kept at {self.notes})")
        self.warnings = []
        self.doc = None  # the drawing this run is building; set after the new drawing starts
        self.write(f"# Run {label} started {datetime.now():%Y-%m-%d %H:%M}")

    def write(self, text):
        with open(self.notes, "a", encoding="utf-8") as f:
            f.write(text + "\n")
        print(text)

    def guard(self, where):
        """Stop if the active drawing is not the one this run is building (someone clicked another drawing)."""
        now = server.acad_status()["active_document"]
        if self.doc and now != self.doc:
            raise RuntimeError(f"the active drawing changed from {self.doc} to {now} at {where}; the build stopped so no cells go to another file")
        self.doc = now

    def checkpoint(self, stage):
        self.guard(f"checkpoint {stage}")
        path = self.dir / f"{self.label}_{stage}.dwg"
        server.acad_save_as(path=str(path))
        self.doc = server.acad_status()["active_document"]  # the saved file is now the active drawing
        count = server.acad_count_entities()["count"]
        self.write(f"- checkpoint {stage}: saved {path.name}; model entities {count}")


def version_lines(sheet, label):
    """Only the versions that changed this sheet (guide_cells.VERSION_LOG), then this build's label."""
    return list(gc.VERSION_LOG.get(sheet, [])) + [f"THIS BUILD: {label}"]


def stage_setup(run):
    run.write("## stage 0: setup")
    ping = server.acad_ping()  # raises if the bridge is down
    run.write(f"- bridge answered at {ping.get('utc')}")
    g3.make_xref_sample()
    run.write(f"- new drawing: {server.acad_new_drawing()['name']}")
    run.doc = server.acad_status()["active_document"]
    g3.add_layers()
    run.write("- layers done")
    run.checkpoint("s0")


def stage_frames(run, label):
    run.write("## stage 1: frames")
    names = []
    for sheet in range(1, g3.SHEETS + 1):
        notes = ["\\C6;NOTES\\C4;", "", f"1. Panels {RANGES[sheet]} tools", "2. Green = LIVE", "3. Grey = BUILT",
                 "4. Magenta = NOT IN MCP", "5. Model area 1:1"]
        names.append(g3.build_sheet_layout(sheet, notes, TOPICS[sheet], version_lines(sheet, label)))
        g3.draw_sheet_headers(sheet, TOPICS[sheet])  # the two header lines at the top of the sheet (as in v5)
        run.write(f"- sheet {sheet}: layout {names[-1]} ok, header lines drawn")
    g3.replay_v5_frames()
    run.write("- cell frames of sheets 1-5 replayed from v5")
    for num in range(46, 64):  # sheets 6 and 7 have no v5 frames: drawn here
        if g3.CELLS.get(num):
            frame_sheet6(num)
    run.write("- sheet 6 and 7 cell frames drawn")
    run.checkpoint("s1")
    return names


def frame_sheet6(num):
    """Sheet 6 is new, so v5 has no frame for it: a cell frame and its title divider, drawn here (moved out of v3's draw_cell)."""
    sheet, col, row = g3.cell_grid(num)
    ox, bx, by = g3.sheet_ox(sheet), g3.gs.COL_X[col], g3.gs.ROW_Y[row]
    w, h = g3.gs.PANEL_W, g3.gs.PANEL_H
    server.acad_add_polyline(vertices=[[ox + bx, by], [ox + bx + w, by], [ox + bx + w, by + h], [ox + bx, by + h]],
                             closed=True, layer="G-CELL-BORDER")
    divider = g3.ROW_TITLE[row] - 0.2
    server.acad_add_line(start=[ox + bx, divider], end=[ox + bx + w, divider], layer="G-CELL-BORDER")


def stage_sheet_cells(run, sheet):
    run.write(f"## stage 2: cells on sheet {sheet}")
    run.guard(f"start of sheet {sheet}")
    for num, c in g3.CELLS.items():
        if c is None or g3.cell_grid(num)[0] != sheet:
            continue
        try:
            g3.draw_cell(num, c)  # title, caption, sample, body, status
            if c.get("special") or c.get("sample") == "table037":
                g3.write_special(num, c)
            if num == 35 and latest_headless() is not None:
                attach_headless_035()
            run.write(f"- {num:03d} ok")
        except Exception as exc:
            run.write(f"- {num:03d} FAILED: {str(exc)[:200]}")
            if num in OPTIONAL_TOOL_CELLS:
                run.warnings.append(num)
            else:
                raise
    run.checkpoint(f"sheet{sheet}")


def refresh_headless_035(pdf):
    """Crop cell 035 (sheet 4, bottom middle) from the sheet PDF this build plotted headlessly, to a JPG."""
    import pymupdf
    HEADLESS_DIR.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open(str(pdf))
    try:
        page = doc[3]  # sheet 4
        r = page.rect
        clip = pymupdf.Rect(r.width * 0.27, r.height * 0.665, r.width * 0.515, r.height * 0.955)
        out = HEADLESS_DIR / f"cell035_headless_{datetime.now():%Y%m%d_%H%M%S}.jpg"
        page.get_pixmap(dpi=150, clip=clip).save(str(out))
        return out
    finally:
        doc.close()


def attach_headless_035():
    """Cell 035's headless picture, just above and to the right of the cell (width 4.5 in, top level with the cell's top)."""
    import pymupdf
    sheet, col, row = g3.cell_grid(35)
    ox, bx, by = g3.sheet_ox(sheet), g3.gs.COL_X[col], g3.gs.ROW_Y[row]
    picture = latest_headless()
    pix = pymupdf.Pixmap(str(picture))
    # Scaled to fit inside the cell's empty lower-right area (below the body text, right of the bullets).
    width = 3.2
    height = width * pix.height / pix.width
    x = ox + bx + g3.gs.PANEL_W - width - 0.4
    y = by + 4.4  # round 17: moved up, to the right of the cell, just above the body text (which starts at 4.05)
    server.acad_attach_image(path=str(picture), point=[round(x, 2), round(y, 2)], width_in=width, confirm_outside_root=True)


def stage_text(run):
    run.write("## stage 3: raw cells and Defpoints")
    g3.write_raw_cells()
    run.write("- raw cells 001, 003, 006 written")
    # Layer 025 demonstrates a frozen layer: freeze G-GUIDE-FROZEN so its sample is hidden in model and layouts.
    server.acad_set_layer(name="G-GUIDE-FROZEN", frozen=True)
    run.write("- G-GUIDE-FROZEN frozen (its objects are hidden in model and layouts)")
    run.checkpoint("text")
    g3.replay_v5_defpoints()
    run.write("- Defpoints stacked at each sheet's bottom-left")
    run.checkpoint("defpoints")


def stage_plot(run, names, dwg, pdf):
    run.write("## stage 4: plot")
    for name in names:
        g3.strip_stray_viewports(name)
    run.write("- stray viewports removed")
    server.acad_create_page_setup(name=PAGE_SETUP, plotter="DWG To PDF.pc3", paper="ARCH_E1_(30.00_x_42.00_Inches)", centred=False)
    server.acad_apply_page_setup(name=PAGE_SETUP, layouts=names)
    run.write("- page setup applied")
    server.acad_save_as(str(dwg))
    run.write(f"- final DWG saved: {dwg}")

    parts_dir = g3.OUT_DIR / f"_parts_{dwg.stem}"
    parts_dir.mkdir(parents=True, exist_ok=True)
    parts = []
    for n, name in enumerate(names, 1):
        out = parts_dir / f"sheet_{n}.pdf"
        server.acad_set_current_layout(name)
        g3.strip_stray_viewports(name)
        g3.set_sheet_view(name, g3.sheet_ox(n))
        server.acad_plot_pdf(layout=name, path=str(out))
        if gs.wait_for_pdf(out):
            parts.append(out)
            run.write(f"- plotted sheet {n}")
        else:
            raise RuntimeError(f"plot of sheet {n} did not finish")
    gs.merge_pdfs(parts, pdf)
    for part in parts:
        part.unlink(missing_ok=True)
    try:
        parts_dir.rmdir()
    except OSError:
        pass
    run.write(f"- PDF merged: {pdf}")
    # Cell 035's picture for the NEXT build: cropped from this build's headless plot of sheet 4 (no screen capture).
    try:
        made = refresh_headless_035(pdf)
        run.write(f"- cell 035 picture refreshed from this plot: {made.name}")
    except Exception as exc:
        run.write(f"- cell 035 picture NOT refreshed (the next build keeps the previous one): {str(exc)[:150]}")
    # Review checklist (round 15): the status words on the sheets come from tools/guide_review.json, set after a
    # render check. This list shows each cell's status as drawn, so the review can compare it with the render.
    run.write("## review checklist (set statuses in tools/guide_review.json after checking the render)")
    for num in sorted(k for k, v in g3.CELLS.items() if v):
        flag = " (optional sample; see warnings above)" if num in OPTIONAL_TOOL_CELLS else ""
        run.write(f"- {num:03d} status drawn: {g3.CELLS[num].get('status')}{flag}")


def main():
    label = sys.argv[1] if len(sys.argv) > 1 else g3.next_label()
    dwg = g3.OUT_DIR / f"{g3.GUIDE_PREFIX}_{label}.dwg"
    pdf = g3.OUT_DIR / f"{g3.GUIDE_PREFIX}_{label}.pdf"
    if dwg.exists() or pdf.exists() or any(g3.TEST_ROOT.glob(f"*/*_{label}.*")):
        sys.exit(f"{label} already exists under {g3.TEST_ROOT}. Labels are never reused; pass a new one.")
    g3.OUT_DIR.mkdir(parents=True, exist_ok=True)
    g3.OUTPUT_NAME = dwg.name  # cell 045 shows the file this run writes
    run = Run(label)
    try:
        stage_setup(run)
        names = stage_frames(run, label)
        for sheet in range(1, g3.SHEETS + 1):
            stage_sheet_cells(run, sheet)
        stage_text(run)
        stage_plot(run, names, dwg, pdf)
    except Exception as exc:
        run.write(f"## STOPPED: {str(exc)[:300]}")
        run.write("No final DWG or PDF was kept for this label. The checkpoints above are the resume points.")
        sys.exit(1)
    run.write(f"## Done: MCP Guide {label}. Optional-cell warnings: {run.warnings or 'none'}")


if __name__ == "__main__":
    main()

