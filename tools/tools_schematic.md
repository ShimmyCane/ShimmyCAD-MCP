# tools/ schematic (ShimmyCAD MCP)

Updated 2026-11-25 (consolidation). Keep this up to date when a file is added, moved or retired.
Status words: **current** (used now), **reference** (kept to compare against, do not extend), **not reviewed** (in the folder, not checked for this project), **data** (generated or captured data), **lock** (AutoCAD's own file, not a project file).
Retired files are not kept here: they are moved to `archive/` (see `archive/README.md`).

## MCP guide builder (guide work ended with V3.01 on 2026-11-25)

| File | Status | Role |
|---|---|---|
| `make_guide_dwg_v4.py` | current | Staged builder: setup, frames, cells per sheet, raw text and Defpoints, plot. Writes checkpoints and a run note. Last run: V3.01. |
| `make_guide_dwg_v3.py` | current (library) | Drawing helpers used by v4 (draw_cell, draw_sample, write_raw_cells, draw_037, build_sheet_layout, Defpoints replay). `next_label()` gives the V3 series (first was V3.01; the next is V3.02). Guide title: SHIMMYCAD MCP GUIDE; files `SHIMMYCAD_MCP_GUIDE_V3.nn.dwg` and `.pdf` (older `MCP_Guide_V3.nn` files are still counted). Sheet outlines: sheets 6 and 7 only, on `G-CELL-BORDER-NPLT` (sheets 1-5 already have their border from v5). |
| `guide_cells.py` | current | The text table: every cell's title, caption, sample kind, bullets, NOT list and status (`CELLS`), the sheet 5 grid (`POS5`) and the version log per sheet (`VERSION_LOG`). Edit words here. |
| `guide_samples.py` | current | Sheet 7 live tool samples (`g:` kinds: arc_trim, fillet, circle_trim, dims, hatch_islands, block_redef, xref_reload). |
| `guide_review.json` | data | Per-cell status (LIVE, REVIEW, PROBLEMATIC) set after a render check. Other cells use the status in `guide_cells.py`. Read as utf-8-sig. |
| `generate_guide_v4.bat` | current | Runs v4 with the venv and AutoCAD checks. It ends with `pause`, so it needs a console: from a script or a background job it exits at once. Run `make_guide_dwg_v4.py` directly in that case. |
| `guide_v5_content.json` | data | v5 reference drawing: model and MCP_GUIDE_1..5 geometry, captured from v5. |
| `guide_v5_layers.json` | data | The 31 v5 layers (colour, linetype, lineweight). |

## AutoCAD reload

| File | Status | Role |
|---|---|---|
| `reload_cad.bat` | current | Shared script: closes one AutoCAD year, builds for that year, reopens it with NETLOAD and SHIMMYSTART. `buildonly` only builds. |
| `reload_cad_2026.bat` | current | Calls the shared script for 2026. |
| `reload_cad_2027.bat` | current | Calls the shared script for 2027. |

## Web page

| File | Status | Role |
|---|---|---|
| `make_site.py` | current | Builds `index.html` from the Markdown files. |
| `make_release.py` | current | Builds the user download in `downloads/`, then updates `Releases.md`, `README.md`, the guide previews and `index.html`. |
| `make_previews.py` | current | Renders `Template/MCP Guide - Latest.pdf` to `assets/guide/page-N.png` for `index.html`. Run it after the PDF changes. |

The start-up scripts, the AutoLISP loader and the old redeploy script are retired. Type `NETLOAD`, then `SHIMMYSTART`.

## Rules

- One file, one job. A new stage goes in v4; a new drawing helper goes in v3 (or a new `guide_*.py` if v3 grows too big); a new word goes in `guide_cells.py`.
- Labels are never reused. Outputs go under `Test\YYMMDD\`.
- Retire a file by moving it to `archive/` and adding a line to `archive/README.md`. Do not delete it.
