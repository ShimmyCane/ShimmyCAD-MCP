# Version log

Newest first. Details and evidence are in the [development history](docs/HISTORY.md); open work is in [todo.md](todo.md). Back to the [README](README.md).

Two number series are in use:
- **Package version** (`pyproject.toml` and the plugin): currently **0.2.1**. The milestone names `v0.1` to `v1.0` in the development history are a planning order, not releases.
- **MCP Guide label** (`V1.nn`, `V2.nn`, `V3.nn`): numbers one build of the guide drawing.

## Unreleased

### Added
- `security/`: a SHA-256 record of every release zip, folder and published file, with a script to check it.

### Changed
- The release builder runs its checks first, and keeps a zip only after the README, `Releases.md` and `index.html` are up to date. Earlier zips stay in `downloads/`.

### Known fault in the 0.2.1 zip
- The how-to page inside the zip says version 0.2.0 and has no 0.2.1 history row. The programs in the zip are 0.2.1. Fixed in the builder; the zip has not been rebuilt.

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
