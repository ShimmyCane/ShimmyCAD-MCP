# Sheet sets

Status: written and tested against a fake Sheet Set Manager (`tests/sim_sheetset.py`). The plug-in side is **not compiled
and has never run in AutoCAD**. Everything is marked Unverified until a live run. See the test plan below.

Decision (2026-12-03): the real Sheet Set Manager only. The earlier layout-name index was removed.

## What it does

| Tool | Does |
|---|---|
| `acad_sheetset_probe` | Is the Sheet Set Manager COM class on this PC, and which classes are registered |
| `acad_sheetset_list` | Sheets, subsets, template, new-sheet folder, and how the drawing files sit in folders; flags duplicate numbers, missing titles, missing files, drawings outside the sheet set's folder |
| `acad_sheetset_add_sheet` | Adds a sheet, which in AutoCAD makes a new drawing file from the template layout. Optional subset, template, folder, and a title block xref |
| `acad_sheetset_renumber` | Re-numbers or re-names sheets (also title, description, revision, revision date), checked for clashes first |
| `acad_sheetset_table` | Draws the index as a normal AutoCAD table, in the drawing's table style or one you name |
| `acad_list_table_styles` | The table styles in the open drawing |
| `acad_dst_inspect` | Format, size and hash of a `.dst`, read only, no AutoCAD |
| `acad_sheet_profile` | A company's numbering profile (below) |

## How it works, and why

Autodesk documents the Sheet Set Manager as a set of COM objects and states that "DST files should only be modified using
Sheet Set Manager objects" ([Guidelines for Modifying a Sheet Set](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-ActiveX-SSO/files/GUID-6D7E2FAD-BA29-4123-B4DF-52F9EE6E6AA7.htm)).
So the plug-in never edits the file. Facts taken from the Autodesk reference (checked 2026-12-03):

