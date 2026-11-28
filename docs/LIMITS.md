# Limits

What ShimmyCAD MCP does not do, does not do yet, or has not been checked to do. Read this before you rely on a
workflow. It is kept up to date with each release; if something here is wrong, say so in an issue.

Status words follow [the tool guide](TOOLS.md): **Live** means a call succeeded in a running AutoCAD; **Partial**
means it ran but part of its result is unchecked; **Unverified** means it is built and has no recorded live run.

## Scope (by design)

- **Not a designer.** It carries out drawing steps; the drafter makes the design decisions.
- **No walls, doors or windows.** Out of scope.
- **Imperial drawing units.** Nothing is converted; a metric drawing needs its own care.
- **No 3D solids, no dynamic block parameters, no sheet sets, no gradient hatch.**

## Platform

- **Windows only.** AutoCAD **2026 or 2027, full product.** AutoCAD LT is not supported.
- **Other CAD products are untested.** Only AutoCAD is tested.
- **The plug-in is not loaded automatically.** Run `NETLOAD` once per AutoCAD session, then `SHIMMYSTART`. The
  installer in the zip can set up automatic loading; see the [user guide](USER_GUIDE.md#install).
- **Two AutoCAD windows share one connection file.** Stopping the bridge in one can delete it for the other.
- **Not signed yet.** `ShimmyBridge.dll` is not code-signed, so AutoCAD or Windows may warn about it.

## Results

- **Not every tool has run live.** About 81 of the 103 tools in the [tool guide](TOOLS.md) are marked Live. The rest
  are Partial or Unverified. Two tools added since the guide was written are Unverified.
- **Live checks are on AutoCAD 2026.** 2027 has had fewer runs.
- **Associative hatch does not reliably follow a moved boundary.** Run `acad_refresh_hatch` after you move one.
- **PDF underlays show the first page only,** and images cannot be clipped.
- **Plot output** uses AutoCAD's own DWG To PDF plotter. Check the page setup before a client plot.

## Safety boundaries

- **Confirm flags.** Erase, detach, bind, redefine and close-without-save need `confirm=true`. The model must ask first;
  the server cannot tell whether the user agreed.
- **Project folders.** Drawing changes are limited to the chat's project folder. An outside file needs
  `confirm_outside_root=true`, and only after the user agrees to that file.
- **Raw commands are off** unless `SHIMMY_ALLOW_SENDCOMMAND=1` is set. A raw command bypasses the folder and confirm
  checks, and the tool does not report whether AutoCAD finished it.
- **Logs record tool inputs** at the default `DEBUG` level. Use `SHIMMY_LOG_LEVEL=INFO` on a shared machine.
- **No undo tool.** The server cannot undo a change. Save a copy first, and use AutoCAD's own undo for recent work.
- **Result checks are heuristic.** The `review` field flags things to look at. It is not a verification and does not
  block anything.

## Not built yet

- **Review mode** (tracked changes, accept and reject): designed in `docs/REVIEW_MODE.md`, not built.
- **Update check** (tell the user a newer stable release exists): designed in `docs/UPDATES.md`, not built.
- **MCP Diagnostic** (a full sweep of every tool on a scratch drawing): planned.
- **Table editing** tools: only adding a table is supported.

## Testing limits

- Unit tests run without AutoCAD. Seven tests need the optional `matplotlib` package and fail without it. Three tests for
  the outside-folder save rule currently fail. See `todo.md`.
- Offline tests use a fake plug-in. They show the server side works; they do not show what AutoCAD draws. See
  [Testing without AutoCAD](TESTING_OFFLINE.md).
