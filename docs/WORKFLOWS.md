# Workflows: sheet sets, title blocks, smart blocks

Scope for the next round of drafter workflows. Status key: **Verified** = checked in code or in the docs;
**Unverified** = needs a live run in AutoCAD 2026 or 2027; **Open** = needs a decision from the owner.

## 1. Sheet sets

**Goal:** list a project's sheet set, open it, and add or remove a sheet, with each sheet tied to its layout.

**What exists:** nothing in the server or the plugin. `schematic.md` lists sheet set add and remove as planned.

**API notes (Verified in the docs, not in code):**
- The Sheet Set Object (SSO) API is ActiveX/COM: `AcSmSheetSetMgr` opens or creates an `AcSmDatabase` (a `.dst`
  file); `GetSheetSet` returns the `AcSmSheetSet`; `AddNewSheet` adds a sheet.
- A `.dst` file should only be changed through the Sheet Set objects, with the database locked.
- The published reference pages are for AutoCAD 2015 to 2021. Nothing found is specific to 2026. Check the
  2026 interop assemblies on the PC before writing C# against them.

**Plan:**
1. `acad_list_sheet_set` (read only): database path, sheet set name, subsets, each sheet's number, title, and
   layout name. Live probe first on the owner's PC.
2. `acad_add_sheet` (`confirm` not needed; adds a new sheet and layout): number, title, and template layout. Asks
   before a new `.dst` is created.
3. `acad_remove_sheet` (destructive, so `confirm=true`): removes the sheet from the set; it does not erase the layout
   unless a separate flag says so.

**Open:** one `.dst` per project, or one per discipline? Sheet numbering scheme? Is a sheet template DWG used?

## 2. Title blocks

**Goal:** a real title block on each sheet, with fields filled in from one place (project, sheet number, title,
date, revision), and the same block on every sheet.

**What exists (Verified):**
- `acad_add_title_block` and `acad_build_sheet` draw a title block as plain lines and text on the layout. Nothing is
  a block, so the fields can't be read back or updated from a list.
- Block insert with attributes exists (`acad_insert_block`). Reading and setting attributes exists
  (`acad_get_attributes`, `acad_set_attributes`) but is **Unverified**; `docs/TOOLS.md` says it needs a drawing
  with an attribute block.

**Plan:**
1. Keep the current drawn title block for the guide and quick sheets.
2. Add `acad_insert_title_block` (new): inserts a title block block from `library/` onto a layout's paper space at a
   set point, then fills its attributes from a dictionary (`project`, `sheet_number`, `title`, `date`, `revision`,
   `drawn_by`). Missing attributes are reported, not guessed.
3. Add `acad_update_title_blocks` (new): sets the same fields on every sheet layout that has a title block, and
   lists the sheets it changed. Changes to only one layout need a layout name.

**Open:** the owner's title block DWG (kept local; it must be checked for personal names before it is tracked, as
`CLAUDE.md` requires). The attribute tags it uses. Its size and where it sits on the sheet.

## 3. Smart blocks

**Goal:** blocks that do the repetitive part for the drafter. Possible meanings, which the owner needs to choose:
- **a. Attribute-filled blocks:** a block whose tags (tag, room number, door type) are set by name from a list,
  with a checked list of valid values. Builds on the block attribute tools.
- **b. Auto-numbered blocks:** each insert takes the next number from a counter, such as a window or detail
  marker.
- **c. Dynamic blocks:** stretch, flip or array actions. **Out of scope for now** (`schematic.md` excludes dynamic
  block parameters).

**Plan:** start with (a) and (b) as Python-side rules over the existing insert and attribute tools, so the logic is
unit-tested without AutoCAD:
1. `acad_smart_insert`: name, point, rotation and a dictionary of attribute values, checked against the block's
   allowed values in a small JSON rule file in `library/`.
2. A counter store for (b) in the project folder, so numbers survive a restart.

**Open:** which meaning(s) are wanted, and the list of blocks and their tags.

## Build order

1. Confirm the live attribute tools (`acad_get_attributes`, `acad_set_attributes`) on an attribute block. Nothing
   after this can be verified without them.
2. Sheet set read-only probe (`acad_list_sheet_set`).
3. Title block insert and fill, using the owner's template.
4. Smart block rules (a), then (b).
5. Sheet set add and remove, last, because they change the `.dst` file.

## Verification rules

- Each tool is marked **Unverified** in `docs/TOOLS.md` until a recorded live run shows the result.
- Live runs happen on the owner's PC with AutoCAD open and the bridge running. Test drawings stay in `Test/`.
- Destructive steps (sheet removal, overwriting a `.dst`) take `confirm=true` and ask first.
