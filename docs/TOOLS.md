# Tool guide

118 tools. A further 64 untested stubs are not loaded by default: see [STUBS.md](STUBS.md). Last reviewed 2026-11-25 against `server/shimmy_acad/server.py`.

Back to the [README](../README.md). Open work is in [Tool to-dos](#tool-to-dos).

## Status key

| Status | Meaning |
|---|---|
| **Live** | Succeeded in a running AutoCAD: a successful call in the bridge log, or a pass recorded in the [development history](HISTORY.md). It means the call worked, not that every option was tested or the drawing was checked by eye. |
| **Partial** | Ran in AutoCAD, but the result has not been checked, or part of it has a known limit. |
| **Unverified** | Built. No record of a live run. |
| **Off** | Disabled unless you turn it on. |

## Conventions

- Units are drawing units. Imperial drawings use inches. Nothing is converted.
- Most editing tools take a **handle**, AutoCAD's ID for an object. Drawing tools return it; query and select tools find it.
- Layers, linetypes and text styles must exist before you use them.
- `confirm=true` and `confirm_outside_root=true` are described in [Safety and limits](../README.md#7-safety-and-limits).

## Tool groups and review depth

Load fewer tools to save tokens: set `SHIMMY_TOOL_GROUPS` (for example `core,draw`). The default loads all.
Each result can also carry a `review` field with flags and a heuristic confidence, set by `acad_review_depth`.
See [Testing without AutoCAD](TESTING_OFFLINE.md) for the numbers and limits.

## Project folders

From version 0.2.3. When Claude calls the tools, each chat works in its own project folder. Tools that change a drawing or use a file take the chat's `project_id`. A drawing can be changed only when it sits in that folder, unless you agree otherwise. Read-only tools need no project. See [Safety and limits](../README.md#7-safety-and-limits).

| Tool | What it does | Status |
|---|---|---|
| `acad_project_status` | The remembered main folder, the default project name and existing project names | Live |
| `acad_find_tool` | Searches the ribbon catalogue for a tool by a drafter's words or an AutoCAD command name. Does not touch AutoCAD | Unverified |
| `acad_review_depth` | Sets or shows how many result checks run (off, quick, standard, deep). Does not touch AutoCAD | Unverified |
| `acad_review_mode` | Turns review mode on or off: saves a branch copy, then deletes go to an `MCP-DELETE` layer and adds get a rev cloud. Needs a saved .dwg | Unverified |
| `acad_review_round` | Starts a new review round, closes the last (draws its clouds) and freezes its layers | Unverified |
| `acad_review_status` | Shows review mode, open rounds and the change log file. Does not touch the drawing | Unverified |
| `acad_review_accept` | Accepts review changes: erases deleted entities, removes clouds and review layers. Needs confirm | Unverified |
| `acad_review_reject` | Rejects review changes: restores deleted entities, erases added ones and clouds. Needs confirm | Unverified |
| `acad_sheetset_probe` | Checks that the Sheet Set Manager is available through COM and which classes are registered. Changes nothing | Unverified |
| `acad_sheetset_list` | Reads a `.dst` through the Sheet Set Manager: sheets, subsets, template, new-sheet folder, how drawing files sit in folders, problems. Read only | Unverified |
| `acad_sheetset_add_sheet` | Adds a sheet (a new drawing file) to a sheet set from its template layout; can attach a title block xref. Makes a backup of the `.dst` first | Unverified |
| `acad_sheetset_renumber` | Re-numbers or re-names sheets in a sheet set after checking for clashes. Makes a backup first | Unverified |
| `acad_sheetset_table` | Draws the sheet set's index as a normal AutoCAD table in the chosen table style | Unverified |
| `acad_dst_inspect` | Shows a `.dst` file's format, size and hash without AutoCAD. Read only | Unverified |
| `acad_sheet_profile` | Shows or updates a company's sheet numbering profile. Stored on this PC | Unverified |
| `acad_list_table_styles` | Lists the drawing's table styles and the current one | Unverified |
| `acad_set_projects_folder` | Set the main folder for projects. Needs your choice | Live |
| `acad_start_project` | Make or continue a project folder (default `Project_YYMMDD`, or your own name) | Live |
| `acad_rename_project` | Rename a project folder. Needs your agreement | Live |

## Connection, files and drawings

| Tool | What it does | Status |
|---|---|---|
| `acad_ping` | Check that AutoCAD and the plugin respond | Live |
| `acad_status` | AutoCAD version, open drawings, active drawing | Live |
| `acad_diagnostics` | File paths, log locations, versions, plugin log tail | Live |
| `acad_new_drawing` | Start a blank drawing from `acad.dwt` | Live |
| `acad_open` | Open a `.dwg` | Live |
| `acad_save` | Save the active drawing. Needs a confirmation outside the allowed folders | Live |
| `acad_save_as` | Save to a new `.dwg` path | Live |
| `acad_close` | Close the active drawing (`confirm` if not saving) | Live |
| `acad_list_open_drawings` | List open drawings | Live |
| `acad_activate_drawing` | Switch the active drawing by file name | Unverified |
| `acad_regen` | Regenerate the display | Unverified |

## Layers and properties

| Tool | What it does | Status |
|---|---|---|
| `acad_create_layer` | Create a layer with colour, linetype, lineweight and state | Live |
| `acad_set_layer` | Change a layer, or make it current | Live |
| `acad_list_layers` | List layers and their settings | Live |
| `acad_set_layer_plot` | Set a layer to plot or no-plot | Live |
| `acad_load_linetype` | Load a linetype from `acad.lin` | Live |
| `acad_change_layer` | Move an object to another layer | Live |
| `acad_match_properties` | Copy colour, layer, linetype and weight to other objects | Live |
| `acad_set_transparency` | Set object transparency, 0 to 90 percent | Partial: ran, appearance not checked |

## Draw

| Tool | What it does | Status |
|---|---|---|
| `acad_add_line` | Line | Live |
| `acad_add_polyline` | Polyline, with arc segments and constant width | Live |
| `acad_add_circle` | Circle | Live |
| `acad_add_arc` | True ARC object | Live |
| `acad_add_polyarc` | Arc drawn as a polyline | Live |
| `acad_add_spline` | Spline through fit points | Live |
| `acad_add_hatch` | Pattern or solid hatch on a closed polyline | Live |
| `acad_add_associative_hatch` | Hatch linked to its boundary, with optional islands | Partial: creates; did not follow a moved boundary by itself in two live tests |
| `acad_refresh_hatch` | Rebuild a hatch from its moved boundary | Live |
| `acad_evaluate_hatch` | Re-evaluate a hatch and report its loops | Live |
| `acad_convert_revision_cloud` | Turn a closed polyline into a revision cloud | Partial: ran, appearance not checked |

## Edit

| Tool | What it does | Status |
|---|---|---|
| `acad_transform` | Move, copy, rotate, scale, mirror, erase (`confirm` to erase) | Live |
| `acad_offset` | Offset a line, polyline, circle or arc | Live |
| `acad_add_array` | Rectangular array, as copies (up to 500) | Live (uses copy) |
| `acad_polar_array` | Polar array, as copies (up to 200) | Live |
| `acad_trim_line` | Trim a line at another line | Partial: ran, result not checked on a render |
| `acad_trim_arc` | Trim an arc at a line | Live |
| `acad_trim_circle` | Trim a circle at a line, leaving an arc | Live |
| `acad_extend_line` | Extend a line to another line | Live |
| `acad_break_line` | Remove the part of a line between two points | Live |
| `acad_chamfer_lines` | Chamfer two lines | Live |
| `acad_fillet_lines` | Fillet two lines | Partial: ran, result not checked on a render |
| `acad_fillet_polyline_corner` | Round one polyline corner | Partial: 90 degree corner passed, arc not checked by eye |
| `acad_fillet_line_arc` | Fillet a line and an arc | Live |
| `acad_fillet_arc_arc` | Fillet two arcs | Live |

## Text, dimensions and tables

| Tool | What it does | Status |
|---|---|---|
| `acad_add_text` | Single-line text | Live |
| `acad_add_mtext` | Multi-line text, in model space or on a layout | Live |
| `acad_change_text` | Find and replace text in one layout or all of them | Live |
| `acad_add_markup` | Aligned dimension, label or leader, red by default | Live |
| `acad_add_radial_dimension` | Radius dimension | Live |
| `acad_add_diameter_dimension` | Diameter dimension | Live |
| `acad_add_rotated_dimension` | Rotated linear dimension | Live |
| `acad_set_dimension_text` | Override dimension text (`<>` keeps the measurement) | Live |
| `acad_add_table` | AutoCAD table | Live |

## Query and select

Query and select tools work on model space unless the tool takes a space or layout.

| Tool | What it does | Status |
|---|---|---|
| `acad_get_geometry` | Everything in a space, with coordinates. The best way to check results. | Live |
| `acad_list_entities` | List objects by type and layer | Live |
| `acad_count_entities` | Count objects by type and layer | Live |
| `acad_get_extents` | Bounding box of model space | Live |
| `acad_entity_extents` | Bounding box of one object | Live |
| `acad_query_properties` | Properties of one object | Live |
| `acad_quick_select` | Select by window, crossing, all or a handle list | Live |
| `acad_select_by_properties` | Select by type, layer, colour, linetype or weight | Live |
| `acad_deselect` | Remove matching objects from a handle list | Live |

## Blocks

| Tool | What it does | Status |
|---|---|---|
| `acad_list_blocks` | List blocks in the drawing | Live |
| `acad_create_block` | Define a block from objects (`confirm` to erase the originals) | Live |
| `acad_insert_block` | Insert with rotation, scale and attributes | Live |
| `acad_redefine_block` | Replace a block's contents (`confirm`) | Live |
| `acad_get_attributes` | Read block attributes | Unverified |
| `acad_set_attributes` | Change block attributes | Unverified |
| `acad_list_library` | List drawings in `library/` | Unverified |
| `acad_list_file_blocks` | List blocks in another drawing | Live |
| `acad_import_block` | Import a block from another drawing | Live |

## Xrefs, images and PDF underlays

| Tool | What it does | Status |
|---|---|---|
| `acad_attach_xref` | Attach a DWG as an xref | Live |
| `acad_reload_xref` | Reload an xref | Live |
| `acad_detach_xref` | Detach an xref (`confirm`) | Live |
| `acad_bind_xref` | Bind an xref into the drawing (`confirm`) | Live |
| `acad_attach_image` | Place a PNG or JPG | Live |
| `acad_attach_pdf` | Place a PDF underlay | Partial: first page only |
| `acad_list_images` | List images in the drawing | Unverified |

There is no xref unload tool and no image or underlay clipping.

## Layouts, paper space and output

| Tool | What it does | Status |
|---|---|---|
| `acad_list_layouts` | List layouts | Live |
| `acad_create_layout` | Create a layout: 24x36, 30x42, letter, tabloid or custom | Live |
| `acad_set_current_layout` | Switch layouts | Live |
| `acad_add_viewport` | Add a viewport at a set scale | Live |
| `acad_set_viewport_view` | Set a viewport's centre and scale | Live |
| `acad_add_sheet_text` | Text in paper space | Live |
| `acad_add_title_block` | Title, date and version log | Live (uses sheet text) |
| `acad_build_sheet` | Border, title block, notes and main viewport | Live |
| `acad_add_sheet_outline` | No-plot sheet outline in model space | Live |
| `acad_create_page_setup` | Create a named page setup | Live |
| `acad_apply_page_setup` | Apply a page setup to layouts | Live |
| `acad_get_page_setup` | Read a layout's page setup | Unverified |
| `acad_set_page_setup` | Change centring or plot type | Partial: reported working, no recorded live test |
| `acad_layout_info` | Report plot settings, for plot problems | Unverified |
| `acad_plot_pdf` | Plot a layout with DWG To PDF | Live |
| `acad_export_sheet_pdf` | 8.5x11 review sheet (PDF or PNG) of the geometry | Unverified. Needs the `guide` extra. |

There are no tools to rename or delete a layout.

## Guide builders

| Tool | What it does | Status |
|---|---|---|
| `acad_build_mcp_guide` | **mcp-guide**: build the seven guide sheets in the background (`confirm`). Also offered as the `mcp-guide` prompt. | Live |
| `acad_mcp_guide_status` | Progress and result of that build | Live |
| `acad_build_capability_demo` | Older four-sheet capability demo | Unverified in its current form. For the current guide, use `acad_build_mcp_guide`. |
| `acad_make_guide` | PDF list of the tools. Writes to the fixed folder `Test/261123/`. | Unverified. Needs the `guide` extra. |

## Raw command

| Tool | What it does | Status |
|---|---|---|
| `acad_send_command` | Send one line to the AutoCAD command line | **Off.** Never live-tested. See [SendCommand](../README.md#sendcommand-off-by-default). |

## Tool to-dos

The full backlog is in [todo.md](../todo.md).

### Test next
- Block attributes and library: `acad_get_attributes`, `acad_set_attributes` (needs a drawing with an attribute block), `acad_list_library` with files in it.
- Others: `acad_activate_drawing`, `acad_regen`, `acad_list_images`, `acad_get_page_setup`, `acad_set_page_setup`, `acad_layout_info`.
- Check by eye: fillet and trim on lines, transparency, revision cloud.
- `acad_send_command`: needs the owner's decision to turn the flag on first.

### Not built
- Undo and redo (several routes failed; parked).
- Trim for arcs against arcs, and other curve cases not listed above.
- PDF underlay page selection; image clipping.
- Layout rename and delete; xref unload.
- Text style tools; dimension styles and tolerances; multileaders.
- Layer filters and layer states; table styles and merged cells.
- Area and perimeter; purge; sheet index.
- Sheet set manager; dynamic block parameters; gradient hatch; 3D.

### Platform
- Headless DXF tests without AutoCAD.
- AutoCAD LT and other CAD programs.
- A visual check that compares a render with the last good one.
