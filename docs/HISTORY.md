# Development history

The detailed build record: the original milestone plan, build rounds and live-test results, moved out of
`todo.md`. It is a log as written at the time, so older entries can be out of date. For a summary see the
[version log](../CHANGELOG.md); for open work see [todo.md](../todo.md).

Some entries name files that have since been retired and are not in this repository.

## Milestone plan, build rounds and live results

Versions are ordered. Each version has an Included and an Excluded list. Anything in Excluded is queued for a later version or dropped. Research items are marked **[research]**.

**Status key:** built = code written and unit-tested; live = verified in AutoCAD 2027.

**Pulled forward on request (2026-11-23):** layouts and viewports (from v0.8), markups (dimension, label, leader, from v0.2), PDF output (AutoCAD plot plus a sheet renderer), geometry readback, verbose logging with step-level error locations. Built and unit-tested (97 pytest). Live check pending in V1.02.

### v0.1 — Connection and basics — built (live: pending)
**Included**
- Plugin loads in AutoCAD 2027; bridge on `127.0.0.1` with per-run token
- MCP server connects, `ping` and `get_status` tools
- Open, save, save as, close active drawing (confirm flag on close)
- Lines (start/end, layer, colour)
- Polylines: open and closed, vertices with bulge for arcs
- Layers: create, set colour, linetype, lineweight, on/off, current
- Query: list entities by type/layer, count, extents
- Unit tests for argument validation (no AutoCAD needed)
- README with Claude Desktop config

**Excluded**
- Hatch, text, blocks, layouts, xrefs, images, sheet sets, SendCommand

### v0.2 — Text
**Included**
- Single-line text (`TEXT`): content, height, rotation, justification, layer
- MText (text notes): content, width, height, rotation, attachment point
- Text styles: list, create (font, height, width factor)
- Edit existing text content and height

**Excluded**
- Fields, tables, multi-language font mapping

### v0.3 — Transforms and block basics — BUILT (live pending, 2026-11-23): move, copy, rotate, scale, mirror, erase (confirm). Unit-tested.
**Included**
- Move, copy, rotate, scale, mirror, erase (erase needs confirm)
- Insert block by name with rotation, X/Y/Z scale, insertion point
- List blocks in drawing; block properties (name, base point)
- Create block from selected or specified entities (base point, optional erase original with confirm)

**Excluded**
- Attribute values (v0.4), dynamic block parameters, block library import (v0.5)

### v0.4 — Block attributes and block library — BUILT (live pending, 2026-11-23): attributes on insert, get and set attributes, list and import blocks from a DWG. Block library: `library/` folder with synthetic test blocks (`archive/trees_and_block_experiments/make_sample_blocks.py`, archived 2026-11-25) and `acad_list_library`. Name clash on import becomes `NAME_copy01`.
**Included**
- Attribute definitions and values on insert
- Read and set attribute values on existing block references
- Block library: a folder of DWGs the user names; list and insert from it
- Import blocks from another DWG (`WBLOCK`-style copy, no bind of xrefs)

**Excluded**
- Dynamic blocks with parameters and actions

### v0.5 — Hatch — BUILT (live pending, 2026-11-23): pattern and solid hatch on a closed polyline. Associative still excluded.

### v0.5 (original scope) — Hatch
**Included**
- Pattern hatch: pattern name (ANSI31 etc.), scale, angle, on closed boundaries
- Solid fill
- Hatch boundary from selected closed polyline or from entities

**Excluded**
- Associative hatch (dropped for now, revisit later)
- Gradient hatch

### v0.6 — Images
**Included**
- PNG attach as raster image: file path, insert point, scale, rotation, clip boundary
- List and remove raster images
- PDF underlay attach (`PDFATTACH`): file path, page, insert point, scale, rotation, clip **[research]** API and page selection in AutoCAD 2027

**Excluded**
- PDF vector import (`PDFIMPORT`), later version
- Image editing after attach (beyond transform and clip)

### v0.7 — Xrefs
**Included**
- Attach, detach, reload, unload external references (DWG)
- List xrefs with status (loaded, unloaded, missing, path)
- Detach and unload need confirm flag
- Path check: warn if xref file is outside the project or test folder

