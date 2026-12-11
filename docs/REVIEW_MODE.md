# Review mode (design, not built yet)

Status: the Python side is built and tested against a simulated drawing: rules (`review.py`), executor (`review_runner.py`), five tools (`acad_review_mode`, `acad_review_round`, `acad_review_status`, `acad_review_accept`, `acad_review_reject`) and tests (`tests/test_review.py`, `tests/test_review_runner.py`, `tests/sim_drawing.py`). Nothing has run in AutoCAD. Moves, copies, layer changes and attribute edits are tracked as of 2026-12-05 (also offline only: `tests/test_review_moves.py`). Not tracked yet: edits made inside other tools (fillet, trim, dimension text). The plug-in's `delete_layer` is an untested stub (`docs/STUBS.md`), so until it is tested: accept still erases the entities, then asks you to delete the empty layers by hand (the reply lists them in `ask_user`). Back to the [tool guide](TOOLS.md).

## What it does

A toggle that makes the AI's work visible in the drawing, and lets a drafter accept or reject it, the way track changes works in a word processor.

| Tool (planned) | What it does |
|---|---|
| `acad_review_mode(on)` | Turns tracking on or off. Each toggle first saves a branch file: `<drawing>_BRANCH-review-on-<yyyymmdd-hhmm>.dwg` (or `-off-`). The branch files are never deleted by the tools. |
| `acad_review_accept(rounds?)` | Accepts open rounds (all by default). Needs `confirm=true`: it erases what was deleted. |
| `acad_review_reject(rounds?)` | Undoes the newest open rounds, newest first, from the change log. Needs `confirm=true`. |
| `acad_review_cloud(handles or box)` | Draws a rev cloud around the given entities or a rectangle, on the current cloud layer. Sized to the sheet scale. |
| `acad_review_status()` | Shows review mode, the open rounds, their layers and item counts. Read-only. |

## Layers and rounds

- Deletes go to `MCP-DELETE-<yyyy-mm-dd>-<n>`. The round number `n` counts up through the drawing.
- New work is marked with a rev cloud on `MCP-NEW-REV-CLOUD-<n>`. `n` counts up through the drawing.
- A new tracked command freezes the older open rounds' layers, so the newest change is the one on screen.
- Accept erases the deleted entities, removes the rev clouds, and deletes the review layers.
- Reject moves deleted entities back to the layer they came from, erases added entities, undoes moves and edits, and removes the clouds and layers.

**Names.** Deletes use `MCP-DELETE` (confirmed 2026-12-03). Clouds use `MCP-NEW-REV-CLOUD` as in the design notes. Both are constants in `review.py`.

## The change log

A JSON file beside the drawing: `<drawing>.review-log.json`. It holds whether review mode is on, and every round: when it started, its layers, each entity's handle, what kind of change it was, and its original layer. Rounds are kept after accept or reject (status `accepted` or `rejected`), so the file grows with use. Schema version 1. Reject works only from the change log, so the log must not be edited by hand.

## How a delete is tracked

A delete does not erase. The entity moves to the round's delete layer, keeping its handle, and the old layer is logged. Its geometry stays in the drawing, frozen once the next round starts. Accept erases it; reject moves it back.

**Blocks and erases in the plugin.** The plugin calls `Erase()` in several places: the transform tool, block creation with erase originals, rev cloud conversion with erase source, block redefinition, and others. Review mode needs one helper that every one of these calls, so that a tracked erase becomes a move. Each erase site must be found by search, not by memory. Blocks and xrefs need a separate test: a block insert is tracked as an add, and its definition is not changed.

## Moves and edits (2026-12-05)

These are recorded with the call that undoes them, so reject can put them back.

| Change | Tool | Reject does |
|---|---|---|
| Move | `acad_transform` op=move | moves it back by the same distance |
| Rotate | `acad_transform` op=rotate | rotates it back about the same point |
| Scale | `acad_transform` op=scale | scales by the inverse factor |
| Mirror | `acad_transform` op=mirror | mirrors again about the same line |
| Copy | `acad_transform` op=copy | erases the copy (it counts as an add) |
| Layer change | `acad_change_layer` | puts it back on its old layer |
| Attribute text | `acad_set_attributes` | puts the old text back (constant attributes are left alone) |
| Find and replace text | `acad_change_text` | puts each item's old text back (first 200 items; the reply says if more changed) |

A moved or edited entity gets a rev cloud in its round, like an add. Accept keeps the change and removes the cloud. Undo runs newest first within a round. The change log can only ask for these few calls; anything else found in a hand-edited log is skipped and reported.

## What is not tracked

- Fillet, trim, extend, break, chamfer, dimension text changes, block redefine, and erases done inside other tools. Reject will not restore these. Turning review mode on says so.
- A move of an entity that is later erased by another tool: the undo is skipped if the entity is gone.

## Plugin work (C#, needs AutoCAD to test)

1. A central erase helper used at every `Erase()` call site; in review mode it moves to the delete layer.
2. Layer operations: `delete_layer` (purge is not enough; the layer must be empty, and the active layer cannot be deleted or frozen), `freeze_layer` and `thaw_layer`. `set_layer` already sets `frozen`, but the current layer cannot be frozen, so the plugin must first make `0` current.
3. A rev cloud around a rectangle. `ConvertToRevisionCloud` already draws a cloud from a closed polyline; a rectangle goes through the same code, with the arc length scaled to the sheet.
4. The change log is written by the server (Python), not by AutoCAD. The plugin reports the handles it changed in each reply.

## Relation to the MCP Diagnostic

The diagnostic runs each tool on a scratch drawing and reports the failures. It needs a new drawing, so it takes `confirm=true`. The existing `tests/probe_cases.json` (17 cases) is the start of it. Review mode is one of the things it must cover, with its accept and reject paths.

## Open questions

1. Layer names: `MCP-DELETE` is settled. Is `MCP-NEW-REV-CLOUD` right, or should it be `AI-NEW-REV-CLOUD` or `MCP-NEW-REV-CLOUD`?
2. Round numbers: count through the whole drawing (as written), or restart each day?
3. Rev cloud size: fixed in inches on the sheet, or a fraction of the sheet's scale? A small rectangle gets a small cloud either way.
4. Should the branch files be kept on accept or reject? (Proposed: keep them all, as you asked.)
5. Should a reject that finds an entity missing stop, or carry on and report? (Proposed: carry on, and report it.)
