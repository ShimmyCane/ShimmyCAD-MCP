# ShimmyCAD MCP — Schematic (v0.3, 2026-11-25)

**Status:** Version 0.2.3, experimental. Built and unit-tested (329 tests). Live-tested through the bridge in AutoCAD; per-tool status is in `docs/TOOLS.md`. Guide development ended with V3.01. The next use is testing the tools on architectural work. Open work is in `todo.md`.

## Purpose
A **companion for drafters**, not a replacement. The aim is to explore how a drafter can hand the harder and more annoying CAD tasks to an LLM through a CAD MCP, while the drafter keeps control of the drawing and makes the design decisions. This project does not try to delegate CAD work to an AI in full. Others will get there first; the question here is which tasks are worth delegating, and how to keep them checkable.

Every capability should answer: what annoying task does this remove, and how does the drafter check the result (dimensions, layers, sheet output)?

## Purpose (technical)
A full-featured MCP (Model Context Protocol) server that lets Claude drive a running **AutoCAD 2026 or 2027** on a Windows PC. It creates and edits lines, polylines, text, text notes (MText), hatches, blocks, layouts and sheet sets, xrefs, and PNG/PDF images. Imperial units. Out of scope: walls, doors and windows.

## Scope
| Area | Included (target) | Excluded (for now) |
|---|---|---|
| Geometry | Lines, polylines (open/closed, arcs via bulge), circles, arcs | Splines, 3D solids |
| Text | Single-line text, MText (text notes), text styles | Fields, tables |
| Hatch | Pattern hatch (name, scale, angle), solid fill | **Associative hatch**, gradient |
| Blocks | Insert with rotation and X/Y/Z scale, attribute values, create block from entities, import from other DWGs, block library | Dynamic block parameters |
| Transform | Move, copy, rotate, scale, mirror, erase | Stretch, lengthen |
| Layers | Create, colour, linetype, lineweight, on/off, freeze, lock, current | Layer filters, states |
| Layouts | Create, rename, delete, switch; viewports at set scale; page setup. Sizes 24x36, 30x42, custom | Plot style editing |
| Sheet sets | List, open, sheet add/remove (planned) | Sheet set templates |
| Xrefs | Attach, detach, reload, unload | **Bind (later)** |
| Images | PNG attach (scale, insert, clip); PDF underlay attach (`PDFATTACH`) | PDF vector import (later) |
| Query | Count, list, properties, extents, select by layer/type | Custom LISP queries |
| Files | Open, save, save as, close | New from template (no .dwt yet) |
| Raw commands | `SendCommand` tool, **off by default, flag to enable** | — |

