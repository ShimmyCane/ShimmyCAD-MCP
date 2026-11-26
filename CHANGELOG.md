# Version log

Newest first. Details and evidence are in the [development history](docs/HISTORY.md); open work is in [todo.md](todo.md). Back to the [README](README.md).

Two number series are in use:
- **Package version** (`pyproject.toml` and the plugin): currently **0.2.3**. The milestone names `v0.1` to `v1.0` in the development history are a planning order, not releases.
- **MCP Guide label** (`V1.nn`, `V2.nn`, `V3.nn`): numbers one build of the guide drawing.

## 0.2.3 - 2026-11-25

### Fixed
- MCP guide builder, from notes drawn on the guide. `tools/guide_samples.py`: the cell 061 hatch was on layer `0` and now goes on `G-GUIDE-HATCH-BLUE`. `tools/make_guide_dwg_v3.py`: the sheet 6 and 7 outline labels were left on `SHIMMY_SHEET_OUTLINE` and now move to `G-CELL-BORDER-NPLT` with their outlines. `tools/guide_cells.py`: cell 027 lists table editing as not in the MCP yet (recorded in `todo.md`). New `tests/test_guide_layers.py`. Checked with unit tests; no guide has been built since, and the published guide PDF does not show these changes.
- Guide cell 005 cut off a to-do line that was too long. The line is shortened and table editing added to the list in `todo.md`; `tests/test_guide_layers.py` now checks that `tools/make_guide_dwg_v3.py` shows every high-priority line in full.
- Save, and close with save, could write the active drawing over another one: the plugin kept one saved path for all drawings. It now keeps one per drawing. With an older plugin, the server refuses when the file names differ.
- Save failed on a drawing opened from a file (`eFilerError`). It now saves with backup-and-rename.
- `acad_import_block` turned the source file's whole model space into a block, or failed with `eSelfReference`. It now copies only the named block.
- Save, and close with save, now need `confirm_outside_root` outside the allowed folders. Xref, image and PDF attach follow the same folder rules.

### Added
- Project folders: Claude asks once for a main folder, and each chat works in its own folder in it (default `Project_YYMMDD`, or your own name). Drawing changes and files are limited to it unless you agree otherwise. Four new tools (103 in all). Not yet tried in a Claude chat.
- `mcp-check`: a connection check offered by the server, like `mcp-guide`. Not yet tried in a Claude chat.

### Changed
- The server is now ShimmyCAD MCP everywhere; its ID is `shimmycad-mcp` (was `shimmy-acad2027`), as are the Python package and command. `quick_start.bat` offers to remove the old Claude Code entry. The internal names `shimmy_acad` and `%LOCALAPPDATA%\ShimmyACAD2027` are unchanged.
- `security/hash_check.py --update --archived` records a release that was moved to `downloads/Archive/`, only when the copy there matches.
- The how-to page's style sheet and script are separate files in `assets/site/`. The sheet preview images and their builder are gone.
- The 0.2.1 and 0.2.2 zips were taken out of `downloads/`.
- The download no longer holds Claude plugin files. A tested upload ran its server in a cloud session, which could not reach AutoCAD. Install with the `.mcpb`.
- README Quick start and the how-to page's Install section are the same eight steps. The page has a new style, a header that stays on top, and the sample PDF in a viewer.

### Tested
- Live in AutoCAD 2026, 2026-11-25: per-drawing save and the save folder check; open and close with save; Save on an opened drawing and block import (8 of 8); project folders through a test MCP client (17 of 17); hatch refresh; the four selection tools; block create and list. Not yet run on AutoCAD 2027.
- `mcp-guide` run from an earlier packed build of 0.2.3, before the rename changed text in the server and guide builder (not repeated since). It was started from a chat project through a test MCP client, AutoCAD 2026: 53 cells, no optional-cell warnings, 1.5 minutes. The plugin loaded for it was built from the same C# source, before the version number changed.
- Reported by the project owner: the plugin installer, automatic loading in AutoCAD 2026 and 2027, and the `.mcpb` in Claude Desktop passed on a PC without the development setup, with an earlier version (number not noted).

## 0.2.2 - 2026-11-25

### Added
- The download zip can also be uploaded to Claude as a plugin (server and public skills). It works in Cowork on the user's computer and in Claude Code, needs `uv`, and does not install the AutoCAD plugin. Not yet tried by upload.
- Code signing policy on the web page and in `Releases.md`: SignPath Foundation chosen; signing not active yet.
- `security/`: a SHA-256 record of every release zip, folder and published file, with a script to check it.

