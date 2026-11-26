---
name: shimmycad-connect
description: "Check that the ShimmyCAD MCP can reach AutoCAD, and fix the connection. Use at the start of an AutoCAD session, or when acad_* tools fail or are missing."
---

# ShimmyCAD: connect

1. Call `acad_ping`, then `acad_status`.
2. If both work, tell the user the AutoCAD version, the active drawing's name and how many drawings are open. Ask whether that is the drawing to work in. Do not draw yet.

## If it fails

| IF | THEN ask the user to |
|---|---|
| There are no `acad_*` tools | Check that ShimmyCAD is connected, then restart Claude. From source: `shimmycad-mcp` in `claude mcp list`. Downloaded version: check the extension in Claude Desktop's settings. |
| "AutoCAD bridge is not running" or "not listening" | Open AutoCAD and type `SHIMMYSTART`. |
| `SHIMMYSTART` is an unknown command | The plugin is not loaded. With the downloaded version, run its plugin installer with AutoCAD closed. From source, type `NETLOAD` and pick `ShimmyBridge.dll`. Then type `SHIMMYSTART`. |
| "Token missing or wrong" | Type `SHIMMYSTOP`, then `SHIMMYSTART`. |
| "did not respond in time" | Close any open dialog or press Esc. Then check the drawing before retrying, because the request may still have run. |
| Anything else | Call `acad_diagnostics` and report the error. |

## Rules
- Do not run build, reload or start scripts without asking. Reload scripts close AutoCAD.
- Do not show tokens or the contents of `bridge.json`.
- Diagnostics and logs contain local paths and drawing text. Do not paste them anywhere public.
