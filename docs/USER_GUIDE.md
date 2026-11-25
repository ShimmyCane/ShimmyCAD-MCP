# User guide

For people who use ShimmyCAD MCP. No programming needed. The same text appears in `index.html`, which is built from this file.

Back to the [README](../README.md).

## What you need

- A Windows PC.
- AutoCAD **2026 or 2027**, the full version. AutoCAD LT is not supported.
- **Claude Desktop**, signed in. See [claude.ai/download](https://claude.ai/download).
- An internet connection the first time, so the Claude side can fetch the parts it needs.

You do not need a Claude store, Git or any programming tools.

## Install

Download the zip file from the download section, then:

1. **Unzip it.** Right-click the zip and choose **Extract All**. Do not run files from inside the zip.
2. **Close AutoCAD.** Save your work first.
3. Double-click **`1 Install AutoCAD plugin.bat`**. Windows may warn about a downloaded script. Continue only if you got the file from the official project.
4. Double-click **`2 ShimmyCAD.mcpb`**. Claude Desktop opens an install window. Review it and choose **Install**. If double-clicking does nothing, open Claude Desktop, go to **Settings > Extensions > Advanced settings > Install Extension**, and pick the file.
5. Optional: in that window, choose a **drawing folder** that holds test copies or working copies.
6. **Open AutoCAD.** If it warns that the plugin is not signed, load it only if you got the download from the official project.
7. In AutoCAD, type **`SHIMMYSTART`**.

You install once. After that, each session is: open AutoCAD, type `SHIMMYSTART`, and talk to Claude.

> This installer is new. It has not yet been tried from start to finish on a clean PC, inside Claude Desktop or with AutoCAD's automatic loading.

## Test it

### First: run mcp-guide

The best first test. Claude uses the tools to draw seven sample sheets about themselves, and saves them as a drawing and a PDF.

1. Save your work in AutoCAD. Check that you have typed `SHIMMYSTART`.
2. In Claude, ask: ***Run mcp-guide.*** (In Claude Desktop you can also pick **mcp-guide** from the **+** menu, under ShimmyCAD MCP.)
3. Claude asks before it starts. Say yes.
4. **Come back after a quick coffee break.** The build takes a few minutes. Until it finishes, do not click in AutoCAD, switch drawings or close it.
5. When you are back, ask: *Is the MCP guide done?*
6. Open the PDF that Claude names, and compare it with the sample below.

The files are saved in a folder named `ShimmyCAD MCP Guide`, in your drawing folder if you chose one, otherwise in **Documents**. Inside it, look in the folder named with today's date.

The build opens new drawings of its own and leaves your existing drawings as they are. A finished build does not prove that every sample is right, so look at the sheets.

### Then: more tests

Use a **new, empty drawing**. Type each request to Claude, and look at AutoCAD after each one.

| Step | Ask Claude | You should see |
|---|---|---|
| 1 | *Run acad_ping and acad_status.* | Your AutoCAD version and the name of the open drawing. Nothing changes. |
| 2 | *Start a new blank drawing.* | A new drawing opens. |
| 3 | *Create a layer called TEST in colour 3.* | A green layer named TEST in the layer list. |
| 4 | *On layer TEST, draw a 10 ft by 8 ft rectangle with its lower left corner at 0,0.* | A rectangle 120 by 96 inches. Type `ZOOM`, then `E`, if you cannot see it. |
| 5 | *Draw a line along the bottom edge and dimension it, 12 inches below.* | A red dimension reading 10 ft or 120, in your drawing's units. |
| 6 | *List everything in model space.* | The objects Claude drew, matching what you see. |
| 7 | *Erase the dimension.* | Claude asks you first. Say yes, and the dimension disappears. |

If a step fails, go to **Problems**. When you finish, close the test drawing yourself.

## Everyday use

### Start and stop

| Command in AutoCAD | What it does |
|---|---|
| `SHIMMYSTART` | Lets Claude connect. Needed once each time you open AutoCAD. |
| `SHIMMYSTATUS` | Shows whether it is running. |
| `SHIMMYSTOP` | Disconnects Claude. |

### How to ask
- Say **what, where, how big and which layer**: *"On layer A-ANNO-TEXT, add 3/32 inch text reading VERIFY IN FIELD at 24,36."*
- Units are your drawing's units. In an imperial drawing, 10 ft is 120 inches.
- Tools act on the **active drawing**. Ask *"Which drawing are you working in?"* before a change.
- For a larger job, ask Claude to *describe the plan first*, then approve it.
- Afterwards ask *"List what you changed"*, and check it in the drawing.

### Examples
- *"List the layers and tell me which are frozen or locked."*
- *"Find every 'OF X' in the sheet text and change it to 'OF 5'. Show me the count first."*
- *"Create a 24x36 layout with a viewport at 1/4 inch = 1 foot."*
- *"Plot layout A101 to a new PDF in my drawing folder."*
- *"Make these three lines match the properties of this one."*

### Stay in control
- Work on copies and keep backups. **There is no undo tool.** AutoCAD's own `U` command may help.
- When Claude Desktop asks for permission to use a tool, read it. Do not always allow tools that erase, save, close, bind, detach or redefine.
- Raw AutoCAD commands are off. This download has no setting to turn them on.
- Review sheet export (`acad_export_sheet_pdf`) and `acad_make_guide` need an extra part that this download does not include. `mcp-guide` and normal PDF plotting (`acad_plot_pdf`) work without it.

## Install problems

| IF | THEN |
|---|---|
| Double-clicking the `.mcpb` file does nothing | Update Claude Desktop, then install it from **Settings > Extensions > Advanced settings > Install Extension**. |
| The extension installs but Claude has no `acad_` tools | Quit Claude Desktop completely and reopen it. The first start needs the internet and can take a few minutes. Then check the extension's status and logs in Claude Desktop's settings. |
| The extension reports that `uv` or Python is missing | Install [uv](https://docs.astral.sh/uv/getting-started/installation/), restart the PC, then try again. |
| `SHIMMYSTART` is an unknown command | Run the plugin installer again with AutoCAD closed. In AutoCAD, check that the `APPAUTOLOAD` variable is not 0, then restart AutoCAD. You can also type `NETLOAD` and pick `ShimmyBridge.dll` in the unzipped `ShimmyBridge.bundle\Contents` folder, in the folder for your AutoCAD year. |
| The installer says AutoCAD is open, but you closed it | Wait a few seconds. If it still says so, end `acad.exe` in Task Manager after making sure nothing is unsaved. |
| You want to remove it | Run `Uninstall AutoCAD plugin.bat`, then remove ShimmyCAD in Claude Desktop under **Settings > Extensions**. |
| You want to update | Download the new zip and repeat the install steps. |
| `mcp-guide` is not in the **+** menu | Just ask *Run mcp-guide*. If Claude has no such tool, install the newest download and restart Claude Desktop. |
| The `mcp-guide` build fails | Ask Claude for the last lines of the build log. Leave AutoCAD alone during a build: switching drawings stops it. Ask before trying again. |
| The `mcp-guide` build seems stuck | Look in AutoCAD for an open dialog. Ask Claude for the guide status. |
| Claude says a file is outside the allowed folders | Confirm only if you trust that file. To stop being asked for your test or working copies, choose them as the drawing folder in the extension's settings in Claude Desktop. |
