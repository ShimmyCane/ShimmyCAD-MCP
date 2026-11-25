# ShimmyCAD MCP: to do

Open work only. Finished work is in the [version log](CHANGELOG.md) and the [development history](docs/HISTORY.md).
Priorities: HIGH = next round. MEDIUM = after the high items. LOW = parked or later.

The guide builder (`tools/make_guide_dwg_v3.py`, function `high_priority_lines`) reads the bullets under
"## HIGH PRIORITY" into guide cell 005. Keep that section to 8 bullets or fewer, under 90 characters each.

## HIGH PRIORITY
- Clean the template DWG in AutoCAD (user name, notes, paths), then publish it
- Test quick_start.bat on a clean PC, and the new reload scripts with AutoCAD open
- Live-test open, save, close, block attributes, block import and selection tools
- Require a confirm flag, or a folder check, when saving outside the allowed folders
- Settle hatch follow: the records say both done and parked
- Check by eye: line fillet and trim, transparency, revision cloud
- ACAD plugin
- Revision control

## User download (release)
- Test on a PC without the development setup: the plugin installer, automatic loading in AutoCAD 2026 and
  2027, and the `.mcpb` in Claude Desktop (its `uv` server type is new).
- Do not install the plug-in bundle on a development PC that also uses `NETLOAD`: two copies would load.
- Consider signing the DLL and the `.mcpb`, so that Windows and AutoCAD show a publisher.
- Each rebuilt zip stays in git history. If the repository grows, move the downloads out of git.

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
- Releases: tag each version and sign tags. Consider GitHub Releases or Git LFS for the zips: every zip kept
  in git makes the repository permanently larger. This changes the download link on the web page.
- The full hash record changes with any file, so it will conflict between branches. Update it only for
  releases, or generate it on GitHub.
- Pin dependencies with a lock file; turn on Dependabot and secret scanning with push protection.
- Sign the plugin DLL and the `.mcpb`.

## Publishing and security
- Template DWG: AutoCAD stores the Windows user name in the file, and old notes may hold initials. Use a
  purged copy saved under a neutral user name, check it, then remove `Template/*.dwg` from `.gitignore`.
- Saving: `acad_save` and `acad_close(save=true)` have no folder check.
- Confirm flags are set by the model. Consider a server setting that blocks destructive tools entirely.
- `acad_export_sheet_pdf`: apply the folder rules to the `results_json` input.
- Xref, image and PDF attach ignore `SHIMMY_ALLOWED_ROOTS`; use the shared folder check.
- Logs record tool inputs at DEBUG by default. Make INFO the default, or leave text out of the logs.
- Pin dependency versions (a lock file) and add automated tests on GitHub (no AutoCAD needed).
- Turn on GitHub secret scanning, push protection, Dependabot and private vulnerability reporting.
- Check the licences of the projects in `research/` before borrowing any code.

## Setup and scripts
- Auto-load bundle (AutoCAD `ApplicationPlugins`), so that only `SHIMMYSTART` is needed, without `NETLOAD`.
- `tests/live_suite_2027.py` and `acad_diagnostics` still assume older paths and file lists; review them.

## Guide
- Cell 004 (version history) is typed by hand in the builder. Generate it from the version log.
- The status date (`STATUS_DATE`) is fixed in the builder. Generate it, or store a date for each cell.
- The project name overflows the title block.
- The text for cells 002 to 009 still describes some older behaviour. Review it against the current docs.
- `acad_make_guide` writes to a fixed dated folder.

## MEDIUM
- Headless DXF build with ezdxf (tests without AutoCAD)
- Visual check: render a sheet or cell and compare with the last good render
- Metadata index: layers, colours and layer states as one QC table
- Area and perimeter calculation
- AutoCAD LT, GstarCAD and ZWCAD compatibility (COM route)
- Dimension styles (scale, arrows); tolerance
- Layer filters and layer states (save and restore)
- Sheet index (sheets with their titles and numbers)
- Purge unused layers, blocks and styles
- Image background transparency
- Layout rename and delete; xref unload
- PDF underlay page choice; image clipping
- Text style tools; multileaders; table styles and merged cells
- Decide whether to turn on SendCommand for a live test (`SHIMMY_ALLOW_SENDCOMMAND=1`; the owner's decision)

## LOW
- Undo and redo (parked: several routes failed, see the development history)
- Trim and fillet cases not yet built
- Sheet set manager; dynamic block parameters; 3D solids; gradient hatch
- UCS tools; image DPI; flatten; inspect for 3D vertices; area of closed shapes and hatches
- Close open polylines; copy and paste as block; copy with base point
- Edit block attributes in bulk; replace block; TXT to MText
- Show and hide panels; switch windows and tabs; drawing compare

## Web page
- Publish with GitHub Pages (Settings > Pages > main branch, root), then check links and previews.
- The plotted cyan text is faint on white. Plot the guide with darker colours for easier reading.