**Excluded**
- Bind (later version, needs confirm)
- Xref layer and visibility overrides

### v0.8 — Layouts and viewports — DEFERRED (2026-11-23)
Blocked: AutoCAD refuses layout setup calls for DWG To PDF (paper names, then set centred under scale-to-fit). Six live cycles spent. Resume later with an offline check of the plot settings against a known-good layout. Plot style acad.ctb is accepted. The sheet still draws any layout geometry that exists.

### v0.8 (original scope) — Layouts and viewports
**Included**
- List, create, rename, delete (confirm), switch layouts
- Page setup: paper size 24x36, 30x42, and custom (width/height in inches), plot scale
- Create viewport on a layout at a set scale, position and size
- Viewport lock and scale changes

**Excluded**
- Plot style editing, plot to PDF/printer

### v0.9 — Sheet sets **[research]** (priority)
**Included**
- Research: sheet set manager API in AutoCAD 2027 (COM vs .NET, `AcSmCom` or similar) **[research]**
- Open sheet set (`.dst`), list sheets and sheet subsets
- Add and remove sheets, sheet properties (number, title) **[research first]**
- Link a layout to a sheet

**Excluded**
- Sheet set templates, sheet publishing, title block field sync

### v1.0 — Hardening and release
**Included**
- Security review: bridge token, loopback only, path checks, no secrets in logs
- Full README, troubleshooting, Claude Desktop and Claude Code config
- Lessons learned, brief updated
- Copy to public GitHub repo (the maintainer decides when; `.gitignore` checked)

**Excluded**
- Bind xref (candidate for v1.1 with confirm)
- Associative hatch (candidate for v1.1)
- SendCommand (kept as flagged option, not default)

### Parking lot (not scheduled)
- Associative hatch
- Bind xref
- PDF vector import
- SendCommand raw command tool (flagged)
- Plot to PDF
- Dynamic block parameters

### Status update (2026-11-23, late)
- **PDF graphics:** restyled to a general graphic-standards feel: panel title bar under the drawing, title block in ruled cells (project, sheet, run, sheet number), line-weight hierarchy (markups heaviest, geometry medium, dimensions lightest), key moved clear of the title block. Headless preview V1.06.03. Done for now.
- **Next PDF items:** (a) per-category colour and pattern keys (EPA-style, general vibe only); (b) note placement and leader gap, only if an annotated detail sheet is needed; (c) the capability page should show proof, not only status (needs a live run; see the screenshot plan).
- **Built, live pending:** v0.3 transforms (move, copy, rotate, scale, mirror, erase with confirm), v0.4 block insert, list, attributes and DWG import (built 2026-11-23, live pending), v0.5 hatch (pattern and solid; associative excluded).
- **Deferred:** v0.8 layouts (see its entry above).
- **Next live run:** V1.07 (label already set in tests/live_suite_2027.py). Needs redeploy, NETLOAD, SHIMMYSTART first.

- Guide cell 018 (BLOCKS): needs a block definition tool (create a block from drawn objects) so the guide can show an insert. Until then the drawing has no block to insert and the cell cannot show a sample.

- Better table for the guide: a table tool (acad_add_table) that draws rows and columns with text in each cell, so guide cells such as 027 TABLES can show a real table sample instead of a grid of lines and text.

- Live check of the page setup command (acad_get_page_setup, acad_set_page_setup) after a reload: set Center the plot on MCP_GUIDE_1 to MCP_GUIDE_5, then plot one sheet and check its position on the PDF.
- Update the five guide layouts' title blocks and version log after the page setup check: SHEET n OF 5, the TITLE line on sheets 4 and 5 (STATUS label), the notes ranges (1-9, 10-18, 19-27, 28-36, 37-45) and a V5 version line.
- Add acad_change_layer (move an existing object to another layer without erase and re-add).

