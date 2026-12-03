# Sheet sets

Status: the sheet index (option B) is built and tested offline. The real Sheet Set Manager (option A) is a design only.
Nothing here has been run against AutoCAD yet.

## What a drafter wants

A list of sheets with numbers, titles and revisions that stays in step with the layouts, and a way to put that list
on a cover sheet. AutoCAD's Sheet Set Manager (SSM) does this with a `.dst` file. This server can do part of it today
without SSM.

## Options

| | What | Works today | Needs AutoCAD to test |
|---|---|---|---|
| A | Drive the real SSM from the plug-in through its COM objects (`AcSmComponents`: sheet set manager, database, `AddNewSheet`, `ImportSheet`, `CreateSubset`) | No | Yes |
| B | Build the index from layout names, keep titles and revisions in `<drawing>.sheets.json`, draw it as a table | Yes | Only for the table |
| C | Edit the `.dst` file directly | No | Yes. Not recommended: the format is not documented in a source we have checked |

**Recommendation:** use B now, and build A only if you want sheets to open and publish from SSM. B covers the index and
numbering checks, and it never touches a `.dst`, so it cannot damage one.

## What B does (built)

- `acad_sheet_index`: reads layouts named like `A-101 First Floor Plan`. Sorts by discipline (G, C, L, A, S, M, E, P, F, T),
  then number. Reports duplicate numbers, missing titles, layouts with no number (left out), and notes for a sheet that
  no longer exists. `set_titles` saves title, revision and date beside the drawing.
- `acad_sheet_index_table`: draws that index as an AutoCAD table.
- Synthetic test data: `tests/fixtures/synthetic_sheetset.json` (invented layout names, one duplicate, one unnumbered
  layout, one stale note). Tests: `tests/test_sheetset.py`.

Limits: one drawing only (sheets in other drawings are not seen). Revision and date are what you type, not read from a
title block. Layout names must follow the convention.

## What A would need (not built)

Facts from the SSM COM documentation, to be checked against a real install before any code is written:

- Open through the sheet set manager object, load a `.dst`, and lock the database before any edit, then unlock.
- Add sheets with `AddNewSheet` (new layout) or `ImportSheet` (existing layout), and subsets with `CreateSubset`.
- It is the legacy SSM only. Whether the 2026 and 2027 interop assemblies match is unchecked.
- Third-party interop packages exist; prefer the Autodesk-shipped assemblies to avoid a new dependency.
- Plug-in work: new handlers in `plugin/ShimmyBridge/`, a Python tool per handler, live tests on a copy of a sheet set.
- Destructive operations (remove sheet, delete subset) would need `confirm=true`.

Sketch only, as text, so it is not compiled or shipped:

```
open  : SheetSetManager.OpenDatabase(path, false)
edit  : db.LockDb(db) ... db.GetSheetSet().AddNewSheet(name, desc) ... db.UnlockDb(db, true)
```

## Test plan

1. Offline (done): `pytest tests/test_sheetset.py`.
2. Bench: open a scratch drawing with 4 layouts named by the convention; run `acad_sheet_index`, then
   `acad_sheet_index_table`; check the table by eye.
3. Before building A: open a real sheet set on a copy; list its sheets through a throwaway script; compare to the index.

## Decisions made (2026-12-03)

- Use the real Sheet Set Manager, and have `.dst` access.
- The index table is a normal AutoCAD table in the drawing's default table style. `acad_list_table_styles` lists
  the styles, and `table_style` on `acad_add_table` and `acad_sheet_index_table` picks one.
- Sheet numbers change from company to company: letter-number (`A-101`, `A-1`), number-number (`1-01`), or letter and
  three digits. Layout parsing accepts all of these. A company profile records which formats it uses (below).
- Moves and edits in review mode are wanted but not tracked yet; they are on the to-do list with a reminder.
- Later: show all of this in the MCP Guide.

## What is built for A (read side only, unverified)

- Plug-in (`Handlers.SheetSets.cs`, not compiled here): `sheetset_probe` finds the registered `AcSmComponents` COM class;
  `sheetset_list` opens a `.dst` and lists its sheets. Both use late binding (`dynamic`), so the file compiles without
  the Sheet Set Manager interop assembly, and a wrong method name shows up as a runtime error, not a build break.
- Server: `acad_sheetset_probe`, `acad_sheetset_list`, `acad_dst_inspect` (no AutoCAD: reports format, size and hash,
  and never writes).
- Not built: anything that writes to a sheet set (add or import a sheet, change a number or title, subsets, sheet list
  table, publish). These wait until the read side has been seen to work on a copy of a real sheet set.

## Typical ways people work with a sheet set

Listed from general knowledge of AutoCAD, to be checked on a real install:

- The Sheet Set Manager palette: sheets, subsets, sheet views, custom properties.
- Sheet set fields in title blocks, so numbers and titles update from the set.
- Its own sheet list table (a table that updates from the set).
- Publish and eTransmit from the set.
- Scripts or plug-ins through the COM objects (what A uses).

## Company numbering profiles

`acad_sheet_index(profile="name")` folds each index into a profile; `acad_sheet_profile` shows it and records what a
range means (`A-5xx` = details). Profiles hold company data, so they live in
`%LOCALAPPDATA%\ShimmyACAD2027\profiles\`, not in git. `profiles/default.json` is the empty template.
The profile records formats and sample titles per range (such as `A-1xx`). It does not guess meanings: you set those.
It does not yet change how layouts are parsed; that comes once there are real profiles to learn from.

## Still open

- Run `acad_sheetset_probe`, then `acad_sheetset_list` on a copy of a real sheet set, and report what comes back.
- Then decide the write side: which edits, and which need `confirm=true`.
- Check that the table style names listed match what you see in AutoCAD.
