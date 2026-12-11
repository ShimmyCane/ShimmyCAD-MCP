# ShimmyCAD MCP: to do

Open work only. Finished work is in the [version log](CHANGELOG.md) and the [development history](docs/HISTORY.md).
Priorities: HIGH = next round. MEDIUM = after the high items. LOW = parked or later.

The guide builder (`tools/make_guide_dwg_v3.py`, function `high_priority_lines`) reads the bullets under
"## HIGH PRIORITY" into guide cell 005. Keep that section to 8 bullets or fewer, each on one line under 90 characters.

## HIGH PRIORITY
- Install 0.2.3 and test it: project folder questions, /mcp-check, a clean PC
- Try project folders in a real Claude chat with the 0.2.3 extension
- Live-test block attributes (needs a drawing with an attribute block)
- Check by eye: line fillet and trim, transparency, revision cloud
- Test quick_start.bat on a clean PC, and a reload script while AutoCAD is open
- ACAD plugin (scope still to be described)
- Revision control (scope still to be described)
- Live-test the table editing stubs (see Table editing)

## Review mode and update check (planned 2026-11-28, not released)
- Review mode plugin work (needs AutoCAD): one erase helper at every `Erase()` call site, delete and freeze layer operations, a rev cloud around a rectangle.
- Review mode: live-test the five tools on a scratch drawing (branch save-as and back, clouds, accept, reject, and the new move/layer/attribute undo).
- Review mode: track fillet, trim, extend, break, chamfer, dimension text overrides and block redefine (each needs a before-snapshot and an undo call).
- Review mode REMINDER: fillet, trim, extend, break, chamfer, dimension text and block redefine are NOT tracked yet. Needs a before-snapshot for each.
- Review mode: `delete_layer` now exists as an untested stub (see STUBS). Test it, then accept can drop its review layers itself.
- Sheet sets TEST on a copy (steps in `docs/SHEET_SETS.md`): probe, list, dst inspect, table styles, table, renumber, add sheet.
- Sheet sets: if add-sheet makes no .dwg, build the fallback (new drawing from template, then ImportSheet).
- Sheet sets: remove sheet, subsets, reorder, sheet views, custom properties, publish.
- Sheet profiles: let a company profile drive layout parsing once real profiles exist. Template is `profiles/default.json`.
- MCP Guide: show review mode and sheet sets in the guide drawing once both are live-tested.
- MCP Diagnostic: a prompt and a tool that run each tool on a scratch drawing and report failures. Start from `tests/probe_cases.json`.
- Update check: decide where the release list is hosted and whether it is signed. See `docs/UPDATES.md`.
- Update check: wire `server/shimmy_acad/updates.py` into the server, add the install script, and write the list in `tools/make_release.py`.

## Next, buildable without AutoCAD (listed 2026-12-11)
- Update check: wire `updates.py` into the server. Needs a decision on where the release list lives and whether it is signed.
- MCP Diagnostic: a prompt and a tool that run each tool on a scratch drawing and report failures (start from `tests/probe_cases.json`).
- Sheet sets: remove sheet, subsets and reorder.

## Untested stubs (built 2026-12-03, never run)
- Build the plug-in on Windows. If it fails, try `dotnet build -p:NoStubs=true`, and send me the compiler errors.
- Run `python tests/probe.py run tests/stub_cases.json` on a scratch drawing. Fix what fails; fill in the skipped cases. See `docs/STUBS.md`.
- Promote each passing stub: move it to a real tool group and mark it in `docs/TOOLS.md`. Not covered yet: stretch, align, mline, boundary, gradients, 3D extrude, UCS.

## Table editing (from a note on guide cell 027, 2026-11-25)
- Built 2026-12-05 as untested stubs: read, set cells (text, colours, alignment), insert and delete rows and
  columns, merge, resize (`acad_table_*`; see `docs/STUBS.md`). Live-test them; still missing: cell borders, cell
  styles, formulas, linking a table to data, export to CSV.

## Project folders (built 2026-11-25, not yet live-tested)
- Passed live through a test MCP client (17 checks). Still to see: Claude Desktop asking for the folder and
  the name by itself, and passing the project ID.
- The release builder's packed server is not yet checked with project folders.
- Add the project step to the README Quick start when the release that has it is published.
- The `.mcpb` "drawing folder" setting is now only a suggestion; consider removing it.

## Connection check
- The private `mcp-check` skill now shows the handshake, drawing, versions, every plugin window and every
  running server. Download users do not have it. Consider a server tool that reports the same, and update the
  public `shimmycad-connect` skill.

