# For AutoCAD users

You know AutoCAD. You may never have used an AI tool like this, or the Model Context Protocol (MCP). This page
explains what it is, what it will and will not do, and what a session looks like.

## What it does

Claude asks AutoCAD to do drawing steps for you: draw lines and polylines, add text and dimensions, place blocks,
attach xrefs and images, set up layouts and viewports, and plot a sheet to PDF. You describe the result in words, and
Claude checks what it did.

It is good at the repetitive part of drafting: many similar sheets, text fixes across a drawing, a revision cloud
around what changed, sheet outlines and title blocks, a first pass at a sheet from a list.

## What it does not do

- It does not design. You decide the layout, the dimensions and the details.
- It does not draw walls, doors or windows. Those are out of scope.
- It does not run on a Mac or on AutoCAD LT. It needs Windows and the full AutoCAD 2026 or 2027.
- It cannot undo a change it did not record. Keep copies, and save before a big job.

Read [Limits](../LIMITS.md) for the full list.

## What you need

- A Windows PC with AutoCAD 2026 or 2027 (the full product).
- Claude Desktop, signed in.
- The ShimmyCAD MCP download from the [Releases page](../../Releases.md).

Follow the eight steps in the [README Quick start](../../README.md#2-quick-start). They take about 20 minutes the
first time. Step 6 loads the plug-in into AutoCAD with `NETLOAD`, then `SHIMMYSTART` starts the connection. Do it
again each time you open AutoCAD.

## A first session

1. Open AutoCAD and a **copy** of a drawing, or a new drawing. Save it in the project folder Claude asks for.
2. In Claude, run `/mcp-check`. Claude should report the AutoCAD version and the open drawing.
3. Ask for something small: *"Draw a 10 by 6 inch rectangle on a layer called NOTES, then tell me its handle."*
4. Look in AutoCAD. Ask for a check: *"Count the lines on NOTES."*
5. Run `/mcp-guide` when you want to see every tool in action. Save first. It takes a few minutes; do not click in
   AutoCAD until it finishes.

## Things to know

- **Work on copies** until you trust a workflow.
- Claude asks before it erases, overwrites or saves outside the project folder. If it does not ask, say so.
- Claude works on the **active** drawing. If you have several open, tell it which one.
- Units are inches for imperial drawings. Claude does not convert units.
- If Claude says a tool is not loaded, the server was started with only some tool groups. Ask your IT person or see
  [For MCP users](FOR_MCP_USERS.md#tool-groups).

## When something goes wrong

- Claude cannot reach AutoCAD: AutoCAD is closed, or `SHIMMYSTART` was not run. Run it, then `/mcp-check`.
- A drawing looks wrong after a call: ask Claude what it changed (the drawing handles are in its reply), and undo
  in AutoCAD if the change is recent. Use your saved copy for anything bigger.
- Anything else: the [troubleshooting guide](../TROUBLESHOOTING.md) lists the common fixes.