## Architecture (decided)
- **AutoCAD plugin (C#, .NET 10, one build for AutoCAD 2026 and 2027; output folders `bin\Release-2026` and `bin\Release-2027`):** loaded inside AutoCAD. Exposes the AutoCAD .NET API through a local bridge. Owns the document lock and transactions.
- **Bridge:** local-only, loopback (`127.0.0.1`), random per-session token, JSON messages. No external network access.
- **MCP server (Python 3.11+, `mcp` SDK, stdio):** one tool per operation group, typed arguments, JSON results, clear errors. Calls the bridge.
- **Units:** imperial. Coordinates in drawing units (inches). Tools state the units they assume.
- **Safety:**
  - Ask once per file per session. Ask again for any file outside the project folder or the agreed test folder (a working rule, not enforced by the server).
  - Destructive tools (erase, delete layout, detach, close without save) take `confirm=true`.
  - `SendCommand` disabled unless enabled by config flag.
  - No secrets in code or repo. Bridge token generated per run, never logged.
- **Tests:** pure-Python unit tests run anywhere. Live tests need AutoCAD open with the bridge running.

## Open items
See `todo.md`. The sheet set manager API has not been researched.

## Repository layout

```
ShimmyCAD-MCP/
├── quick_start.bat          first-run setup
├── index.html               how-to page, built from the Markdown files
├── Releases.md              what users download
├── packaging/               files that go into the user download
├── downloads/               user downloads (zips), current and earlier
├── security/                hash check script and record
├── README.md  CHANGELOG.md  SECURITY.md  LICENSE  schematic.md  todo.md  CLAUDE.md
├── pyproject.toml           Python package and dependencies
├── plugin/ShimmyBridge/     C# AutoCAD plugin
├── server/shimmy_acad/      Python MCP server
├── tests/                   unit tests and live test scripts
├── tools/                   guide builder, reload scripts, preview maker
├── docs/                    tool guide, troubleshooting, development history
├── skills/                  public Claude skills for other users
├── assets/site/             style sheet, script and fonts for the web page
├── Template/                published guide PDF (template drawings are local only)
├── library/                 block library folder
├── research/                notes on other AutoCAD MCP projects
├── .claude/                 working skills and settings (local only, not in git)
├── Test/                    build and test outputs (local only, not in git)
└── archive/                 retired files (local only, not in git)
```

## Files

### Top level
- `quick_start.bat` — creates `.venv`, builds the plugin, links Claude Code, starts AutoCAD. `check` mode changes nothing.
- `index.html` — how-to page, built by `tools/make_site.py`; do not edit by hand
- `Releases.md` — the user download and its history
- `README.md` — purpose, setup, use, safety
- `CHANGELOG.md` — version log
- `SECURITY.md` — security limits and reporting
- `LICENSE` — MIT
- `schematic.md` — this file
- `todo.md` — open work. The guide builder reads its HIGH PRIORITY section.
- `CLAUDE.md` — project rules for Claude Code
- `pyproject.toml` — package metadata; `test` and `guide` extras
- `.gitignore`, `.gitattributes` — what stays out of git; line endings

### `plugin/ShimmyBridge/` (runs inside AutoCAD)
| File | Role |
|---|---|
| `ShimmyBridge.csproj` | Build settings; `AcadYear` picks 2027 (default) or 2026 |
| `Plugin.cs` | Entry point; `SHIMMYSTART`, `SHIMMYSTOP`, `SHIMMYSTATUS` |
| `BridgeServer.cs` | Loopback listener, token check, request queue |
| `Log.cs` | `bridge.log` and error locations |
| `Handlers.cs` | Dispatch, files, layers, lines, polylines, queries |
| `Handlers.Layouts.cs`, `.Sheet.cs`, `.SheetText.cs`, `.SheetOutline.cs` | Layouts, viewports, sheets |
| `Handlers.PageSetup.cs`, `.NamedPageSetup.cs`, `.Plot.cs` | Page setups and PDF plot |
| `Handlers.Edit.cs`, `.Shapes.cs`, `.Geometry.cs` | Transforms, shapes, geometry readback |
| `Handlers.Blocks.cs` | Blocks, attributes, import |
| `Handlers.Markup.cs`, `.MText.cs`, `.ChangeText.cs` | Dimensions, leaders, text |
| `Handlers.Commands.cs`, `.NewDrawing.cs` | Regen, change layer, viewport view, new drawing |
| `Handlers.Capability.cs`, `.Diagnostics.cs` | Capability demo support, diagnostics |
| `Handlers.Build.cs`, `.Build2.cs` to `.Build16.cs` | Later tools, grouped by development round. `.Build7.cs` includes the raw command; `.Build16.cs` transparency and revision cloud. |

### `server/shimmy_acad/` (MCP server)
| File | Role |
|---|---|
| `server.py` | All MCP tools; every call is logged |
| `policy.py` | Input checks and folder rules |
| `projects.py` | The main project folder and each chat's project |
| `bridge_client.py` | Talks to the plugin |
| `sheet.py` | Renders the review sheet (PDF or PNG) |
| `guide.py` | Older tool-list guide (`acad_make_guide`) |
| `guide_sheets.py` | Guide sample drawings |
| `log.py` | `server.log` |
| `__init__.py`, `__main__.py` | Package version and `python -m shimmy_acad` |

### `tests/`
- `test_*.py` — unit tests; no AutoCAD needed
- `live_suite_2027.py`, `probe.py`, `probe_cases.json` — run against live AutoCAD; they draw in the active drawing
- `render_from_results.py` — renders saved live results
- `fixtures/` — synthetic image and PDF

### `tools/`
Guide builder (`make_guide_dwg_v4.py` with its helpers and data), `reload_cad_2026.bat` and `reload_cad_2027.bat` (both use `reload_cad.bat`), `make_site.py` (builds `index.html`), `make_release.py` (builds the user download). Status of each: `tools/tools_schematic.md`.

### `packaging/`
- `mcpb/` — manifest, dependency list and entry point of the Claude Desktop extension
- `1 Install AutoCAD plugin.bat`, `Uninstall AutoCAD plugin.bat` — copy the plug-in bundle into AutoCAD's per-user folder, or remove it

### `security/`
- `hash_check.py` — records and checks SHA-256 values of releases, folders and files
- `HASH_CHECK.md` — the record, written by the script

### `docs/`
- `USER_GUIDE.md` — install, test and everyday use, for non-programmers
- `TOOLS.md` — every tool, its live status and to-dos
- `TROUBLESHOOTING.md` — IF / THEN fixes
- `HISTORY.md` — milestone plan, build rounds and live results

### Other folders
- `skills/` — public skills; start at `skills/Skills.md`
- `assets/site/` — `site.css`, `site.js` and the fonts with their licences
- `Template/` — `MCP Guide - Latest.pdf`, the published guide
- `library/` — drawings for `acad_list_library` (DWGs are not committed)
- `research/` — `autocad_mcp_references.md`