- Entry point is the manager object: `OpenDatabase(filename, bFailIfAlreadyOpen)`, `CreateDatabase`, `FindOpenDatabase`,
  `Close` ([AcSmSheetSetMgr](https://help.autodesk.com/cloudhelp/2021/ENU/AutoCAD-ActiveX-SSO/files/GUID-3B1B55A7-2C9D-49C3-87E6-EA4A849A6352.htm)).
- A change needs `LockDb`, then `UnlockDb(owner, commit)`. `commit=false` rolls back by reloading the file, and every
  object pointer is then invalid ([Create or Open a Sheet Set Database](https://help.autodesk.com/cloudhelp/2021/ENU/AutoCAD-ActiveX-SSO/files/GUID-A72E5F7E-D18F-4171-8D30-58FEFCC76E03.htm)).
  The plug-in locks once per tool call, makes all its changes, and commits once. Any error rolls back.
- `GetSheetSet()` gives the sheet set. `GetSheetEnumerator()` lists its components in order, and `Next` returns nothing at
  the end. A component is a sheet or a subset (`GetTypeName`); subsets nest
  ([AcSmSheetSet members](https://help.autodesk.com/cloudhelp/2015/ENU/AutoCAD-ActiveX/files/GUID-D28ACEC0-BA5A-4568-B05F-7B60EBD08AF7.htm)).
- Sheet members: `GetNumber/SetNumber`, `GetTitle/SetTitle`, `GetName/SetName`, `GetDesc/SetDesc`, `GetLayout/SetLayout`,
  revision number and date, issue purpose, category, do-not-plot
  ([AcSmSheet](https://help.autodesk.com/cloudhelp/2016/ENU/AutoCAD-ActiveX/files/GUID-C3AA3D37-1B2F-42DB-87ED-7738884F3499.htm)).
- Adding a sheet: `AddNewSheet(name, desc)` builds the sheet but does **not** insert it; `InsertComponent(newSheet, beforeComp)`
  does (null means the end). `ImportSheet` takes a layout reference for an existing drawing and also needs `InsertComponent`
  ([Add a Sheet Set to a Database](https://help.autodesk.com/cloudhelp/2021/ENU/AutoCAD-ActiveX-SSO/files/GUID-8254B527-CD84-474D-90B0-E8233D12A332.htm)).
- Where new sheets go and which template they use: `SetNewSheetLocation(fileRef)` and `SetDefDwtLayout(layoutRef)`, on the
  sheet set and on each subset. `GetNewSheetLocation` and `GetDefDwtLayout` read them back.
- This is the legacy Sheet Set Manager. The API does not cover the web version added in AutoCAD 2023.
- The type library is `AcSmComponents24` (shown in the 2021 docs); the plug-in finds the newest `AcSmComponents*` class that
  is registered, so it does not hard-code a number.

## Not yet confirmed (read before the first live run)

- Whether `AddNewSheet` plus `InsertComponent` makes the new `.dwg` on disk, or only the sheet set entry. The tool reports
  `file` and `file_exists` so you can see. If no file appears, the fallback is to create the drawing from the template with
  `acad_new_drawing` and `ImportSheet` it. Do not build that until the live run says it is needed.
- The accessors on the reference objects that give a file name. The docs show `ResolveFileName` (and `GetReference` for a
  missing file). The plug-in tries `ResolveFileName` and `GetFileName`, by return value and by reference, and lists in
  `notes` any that failed. That output tells us the right one.
- The COM class names used to build file and layout references (`AcSmFileReference`, `AcSmAcDbLayoutReference`). The probe
  reports whether each is registered.
- Passing "null" for the insert position through late binding. If it fails, the plug-in falls back to `InsertComponentAfter`
  with the last sheet.

## Title blocks

The title block is a drawing attached to each new sheet as an xref (confirmed 2026-12-04). The template-layout route stays as an option.

- **From the template:** a template layout (`template_file` + `template_layout`) that already holds the title block. Every
  new sheet starts with it. This is how Sheet Set Manager is normally used.
- **As an xref:** `title_block_xref` opens the new sheet's drawing, attaches the title block with `acad_attach_xref`, and
  saves. If that fails the sheet still exists; the reply says why. Not tested.
- Sheet set fields in a title block (number, title that update from the set) are a template matter, not done here.

## Paths and folders

`acad_sheetset_list` reports, for the sheet set file's own folder: the folder each sheet drawing is in (relative to it
when inside), drawings outside it, missing files, and whether new sheets would be created inside that folder
(`server/shimmy_acad/sheetset_paths.py`). Windows paths on any platform.

## Company numbering profiles

`acad_sheetset_list(profile="name")` records the sheets in a profile; `acad_sheet_profile` shows it and stores what a range
means (`A-5xx` = details). Formats it knows: `A-101` and `A-1`, `A-1.01`, `1-01`. Profiles hold company data, so they live
in `%LOCALAPPDATA%\ShimmyACAD2027\profiles\`, not in git; `profiles/default.json` is the empty template. Meanings are set
by you, not guessed. Profiles do not change how numbers are read yet.

## Safety

Every write copies the `.dst` to `<name>.dst.bak-<date-time>` first, checks the request in Python before sending it, and
rolls back on any error. A sheet's number and name change in the set; the drawing file is not renamed. Reading is
read-only. Removing sheets is not built.

## Test plan (on your laptop, on a COPY of a sheet set)

1. `acad_sheetset_probe`. Expect `available: true`, a prefix like `AcSmComponents24`, classes registered. Report the output.
2. `acad_sheetset_list` on a copy. Compare to the Sheet Set Manager palette: sheets, subsets, numbers, titles. Read `notes`.
3. `acad_dst_inspect` on the same file. Note the format. Does it match what `acad_sheetset_list` found?
4. `acad_list_table_styles`, then `acad_sheetset_table` with the default style and with a named style. Check by eye.
5. `acad_sheetset_renumber`: change one title, then swap two numbers. Check the palette. Try a clash: it must refuse.
6. `acad_sheetset_add_sheet` with a template. Is the new `.dwg` on disk? Is the template's title block in it?
7. Same with `title_block_xref`.
8. Open the `.bak-` file's sheet set to confirm the backup is good. Then restore it.

## Still open

- Remove a sheet, create or reorder subsets, sheet views, custom properties, publish, eTransmit.
- Let a company profile guide number parsing once real profiles exist.