### Next build: commands to add (2026-11-24)
- acad_new_drawing (QNEW): start a blank drawing so the guide builder can run without the user opening one.
- acad_change_layer: move an existing object to another layer without erase and re-add (needed for the flagged repeats).
- acad_create_block: define a block from existing objects (needed for guide cell 018).
- acad_add_table: draw a real table (cell 027 and the status tables).
- acad_trim and acad_fillet: real trim and fillet, replacing the workaround in cell 017.
- acad_undo: undo the last change (safer test runs).
- acad_regen and acad_zoom_extents: refresh the display after a build (avoids the stale-view problem).
- acad_set_viewport_view: set each viewport's view centre and scale, so every layout shows only its own sheet.
- acad_add_array: rectangular and polar arrays (cell 016).
- acad_attach_xref: attach an xref (cell 024 and 031).

### Done (built 2026-11-24, not yet live-checked)
- acad_new_drawing (QNEW), acad_regen, acad_change_layer, acad_set_viewport_view.

### Built 2026-11-24, live check pending
- acad_create_block (name, handles, base_point; erase_originals needs confirm; insert optional). Cell 018 can now show a real block once it is live-checked.
- acad_add_table (rows, cols, values, sizes). Cell 027 can use it after a live check.
- acad_undo (steps 1 to 20), acad_zoom_extents.
- acad_add_array (rectangular, built as copies, at most 500). Cell 016 can use it.
- acad_attach_xref (.dwg only; a file outside the project folder needs confirm_outside_root). Cells 024 and 031.
- Tests: tests/test_build_tools.py (wire format and refusals). Python suite: 215 passed. Plugin compiles (Release-2026).

### Still open
- acad_trim and acad_fillet (needs intersection maths; cell 017 keeps the workaround).
- Polar array, match properties, no-plot layers, associative hatch, bind xref.

### NOT WORKING (2026-11-25): acad_undo and acad_zoom_extents
- Editor.Command("._U") and Editor.Command("._ZOOM", "_E") are refused from the bridge with eInvalidInput, also under doc.LockDocument().
- SendStringToExecute("._UNDO 1") and "._U" queued text ran but removed nothing (entity count unchanged).
- Next idea if revisited: run the command on the AutoCAD main thread via Application.Idle, or drop the tools. Undo is covered in practice by erase with confirm.

