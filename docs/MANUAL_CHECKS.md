# Manual checks

Run by a person with AutoCAD open, on a test drawing (never a client drawing). Tick each line in the copy that
`python tools/quality_check.py manual` writes to `Test/quality/`. Note the date, the AutoCAD year, and the server
and plugin versions (from `mcp-check`) at the top of that copy.

## Drawing results

- [ ] Open the guide PDF (`mcp-guide`) and look at each sheet: text is legible, layers are right, nothing is missing.
- [ ] A line, a polyline, a hatch and a text note look the same in AutoCAD as the tool said they would.
- [ ] A rev cloud (`acad_convert_revision_cloud`) looks right at the sheet scale, both small and large.
- [ ] A block inserted with attributes shows the attribute values.
- [ ] A PDF plot of one sheet opens and matches the layout.

## Safety

- [ ] A tool that erases needs `confirm=true`: Claude asks first.
- [ ] A save outside the project folder asks first.
- [ ] `acad_send_command` refuses while its flag is off.

## Claude chat

- [ ] In a fresh chat, the tool list is the expected size for the `SHIMMY_TOOL_GROUPS` setting.
- [ ] `acad_review_depth` shows the current depth; a result with a flag shows its `review` field.
- [ ] Claude explains a flag in its own words and does not hide it.

## Install

- [ ] `quick_start.bat` on a PC without the development setup.
- [ ] `mcp-check` reports the versions and the open drawing.