### Changed
- The release builder runs its checks first, and keeps a zip only after the README, `Releases.md` and `index.html` are up to date. Earlier zips stay in `downloads/`.

### Known fault in the 0.2.1 zip
- The how-to page inside the zip says version 0.2.0 and has no 0.2.1 history row. The programs in the zip are 0.2.1. Fixed in 0.2.2; the 0.2.1 zip is unchanged.

## 0.2.1 - 2026-11-25

### Added
- **mcp-guide** in the download: the `mcp-guide` prompt, `acad_build_mcp_guide` (needs `confirm`) and `acad_mcp_guide_status`. The build runs in the background and writes to a `ShimmyCAD MCP Guide` folder. Run live through the extension layout on AutoCAD 2026: all cells finished in 3.3 minutes (V3.03).
- The user guide and web page start testing with `mcp-guide` and show what it creates.

### Fixed
- **Tool errors reach Claude again.** With `mcp` 2.x, every refusal and AutoCAD error arrived as only "Error executing tool", without the reason or the instruction to ask first. This affected 0.2.0.

### Changed
- The published guide PDF is the V3.03 build. The download now also needs `pymupdf`, fetched on first run.

## 0.2.0

### First download - 2026-11-25
The first user download was built (experimental; not yet tried on a clean PC).

#### Added
- `quick_start.bat`: first-run setup, Claude Code link, AutoCAD start and plugin load, with a `check` mode.
- New README, [tool guide](docs/TOOLS.md), [troubleshooting guide](docs/TROUBLESHOOTING.md) and this version log.
- `guide` install extra (`matplotlib`, `pymupdf`).
- MIT license, security notes, project web page with a guide preview, and public skills in `skills/`.
- `Releases.md`, a user guide, and packaging files for a user download: a Claude Desktop extension (`.mcpb`) and an auto-loading AutoCAD plug-in bundle. The release builder checks the guide PDF and updates the README, previews and web page.
- `index.html` is now a how-to page built from the Markdown files by `tools/make_site.py`.

#### Changed
- Guide cell 045 is generated on each build, including the running AutoCAD version and the output file name.
- One shared reload script. It fixes the 2026 reload, which built without selecting AutoCAD 2026, and closes only the matching year's AutoCAD.
- The 2027 reload no longer depends on the separate redeploy script.
- The build history moved out of `todo.md`, which now lists open work only.

#### Removed
- The `start_up` script, the AutoLISP loader (`SHIMMYLOAD`) and the redeploy script. Use `NETLOAD`, then `SHIMMYSTART`.

#### Privacy
- Personal names, initials, user and PC names and local paths removed from the published files and the guide PDF.

### 2026-11-25
- Fillets (lines, polyline corner, line to arc, arc to arc), trim (line, arc, circle), extend, break, chamfer.
- Radius, diameter and rotated dimensions; dimension text override.
- Associative hatch with islands; hatch refresh. Following a moved boundary is still a weak spot.
- Xref reload, detach and bind; image and PDF underlay (first page).
- Polar array, match properties, no-plot layers, block redefine, true arcs.
- Selection and property query tools; open drawing list and switch.
- Transparency and revision cloud (appearance not yet checked).
- `acad_send_command`, off by default.
- Removed the undo and zoom tools, which did not work.
- MCP Guide V2.16 to V3.02; guide renamed to SHIMMYCAD MCP GUIDE. Guide development ended after V3.01; V3.02 applies the rename.
- Retired scripts moved to a local `archive/` folder. Unit tests: 270 passing.

### 2026-11-24
- New drawing, regen, change layer, viewport view, create block, tables, rectangular array, xref attach.
- Text editing (find and replace), multi-line text, page setups.
- One plugin source for AutoCAD 2026 and 2027.
- MCP Guide V2.01 to V2.15.

### 2026-11-23
- Layouts and viewports, markups, geometry readback, PDF output, logging with error locations.
- Move, copy, rotate, scale, mirror, erase; block insert, attributes and DWG import; pattern and solid hatch.
- MCP Guide V1 series.

## 0.1.0 - 2026-11-23
- C# bridge plugin and Python MCP server: connection, files, layers, lines, polylines, queries.
- First live run on AutoCAD 2027: 33 of 34 steps passed (the save step was fixed in code afterwards).