## User download and guides
- Add a "Getting Started" video link to the README (needs the video).
- `docs/USER_GUIDE.md`: follow the README steps. It now points to the README Quick start. Decide whether
  the guide should also repeat the steps. Remove the `uv` row under "Install problems". (`uv` fetches Python
  and its packages for the `.mcpb`; users should not need to install it themselves.)
- `docs/USER_GUIDE.md`: warn against loading the plugin twice. Before using `NETLOAD`, check for a
  `ShimmyBridge.bundle` in an Autodesk `ApplicationPlugins` folder, and the other way round. This matters
  most on a development PC.
- Your clean-PC test passed (installer, automatic loading in 2026 and 2027, `.mcpb` in Claude Desktop).
  Note which version it was, then update the "not yet tested" notes in the README and user guide to match.
- Check that typing `/mcp-guide` works in Claude Desktop (install step 8).
- Decide whether to call the download "Stable Release" while the pages still say experimental.
- Old zips: keep for now, and archive them later. The hash check expects releases marked "kept" to stay in
  `downloads/`, so change the record's handling before moving one.

## Signing (in progress)
- SignPath Foundation: automated build, multi-factor sign-in, application. Once accepted, add their
  required credit sentence and a "Code signing policy" mention to the README, and sign the DLLs before
  zipping and hashing. Consider the `.mcpb` too, and signed git tags.

## Publishing and security
- Turn on GitHub secret scanning, push protection, Dependabot and private vulnerability reporting.
- Pin dependency versions (a lock file).
- Template DWG: AutoCAD stores the Windows user name in the file, and old notes may hold initials. Clean it,
  use a copy saved under a neutral user name, check it, then remove `Template/*.dwg` from `.gitignore`.
- Confirm flags are set by the model. Consider a server setting that blocks destructive tools entirely.
- Logs record tool inputs at DEBUG by default. Make INFO the default, or leave text out of the logs.
- Check the licences of the projects in `research/` before borrowing any code.

## Team readiness (before others contribute)
- Branch protection on `main`: pull requests only, a review, passing checks, no force pushes.
- GitHub Actions on Windows for every pull request: tests, docs check, security scan, release-zip hash check.
  AutoCAD is not available there, so the plugin build and live tests stay manual.
- Move the docs check and security scan from `.claude/` (not in git) into `tools/`, so that teammates and the
  checks on GitHub can run them. Keep the private word list local, or store it as a repository secret.
- `CONTRIBUTING.md` (setup, branches, how to add a tool, live-test evidence), pull request and issue
  templates, and `CODEOWNERS` for the plugin, the safety rules and packaging.
- Decide how contributions are licensed (for example, a sign-off line under the MIT license).
- One source for the version number. It is now repeated in `pyproject.toml`, `__init__.py`, the plugin
  project, the README and the changelog.
- Releases: tag each version. If the repository grows, consider GitHub Releases or Git LFS for the zips.
  This changes the download link on the web page.
- The full hash record changes with any file, so it will conflict between branches. Update it only for
  releases, or generate it on GitHub.

## Setup and scripts
- `tests/live_suite_2027.py` and `acad_diagnostics` still assume older paths and file lists; review them.
- This PC: Claude Code still runs the server from the old project folder. Repoint it with `quick_start.bat`.
- Two AutoCAD windows share one connection file, and stopping the bridge in one deletes it. Consider one
  file per window, or deleting it only if this window wrote it.

## Guide
- Cell 004 (version history) is typed by hand in the builder. Generate it from the version log.
- The status date (`STATUS_DATE`) is fixed in the builder. Generate it, or store a date for each cell.
- The project name overflows the title block.
- The text for cells 002 to 009 still describes some older behaviour. Review it against the current docs.
- `acad_make_guide` writes to a fixed dated folder.

## Web page
- Publish with GitHub Pages (Settings > Pages > main branch, root), then check links and the PDF viewer.
- The plotted cyan text is faint on white. Plot the guide with darker colours for easier reading.

## Workflows (scope in docs/WORKFLOWS.md)
- Sheet sets: read-only probe first (`acad_list_sheet_set`), then add and remove. Needs the 2026 SSO interop check on the PC.
- Title blocks: insert a library title block and fill its attributes (`acad_insert_title_block`). Needs the owner's template DWG (kept local).
- Smart blocks: pick the meaning (attribute rules, auto-numbering) with the owner. Needs a live attribute test first.