### Built 2026-11-25, live check pending (round 4)
- acad_polar_array (copies and rotations about a centre, at most 200 items; for cell 016's polar side).
- acad_match_properties (colour, layer, linetype, lineweight, linetype scale from one object onto others).
- acad_set_layer_plot (plottable flag per layer: the no-plot setting).
- acad_bind_xref (needs confirm; binds an attached xref into the drawing).
- Tests: tests/test_build_tools.py. Python suite: 222 passed. Plugin compiles (Release-2026).

### Still open (after round 4)
- acad_trim and acad_fillet (intersection maths).
- Associative hatch; PDF and image underlays.

### Live-checked 2026-11-25 (after the 22:39 reload)
- acad_polar_array, acad_match_properties, acad_set_layer_plot (on and off, layer 0), acad_bind_xref (refused without confirm, bound with confirm). All behaved as specified in a scratch drawing.
- Build warning fixed in Handlers.NewDrawing.cs (nullable Document). Takes effect on the next reload.

### Round 6 (2026-11-25), built, live check pending
- acad_fillet_lines (two lines, arc of a given radius; lines only).
- acad_trim_line (trim a line at its crossing with another line; lines only).
- acad_add_associative_hatch (hatch linked to its boundary; SOLID or a named pattern).
- acad_attach_image (PNG/JPG under the drawing; outside the project needs confirm_outside_root). The image-to-definition reactor is not set: check the image draws after a live run.
- 027 table: AddTable now returns row0_text and rows_read so the header fault can be read back. The fault is not fixed yet.
- NOT BUILT: PDF underlay (no reliable AutoCAD API for it here); trim and fillet for arcs, circles and polylines.
- Tests: 229 passed. Plugin compiles with 0 warnings, 0 errors.

### Round 7 (2026-11-25): built, live check pending
- acad_attach_pdf (PDF underlay, first page; PdfDefinition and PdfReference from acdbmgd). Members confirmed by compile probe: SourceFileName, DefinitionId, Position, Width.
- Table fix: rows set to Header (row 0) and Data (the rest). Cause: a new AutoCAD table starts with a title row and a header row, so the first values row landed in the title. Verify on the render of 027.
- Tests: 232 passed.

### Failed and open register (with cause and fix)
| Item | What failed or is open | Cause (suspected) | Fix to try | How to prove |
|---|---|---|---|---|
| 027 table header | Header row showed only ITEM | Title row and header row from the default table | Row styles set explicitly (built) | Render 027 after reload |
| Image underlay | Image reactor not set | RasterImageDef reactor API not confirmed | Compile-probe the RasterImage member names; set the reactor | Image draws after reload; if not, probe |
| PDF underlay | No page selector in the API | Page is not a settable member here | Use page 1 only; probe for a page member next round | Render shows page 1 after reload |
| Undo | Editor.Command refused (eInvalidInput) | Bridge is not in a command context | Run through Application.Idle, then check the entity count | Count drops by one after undo |
| Zoom extents | Editor.Command refused | Same as undo | Same as undo | View changes after zoom (check by render) |
| Trim and fillet, curves | Lines only | Not built | Arc and polyline fillet next round | Test on a known corner |
| Associative hatch | Created live, not tested for update | Moving the boundary not tested | Move the boundary; hatch should follow | Hatch extents change after move |
| Fillet and trim (lines) | Live ran, output not checked on render | Not rendered | Render the corner | Corner looks right in the render |

### Next round (proposed, in order)
1. Undo and zoom through Application.Idle (remove the tools if it still fails).
2. Fillet and trim for arcs and polylines.
3. Image reactor: probe RasterImage members; confirm the image draws.
4. Associative hatch update test.
5. Guide cells for the round 6 and 7 tools (cells 017, 022, 023) once they are live-checked.

### Live results after the 2026-11-25 reload (round 7 check)
- 027 table: readback correct (ITEM, QTY, NOTE in row 0; 3 rows). Drawn result not yet rendered.
- PDF underlay: FAILS, eNotInDatabase when creating the ACAD_PDFDEFINITION dictionary in a new drawing. Attempt 2 (add before set) also failed. Cause suspected: the dictionary is not created the way AutoCAD expects in this version. Next: probe the dictionary calls, or attach through the PDFATTACH command.
- Image underlay: FAILS, eNotInDatabase at ACAD_IMAGE_DICT / RasterImageDef, same suspected cause.
- Undo and zoom through Application.Idle: FAILS (AutoCAD did not go idle within 10 s). Suspected: the Idle event does not fire while the bridge is busy. Next: test Idle with a timer, or drop the tools.

### DIFFICULT (flagged 2026-11-25): acad_undo and acad_zoom_extents
- Attempt 1: Editor.Command("._U") and Editor.Command("._ZOOM","_E") refused from the bridge (eInvalidInput).
- Attempt 2: Editor.Command under doc.LockDocument(): still eInvalidInput.
- Attempt 3: queued text via SendStringToExecute ("._UNDO 1", then "._U"): ran but removed nothing.
- Attempt 4: Application.Idle with Editor.Command: AutoCAD never went idle within 10 s, so nothing ran.
- Status: tools removed. Idle route is still in the plugin as undo_idle and zoom_idle (test-only, no server tool). Do not build on it until a probe shows Idle firing.

### Live 2026-11-25 (iteration 1 of dictionary fix)
- Image underlay: PASS. The helper dictionary (RasterImageDef.GetImageDictionary / CreateImageDictionary) and SourceFileName then Load give an IMAGE entity.
- PDF underlay: FAIL at the reference (eFilerError). Cause: the PdfDefinition was never loaded; UnderlayDefinition.Load(password) is the step. Fix compiled (Load(string.Empty) after SourceFileName). Needs a reload to test (iteration 2).

### Live 2026-11-25 (after the batched reload)
- PDF underlay: PASS. Creates a PDFUNDERLAY entity (first page). Cause of the earlier eFilerError: the definition was not loaded; UnderlayDefinition.Load(password) is now called.
- Polyline corner fillet: PASS on a 90-degree corner (new vertex count 5, bulge 0.414 = tan(pi/8)). Visual check of the arc not yet done.
- Image underlay: PASS (earlier).
- Still open: associative hatch update test; undo and zoom (difficult, flagged); trim and fillet for arcs and circles.

### Live 2026-11-25 (after reload): 027 table
- PASS. V2.17 sheet 3 renders the header (ITEM, QTY, NOTE) and the data row (BLOCK A, 4, OK) correctly. The row-style fix works.

### Review of the to-do list (2026-11-25)
| Item | Status | Evidence |
|---|---|---|
| V1.14 plot 30x42 and read the PDF size | DONE | V2.x sheets plot at 42x30 in; page size 3024 x 2160 pt |
| Live check: offset, polyarc, hatch, transform, spline, blocks | PARTIAL | Blocks, hatch (solid and pattern), transform: live. Offset, polyarc, spline: not live-checked |
| ACAD_ADD_TABLE | DONE | live: rows, header and readback (027) |
| Trim and fillet | PARTIAL | live: fillet of two lines, trim of a line, polyline corner fillet. Not done: arcs and circles |
| XREF and PDF/IMAGE underlay | PARTIAL | live: attach xref, bind xref, image, PDF (first page). Not done: reload, detach |
| Block definition tool | DONE | live: create_block, insert_block |
| Trim, extend, break, fillet, chamfer; table objects; ACAD_EDIT_TEXT | PARTIAL | table objects done; trim/fillet partly. Not done: extend, break, chamfer. ACAD_EDIT_TEXT = acad_change_text (exists, not live-checked) |
| Angled, radius, diameter dimensions; dimension text override; no-plot layers | PARTIAL | no-plot: DONE (live). Dimensions: only aligned dimension exists. Not done: angled, radius, diameter, text override |
| Xref reload, detach | NOT DONE | |
| PDF and image underlay import | DONE (basic) | live pass; synthetic test files now in tests/fixtures |
| Associative hatch; islands; block redefine | PARTIAL | associative hatch: created live; update-on-move test pending. Islands and block redefine: not done |
| Undo and redo | TABLED | three tries failed (see lessons). Moved to parking lot |
| Match properties | DONE (live) | cell 046 on sheet 6 |
| Raw AutoCAD commands (SENDCOMMAND) | NOT DONE, needs your go-ahead | the config flag is off by default; enabling it is a security setting, so I'll ask first |

### Synthetic test files
- tests/fixtures/synthetic_plan.pdf (one page, labelled not a real drawing)
- tests/fixtures/synthetic_logo.png (plain test image)

### Next (proposed, in order)
1. Dimensions: radius, diameter, angled (plugin, compile check).
2. Extend, break, chamfer, and arc/circle trim (plugin).
3. Xref reload and detach (plugin, confirm on detach).
4. Associative hatch update test; islands.
5. Ask before enabling SENDCOMMAND.

### Round 9 (2026-11-25): built, live check pending (reload first)
- Dimensions: acad_add_radial_dimension, acad_add_diameter_dimension (DiametricDimension in the API), acad_add_rotated_dimension.
- Lines: acad_extend_line (to a boundary line), acad_break_line (remove the part between two points), acad_chamfer_lines (two distances).
- Xrefs: acad_detach_xref (needs confirm), acad_reload_xref.
- Arcs: acad_trim_arc (an arc crossed once by a line; the keep point side is kept).
- Hatch: acad_add_associative_hatch takes island_handles (inner closed boundaries).
- Blocks: acad_redefine_block (needs confirm; keeps attribute definitions).
- Raw commands: acad_send_command. OFF: refused unless SHIMMY_ALLOW_SENDCOMMAND=1 is set by the user, and needs confirm=true for each command. The flag is not set in this project.
- Synthetic test files in tests/fixtures (PDF and PNG).
- Tests: 246 passed. Plugin compiles (0 warnings, 0 errors).

### Still open after round 9
- Trim and fillet of circles and of arcs with lines or other arcs (only arc trim by a line is built).
- Undo and redo: parked (see the lessons).
- Live tests of all round 9 commands (after the reload), and the hatch update test.

### Round 9 live check (2026-11-25, after reload)
- PASS: radial, diameter and angled dimensions; extend, break, chamfer (endpoints read back and correct); hatch with extents readback; SENDCOMMAND refused while the flag is off.
- FAIL (gap, not a bug): trim arc. The test used a polyarc, which is not an ARC entity, so the trim correctly refused it. Fixed in round 10 by add_arc.
- NOT YET: hatch follow test (needs entity_extents, round 10); hatch islands.

### Round 10 (2026-11-25): built, live check pending (reload needed)
- acad_add_arc (a true ARC entity) and acad_entity_extents (extents of any entity by handle).
- Tests: 249 passed.
- Next live test: arc trim with a real arc; hatch follows a moved boundary (extents before and after the move); hatch with an island.

### Live check 2026-11-25 (after the 9:18 reload)
- PASS: true arc (ARC entity); arc trim with a crossing line (kept side verified by extents: 18 to 23 on x); hatch with an island created (associative, extents read back).
- FAIL: hatch follow. After the boundary moved (and after a regen), the hatch extents did not change. Either the hatch is not re-evaluated when its boundary moves, or the association is not active. Round 11 adds acad_evaluate_hatch to re-evaluate and report loops and associativity.

### Live check 2026-11-25 (after the 9:20 reload): hatch follow test, second run
- evaluate_hatch: associative True, 1 loop, extents unchanged after the boundary moved (0,20 to 6,26 before and after).
- So the hatch keeps its own copy of the boundary and does not link to it. Cause not yet known.
- Diagnostic added (not yet live): evaluate_hatch now also reports linked_objects (count of GetAssociatedObjectIds()). Next: if linked is 0, the association was not made when the hatch was created. If linked is 1, the link exists and the update call is the problem.
- Rule for the next attempt: check association before writing any fix.

### Round 12 (2026-11-25): built, live check pending (reload needed)
- acad_set_dimension_text (dimension text override; '<>' keeps the measured value).
- acad_trim_circle (circle replaced by the arc on the keep side; the line must cross the circle twice).
- Tests: added; plugin compiles with 0 warnings.

### Live tests for the next reload (no new code)
- Offset, polyarc, spline (built, never live-checked).
- Xref reload and detach (detach needs confirm).
- Block redefine (confirm needed).
- Dimension text override and circle trim (round 12).
- Hatch follow test: parked. Use the linked_objects readback when it is picked up again.

### Still open
- Fillets between an arc or circle and a line; arc-to-arc trim.
- Undo and redo: parked.
- SENDCOMMAND: built and gated off; needs the user to set SHIMMY_ALLOW_SENDCOMMAND=1 before a live test.

### Live results 2026-11-25 (reload after round 12)
- PASS: offset, polyarc, spline (built-only tools now live). Xref reload; xref detach (refused without confirm, done with confirm). Block redefine (refused without confirm, done with confirm). Aligned dimension with text override ('4 TYP'). Circle trim (circle becomes an ARC on the keep side).
- Test-script mistakes fixed (not tool faults): wrong parameter names for add_markup; a cutting line that only touched the circle.
- Not tested: hatch follow (parked); SENDCOMMAND (flag off).

### High-priority items completed up to 2026-11-25"
into guide cell 005. Keep that section short (8 bullets or fewer, under 110 characters each).

### High-priority items completed up to 2026-11-25
- DONE LIVE: page setup and plot one sheet (PDF 3024 x 2160 pt = 42 x 30 in)
- DONE LIVE: change text (ACAD_EDIT_TEXT) and match properties (target colour 5 to 1)
- DECISION: enable SENDCOMMAND? (SHIMMY_ALLOW_SENDCOMMAND=1). Your call
- DONE LIVE: hatch follow (refresh_hatch rebuilds the loops; extents follow)
- DONE LIVE: fillet line to arc (tangent points as expected); fillet arc to arc
- DONE: run notes moved out of the synced folder (into LOCALAPPDATA)
- DONE: cell 005 caption; cells 013 and 014 now LIVE
- PARTIAL: licences: MIT for two projects in the search snippets; check the rest on GitHub
