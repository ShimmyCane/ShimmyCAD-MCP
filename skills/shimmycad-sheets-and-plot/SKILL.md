---
name: shimmycad-sheets-and-plot
description: "Set up layouts, viewports, title blocks and page setups, and plot PDFs with the ShimmyCAD MCP. Use for sheets, paper space, viewport scale or plotting to PDF in AutoCAD."
---

# ShimmyCAD: sheets and plotting

1. `acad_status`, then `acad_list_layouts`. Confirm the drawing and which sheets may change.
2. **Layout:** `acad_create_layout` (24x36, 30x42, letter, tabloid or custom). If a size is refused, the error lists what the plotter has.
3. **Viewport:** `acad_add_viewport`. `scale_factor` is drawing units per paper inch: 48 is 1/4 in = 1 ft, 96 is 1/8 in = 1 ft, 1 is full size. Confirm the scale with the user.
4. Adjust a view with `acad_set_viewport_view`.
5. **Sheet content:** `acad_build_sheet`, `acad_add_title_block`, `acad_add_sheet_text`, or `acad_add_mtext` with `layout`. Most other drawing tools add to model space only.
6. **Page setup:** `acad_create_page_setup`, then `acad_apply_page_setup`. Applying one overwrites that layout's plot settings, so ask first for sheets you did not create.
7. **Plot:** `acad_plot_pdf` with a new file name. Ask before replacing an existing file. Wait for one plot to finish before starting the next.
8. **Check:** `acad_get_geometry` with the layout's name. Ask the user to open the PDF and check paper size, scale, orientation and centring. Do not say a plot is correct unless it was looked at.

## Problems
- Wrong corner, size or rotation: compare `acad_layout_info` and `acad_get_page_setup`.
- "Center the plot" can be greyed out for plotters with no margins.
- Something is missing from the print: check for no-plot layers (`acad_set_layer_plot`).

There are no tools to rename or delete layouts.

## Before a PDF is shared
Title blocks, notes and paths can hold names, client details and folder paths. Tell the user to check the PDF before sending or publishing it.
