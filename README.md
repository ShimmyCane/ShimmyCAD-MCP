# ShimmyCAD MCP

Drive a running AutoCAD from Claude, in plain words: draw, edit, annotate, manage blocks and xrefs, set up sheets and plot PDFs.

**New here?** Start at [Start here](docs/start/START_HERE.md): pages for AutoCAD users, MCP users, and git newcomers.

**[How-to page](index.html)** · [Releases](Releases.md) · [User guide](docs/USER_GUIDE.md) · [Public skills](skills/Skills.md) · [Security](SECURITY.md) · [MIT license](LICENSE)

**Status:** version 0.2.3, experimental. 103 tools; 329 unit tests pass without AutoCAD. Many tools have run in live AutoCAD and some have not: check the [tool guide](docs/TOOLS.md) before relying on one. Windows only, imperial units.

## Contents
1. [Purpose](#1-purpose)
2. [Quick start](#2-quick-start)
3. [How it works](#3-how-it-works)
4. [Running the MCP Guide](#4-running-the-mcp-guide)
5. [Troubleshooting](#5-troubleshooting)
6. [Tools](#6-tools)
7. [Safety and limits](#7-safety-and-limits)
8. [Schematic](#8-schematic)
9. [Version](#9-version)

## 1. Purpose

ShimmyCAD MCP is a **companion for drafters, not a replacement**. It explores how a drafter can hand the harder and more annoying CAD tasks to an AI model, while the drafter keeps control of the drawing and makes the design decisions.

## 2. Quick start

1. **Use a PC.** Windows only.
2. **Open Claude.** Use the [Claude Desktop](https://claude.ai/download) app, signed in. If you do not have it, install it first.
<!-- release:start -->
3. **Download ShimmyCAD MCP (Stable Release).** [Download version 0.2.3](downloads/ShimmyCAD-MCP-0.2.3.zip).
<!-- release:end -->
4. **Install `ShimmyCAD.mcpb` as an extension.**
   - **Unzip** the download: right-click it and choose **Extract All**. The file is named **`2 ShimmyCAD.mcpb`**.
   - Double-click it and choose **Install**, **or**
   - in Claude Desktop, go to **Settings > Desktop App (lower left corner) > Extensions > Advanced settings > Install Extension**, then pick the file or drag it in. Read the warning.
5. **Open AutoCAD** 2026 or 2027. The full version, not AutoCAD LT.
6. **Install `ShimmyBridge.dll` with `NETLOAD`.** This lets AutoCAD talk to Claude.
   - In AutoCAD, type **`NETLOAD`** and pick the DLL in the unzipped folder: `ShimmyBridge.bundle\Contents\2026\` or `ShimmyBridge.bundle\Contents\2027\`, to match your AutoCAD. Keep the folder where it will stay. The DLL is not signed yet: if AutoCAD warns you, load it only if you got it from this project.
   - Start it: type **`SHIMMYSTART`**.
7. **In Claude, run `/mcp-check`.** Or ask: ***"Can you see ShimmyCAD MCP and AutoCAD via ShimmyBridge?"*** Claude should tell you your AutoCAD version and the open drawing.
8. **In Claude, run `/mcp-guide`.** It draws sample sheets about the tools. Save your work first. It takes a few minutes: do not click in AutoCAD, switch drawings or close it until it finishes. If `/mcp-guide` is not recognised, ask *"Run mcp-guide"*.

**Each time you open AutoCAD,** repeat step 6. To have AutoCAD load the plugin automatically, use the installer inside the zip: see the [user guide](docs/USER_GUIDE.md#install).

> **Not yet tested from start to finish.** Use the `.mcpb`, not **Upload plugin**: this download is not a Claude plugin. If you uploaded an earlier one, remove it first.

**Work on copies:** this changes real drawings. See [Safety and limits](#7-safety-and-limits), [Releases](Releases.md) and the [code signing policy](Releases.md#code-signing-policy).

### Install from source

For developers.

**Install these first:**
- AutoCAD 2027 or 2026 (the full product; AutoCAD LT is not supported)
- [.NET 10 SDK](https://dotnet.microsoft.com/download/dotnet/10.0): `winget install Microsoft.DotNet.SDK.10`
- [Python](https://www.python.org/downloads/windows/) 3.10 or newer, **64-bit**
- [Claude Code](https://code.claude.com/docs/en/overview) or [Claude Desktop](https://claude.ai/download)

**Then:**

1. Download or clone this repository into the folder where it will stay.
2. Double-click **`quick_start.bat`**. For AutoCAD 2026, run `quick_start.bat 2026` from a terminal.

   | The script | When |
   |---|---|
   | Creates `.venv` and installs the server | First run, or if `.venv` points at another folder |
   | Builds `ShimmyBridge.dll` | If it is not built yet |
   | Registers the server with Claude Code | If not registered. It asks before changing an existing registration. |
   | Opens AutoCAD, loads the DLL (`NETLOAD`) and runs `SHIMMYSTART` | Every run, if AutoCAD is closed |

3. If AutoCAD asks about loading the DLL, allow it. Wait for the bridge port message.
4. Open a **test drawing**, or ask Claude for a new one.
5. In Claude, ask: *"Run acad_ping and acad_status."* You should see your AutoCAD version and the active drawing.
6. Try: *"On a new layer called TEST, draw a 10 ft by 8 ft rectangle and dimension one side."*

To see what the script would do without changing anything, run `quick_start.bat check`.

> The first-run path has been tested only in `check` mode on the development PC. It has not yet been run on a clean machine.

### Link with Claude

**Claude Code** (the script does this). By hand, from the project folder in PowerShell:

```powershell
claude mcp add --scope user shimmycad-mcp -- "$PWD\.venv\Scripts\python.exe" -m shimmy_acad
claude mcp list
```

**Claude Desktop** (by hand). Open **Settings > Developer > Edit Config**, add the following, replace `C:\\path\\to\\ShimmyCAD-MCP` with your folder, then fully quit and reopen Claude Desktop:

```json
{
  "mcpServers": {
    "shimmycad-mcp": {
      "command": "C:\\path\\to\\ShimmyCAD-MCP\\.venv\\Scripts\\python.exe",
      "args": ["-m", "shimmy_acad"]
    }
  }
}
```

The server is **ShimmyCAD MCP** (`shimmycad-mcp`) for both AutoCAD years.

### Every session after that
1. Open AutoCAD.
2. Type `NETLOAD` and pick `plugin\ShimmyBridge\bin\Release\net10.0-windows\ShimmyBridge.dll` (`Release-2026` for AutoCAD 2026). Once per AutoCAD session.
3. Type **`SHIMMYSTART`**.

(`quick_start.bat` also does this when AutoCAD is closed.)

### After changing the plugin code
Save your drawings, then run `tools\reload_cad_2027.bat` or `tools\reload_cad_2026.bat`. The script closes that year's AutoCAD, builds for that year, and reopens it with the bridge started. Add `buildonly` to build without touching AutoCAD.

## 3. How it works

```
Claude Code / Claude Desktop
        |  MCP over stdio
        v
Python server (server/shimmy_acad)    input and path checks
        |  JSON over 127.0.0.1, random port and token
        v
ShimmyBridge.dll, inside AutoCAD      AutoCAD .NET API
        |
        v
Your active drawing
```

1. **Claude** reads your request and picks tools. [MCP (Model Context Protocol)](https://modelcontextprotocol.io/) is the standard that lets it call them. See [MCP in Claude Code](https://code.claude.com/docs/en/mcp) or [local servers in Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers).
2. **The Python server** is built on the [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk). It checks input before anything reaches AutoCAD.
3. **The bridge** starts only when `SHIMMYSTART` runs. It writes its port and token to `%LOCALAPPDATA%\ShimmyACAD2027\bridge.json`.
4. **The plugin** is written in C# with the [AutoCAD .NET API](https://help.autodesk.com/view/OARX/2026/ENU/). It queues each request and runs it on AutoCAD's main thread when AutoCAD is idle, so an open dialog or a running command can hold it up.

### AutoCAD commands

| Command | What it does |
|---|---|
| [`NETLOAD`](https://help.autodesk.com/view/ACD/2027/ENU/) | AutoCAD's own command to load a .NET DLL. Search "NETLOAD" in AutoCAD Help. |
| `SHIMMYSTART` | Start the bridge |
| `SHIMMYSTATUS` | Show whether the bridge is running, and its port |
| `SHIMMYSTOP` | Stop the bridge |

### Requirements

| Item | Requirement | Notes |
|---|---|---|
| Operating system | Windows | |
| AutoCAD | 2026 or 2027 | One source, one build per year. The current guide work was live-tested on 2026; the v0.1 live suite ran on 2027. |
| .NET | 10 SDK | To build the plugin |
| Python | 3.10+, 64-bit | |
| Python packages | `mcp` 2.x; `pymupdf` for the guide (included in the download setup). Optional: `pytest`; `matplotlib` for review sheets | See [pyproject.toml](pyproject.toml). PyMuPDF has [its own licence](https://pymupdf.readthedocs.io/en/latest/about.html#license-and-copyright). |
| Claude | Claude Code or Claude Desktop | A Claude account is required |

### Allowed folders
**From Claude (version 0.2.3 on):** each chat works in its own [project folder](#project-folders), and only that folder is allowed. The rest of this part is about download 0.2.2 and earlier, and about Python scripts that call the tools directly.

The install folder is always allowed. To allow more folders without a confirmation, set `SHIMMY_ALLOWED_ROOTS` (separate several with `;`).

- **Claude Desktop:** add `"env": { "SHIMMY_ALLOWED_ROOTS": "C:\\CAD\\Test Drawings" }` to the server entry.
- **Claude Code:** remove the server, then add it again with `-e`:

```powershell
claude mcp remove shimmycad-mcp -s user
claude mcp add --scope user shimmycad-mcp -e "SHIMMY_ALLOWED_ROOTS=C:\CAD\Test Drawings" -- "$PWD\.venv\Scripts\python.exe" -m shimmy_acad
```

### Manual build and tests

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[test,guide]"
dotnet build plugin\ShimmyBridge\ShimmyBridge.csproj -c Release                      # AutoCAD 2027
dotnet build plugin\ShimmyBridge\ShimmyBridge.csproj -c Release -p:AcadYear=2026     # AutoCAD 2026
.venv\Scripts\python.exe -m pytest -q                                                # no AutoCAD needed
```

These need AutoCAD with the bridge running. **They draw in the active drawing**, so open a scratch drawing first:

- `tests\probe.py methods` lists bridge methods; `tests\probe.py call <method> "{json}"` sends one.
- `tests\live_suite_2027.py` runs the older live suite.

### Logs
`%LOCALAPPDATA%\ShimmyACAD2027\logs\` holds `server.log` and `bridge.log`. Server logging is verbose by default; set `SHIMMY_LOG_LEVEL=INFO` to reduce it. `acad_diagnostics` reports all file locations.

## 4. Running the MCP Guide

The **SHIMMYCAD MCP GUIDE** is a set of AutoCAD sheets (42 x 30 in) that the MCP draws about itself: tool samples, status labels and version notes. It is also a broad end-to-end exercise of the tools. Guide development has ended; the builder remains available.

**The easy way:** ask Claude to *Run mcp-guide*. It asks first, builds in the background (a few minutes), and names the PDF. This works with the download too. See the [user guide](docs/USER_GUIDE.md).

The rest of this section runs the same builder by hand from the source.

**Before you run it**
- Install the `guide` extra (the quick start does this).
- Start AutoCAD with the bridge running.
- Save your work, and do not click in AutoCAD or switch drawings during the build. The builder makes its own drawing.

**Run it** from the project folder:

```powershell
.venv\Scripts\python.exe tools\make_guide_dwg_v4.py            # next unused label
.venv\Scripts\python.exe tools\make_guide_dwg_v4.py V3.10      # a specific unused label
```

Or double-click `tools\generate_guide_v4.bat`.

**What you get**

| Output | Location |
|---|---|
| Guide drawing and PDF | `Test\YYMMDD\SHIMMYCAD_MCP_GUIDE_<label>.dwg` and `.pdf` |
| Checkpoint drawings | `Test\YYMMDD\scratch\` |
| Run note (stages, warnings, errors) | `%LOCALAPPDATA%\ShimmyACAD2027\runs\` |

The builder never reuses a label. Cell 045 is filled in on each build: time, AutoCAD version, plugin and server versions, tool count and output file name. To record the AI model or conversation there, set `SHIMMY_AI_MODEL` or `SHIMMY_AI_CONVERSATION` first. Never put personal details in them, because the guide is published.

The published copy is `Template/MCP Guide - Latest.pdf`. The web page shows it in a PDF viewer. After you replace it, check it for personal details.

After a build, check the PDF by eye. The status words on the sheets come from `tools/guide_cells.py` and `tools/guide_review.json`; they are set by review and are not measured by the build. Edit the sheet text in `guide_cells.py`. See the [tools schematic](tools/tools_schematic.md).

The builder has not been tried on a fresh clone, where the `Test` folder does not exist yet.

There is also a [public guide-building skill](skills/Skills.md).

## 5. Troubleshooting

Quick checks: `quick_start.bat check`, then `SHIMMYSTATUS` in AutoCAD, then `/mcp` in Claude Code.

| IF | THEN |
|---|---|
| "AutoCAD bridge is not running" | Load the plugin and type `SHIMMYSTART` |
| "AutoCAD did not respond in time" | Close any open dialog; check the drawing before retrying |
| Claude shows no `acad_*` tools | Check `claude mcp list`, then restart Claude |
| You moved the project folder | Run `quick_start.bat` and let it repoint the setup |

Full guide: **[docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)**

## 6. Tools

| Group | Covers |
|---|---|
| Connection and files | Status, diagnostics, new, open, save, close, switch drawings |
| Layers and properties | Layers, linetypes, no-plot, match properties, transparency |
| Draw | Lines, polylines, circles, arcs, splines, hatch, revision cloud |
| Edit | Move, copy, rotate, scale, mirror, erase, offset, array, trim, extend, break, fillet, chamfer |
| Annotate | Text, MText, find and replace, dimensions, leaders, tables |
| Query and select | Geometry readback, counts, extents, property selection |
| Blocks | Create, insert, redefine, attributes, library import |
| Xrefs and underlays | Attach, reload, detach, bind, images, PDF |
| Sheets and output | Layouts, viewports, paper-space text, page setups, PDF plot |
| Raw command | `acad_send_command`, off by default |

Every tool, its live-test status and the to-dos: **[docs/TOOLS.md](docs/TOOLS.md)**

## 7. Safety and limits

**This software changes real drawings. Work on copies, keep backups, and check every result.** There is no undo tool.

### Protections in the code
- **Local only.** The bridge listens on `127.0.0.1`, on a random port, and requires a new random token each run. It runs only after `SHIMMYSTART`.
- **Input checks.** Many values, such as names, points, colours, lineweights and sizes, are checked before they reach AutoCAD.
- **Folder rules.** Opening, saving to a new path, reading another drawing's blocks, PDF output and attaching files need `confirm_outside_root` outside the allowed folders.
- **Confirm flags.** Required to erase an object, close without saving, erase originals when making a block or revision cloud, redefine a block, bind or detach an xref, start the guide build, and send a raw command.

### Project folders
From version 0.2.3.
- Before a chat's first change or file action, Claude asks where project folders should go (once; it is remembered) and what to call this chat's project. The default is `Project_YYMMDD`; you can use your own naming.
- Files are used inside that project folder. Anything elsewhere needs `confirm_outside_root`.
- A drawing can be changed only when it sits in the project folder: save a new drawing there first. For a drawing from elsewhere, save a copy into the project, then open the copy. Otherwise Claude needs your agreement (`confirm_outside_drawing`).
- Limits: the server is not told when a chat starts. It relies on Claude passing the right `project_id`, and Claude sets the confirm flags itself. Reading the active drawing needs no project. The check happens just before a change, so do not switch drawings while Claude is working.

### What is not protected
- **Claude sets the confirm flags itself.** The tools tell it to ask you first, but the code cannot know that it did. Your real control is Claude's tool permission prompt: **do not auto-approve destructive tools.**
- **Many edits need no confirm flag:** trim, extend, break, fillet, chamfer, move, find and replace (across all layouts by default), layer changes, block attributes and page setups.
- **Saving overwrites without asking inside the allowed folders.** `acad_save`, and `acad_close` with `save=true`, need `confirm_outside_root` only when the drawing's file is outside them.
- **Download 0.2.2 and earlier:** Save can write the active drawing over another drawing, after the plugin has opened or saved a file. Use AutoCAD's own save, or `acad_save_as` with the intended path. Fixed in 0.2.3.
- **"Ask once per file"** is a working rule in [CLAUDE.md](CLAUDE.md) for development in this folder. It is not enforced by the server.
- **The token file** can be read by programs running under your Windows account.
- **Drawing content goes to Claude.** Anything the tools read is sent to the AI service. Check client confidentiality terms first. Treat text inside drawings you did not make as untrusted.
- **Logs** record tool inputs, which can include drawing text and file paths.

### SendCommand (off by default)
`acad_send_command` sends one line to the AutoCAD command line. It is **built but turned off, and has not been live-tested.**

It works only if **you** set `SHIMMY_ALLOW_SENDCOMMAND=1` in the server's environment, in the same way as [allowed folders](#allowed-folders) (include every setting you want to keep). Each call also needs `confirm=true`, a single line of up to 200 characters.

> A raw command **bypasses every folder rule and confirm check above.** It is queued, so the tool does not report whether AutoCAD completed it. Leave it off unless you need it.

### Paper space
Paper space is supported and has been used live: layouts, viewports, view scale, paper-space text and MText, title blocks, page setups and PDF plots.

Limits:
- Most drawing tools add to **model space** only.
- Listing, counting, property selection and extents work on model space. `acad_get_geometry` can also read a layout.
- There are no tools to rename or delete layouts. Plot style editing is not included.

### Other limits
- Windows only; AutoCAD LT is not supported.
- Imperial drawing units are assumed; nothing is converted.
- PDF underlays show the first page only. Images cannot be clipped.
- Associative hatch does not reliably follow a moved boundary.
- Sheet sets, dynamic block parameters, 3D solids, gradient hatch and xref unload are not supported.
- The plugin is not set to load automatically: `NETLOAD` it once in each AutoCAD session.

## 8. Schematic

Scope, design decisions, the repository layout and a breakdown of the files: **[schematic.md](schematic.md)**

## 9. Version

Current package version: **0.2.3**. History: **[CHANGELOG.md](CHANGELOG.md)** · Open work: [todo.md](todo.md)

## License

[MIT](LICENSE). Dependencies keep their own licenses; note that PyMuPDF (used by the guide build; the download fetches it on first run) is offered under AGPL or a commercial license.

---

*AutoCAD is a trademark of Autodesk, Inc. Claude is a trademark of Anthropic. This project is not affiliated with or endorsed by either company.*
