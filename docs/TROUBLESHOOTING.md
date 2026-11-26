# Troubleshooting

Back to the [README](../README.md).

## Start here

1. Run `quick_start.bat check` (add `2026` for AutoCAD 2026). It reports what is missing and changes nothing.
2. In AutoCAD, type `SHIMMYSTATUS`.
3. In Claude Code, run `/mcp` and look for `shimmycad-mcp`.
4. Ask Claude to run `acad_diagnostics`. It shows which folders and files are in use.

Logs are in `%LOCALAPPDATA%\ShimmyACAD2027\logs\`: `server.log` (Python server) and `bridge.log` (AutoCAD plugin). They can contain drawing text and file paths, so check them before sharing.

## Setup

| IF | THEN |
|---|---|
| `quick_start.bat` says `acad.exe not found` | For 2026, run `quick_start.bat 2026`. If AutoCAD is installed in a custom folder, edit `ACAD_DIR` in the script and build with `-p:AcadDir="D:\path\to\AutoCAD 2027\"`. |
| It says Python is missing, or `pip` fails building `cryptography` and asks for Rust | Install **64-bit** Python 3.10 or newer, delete `.venv`, and run the script again. |
| It says the .NET SDK is missing, or `dotnet` is not recognized | Run `winget install Microsoft.DotNet.SDK.10`, then open a new window. |
| The build fails with missing `Autodesk` references | The AutoCAD DLLs were not found. Check the AutoCAD install folder and year. |
| The build cannot overwrite `ShimmyBridge.dll` | AutoCAD is holding the file. Close AutoCAD, then build. |
| You moved or copied the project folder | The `.venv` and the Claude registration still point at the old folder, so your edits have no effect. Run `quick_start.bat` and answer `y` when it asks to repoint Claude. If `pip` fails, delete `.venv` and run it again. Also check the Claude Desktop config paths. |
| `acad_export_sheet_pdf`, `acad_make_guide` or the guide builder reports `No module named matplotlib` or `pymupdf` | Run `.venv\Scripts\python.exe -m pip install -e ".[guide]"`. |

## Loading the plugin

| IF | THEN |
|---|---|
| AutoCAD shows a security prompt about loading `ShimmyBridge.dll` | This is AutoCAD's protection for programs outside trusted folders. Allow it if you built the DLL yourself. To stop the prompt, add the build folder to AutoCAD's trusted paths. |
| `SHIMMYSTART` is an unknown command | The plugin is not loaded. Type `NETLOAD`, pick `plugin\ShimmyBridge\bin\Release\net10.0-windows\ShimmyBridge.dll` (`Release-2026` for 2026), then type `SHIMMYSTART`. |
| AutoCAD was already open when you ran `quick_start.bat` | The script will not load the plugin into it. Use `NETLOAD` and `SHIMMYSTART`. |
| `SHIMMYLOAD` or a `start_up` bat file is mentioned somewhere | Both are retired. Use `NETLOAD`, then `SHIMMYSTART`. |
| You changed C# code but AutoCAD behaves as before | AutoCAD cannot reload a DLL. Save your work, then run `tools\reload_cad_2027.bat` or `tools\reload_cad_2026.bat`. `acad_diagnostics` shows the build time of the loaded plugin. **These scripts close that year's AutoCAD.** |
| A reload script says AutoCAD is still open | Answer any save prompt, or close that AutoCAD by hand, then run the script again. |

## Connection

| IF | THEN |
|---|---|
| `claude mcp list` does not show `shimmycad-mcp` | Run `quick_start.bat`, or see [Link with Claude](../README.md#link-with-claude). |
| It is listed but not **Connected** | Check that the registered Python path exists (`claude mcp get shimmycad-mcp`). |
| Claude has no `acad_*` tools | Restart the Claude Code session, or fully quit and reopen Claude Desktop. |
| `AutoCAD bridge is not running` | Load the plugin and type `SHIMMYSTART`. |
| `AutoCAD bridge is not listening` | AutoCAD closed or the bridge stopped. Type `SHIMMYSTART` again. |
| `bridge.json is unreadable` or `Token missing or wrong` (`bad_token`) | Type `SHIMMYSTOP`, then `SHIMMYSTART`. |
| `Plugin protocol ... does not match` | The DLL and server are from different versions. Rebuild and reload the plugin. |
| Two AutoCAD windows or versions are open | They share one connection file, so the last `SHIMMYSTART` wins, and `SHIMMYSTOP` in either can remove it. Keep one bridge running. |
| `AutoCAD did not respond in time` (`timeout`) | Look for an open dialog or a command waiting for input. Close it or press `Esc`. Check the drawing before retrying, because the request may still run after the timeout. |

## While drawing

| IF | THEN |
|---|---|
| `outside_allowed_folders`, or "outside the project folder" | Confirm only if you trust the file. To allow a folder for drawing and output files, set `SHIMMY_ALLOWED_ROOTS` (see [README](../README.md#allowed-folders)). Xref, image and PDF attach ignore that setting and ask for any file outside the project. |
| `Path must be absolute` or `Path must end in .dwg` | Give the full path, including the extension. |
| `no_document` or "No drawing is open" | Open a drawing, or ask Claude to run `acad_new_drawing`. |
| A linetype is rejected | Run `acad_load_linetype` first. |
| `already_exists` on a layer | The layer is already there. Use `acad_set_layer`. |
| `lineweight_hundredths_mm must be an AutoCAD standard value` | Use a standard value such as 13, 25 or 50. |
| Freezing a layer fails | You cannot freeze the current layer. Make another layer current first. |
| "This tool needs this chat's project_id" | Tell Claude where project folders should go and what to call this project. |
| "Nothing was changed": the drawing is outside the project | Ask Claude to save it into the project folder (for an existing drawing, then open that copy), or agree to change it where it is. |
| `acad_save` refuses | If the drawing has no file name yet, use `acad_save_as`. If the file is outside the allowed folders, confirm only if you mean to overwrite it. If it says the plugin is out of date, save in AutoCAD itself and update the plugin. |
| The drawing went to the wrong file | The tools act on the **active** drawing. Check with `acad_status`; switch with `acad_activate_drawing`. |
| The screen looks out of date | Run `acad_regen`, or type `REGEN`. |
| You want to undo a change | There is no undo tool. Use AutoCAD's own `U` command and check what it removed. |
| A hatch does not follow its moved boundary | Run `acad_refresh_hatch`, then check with `acad_entity_extents`. This is a known weak spot. |
| `Raw commands are off` | This is the default. Read [SendCommand](../README.md#sendcommand-off-by-default) before changing it. |

## Layouts and plotting

| IF | THEN |
|---|---|
| `acad_create_layout` rejects a paper size | The error lists the sizes the DWG To PDF plotter has. Pick one of those. |
| A sheet plots in a corner or rotated | Run `acad_layout_info` and `acad_get_page_setup` and compare paper, rotation, plot type and scale. |
| "Center the plot" is greyed out | AutoCAD does this for plotters with no margins, such as DWG To PDF at 30 x 42 in. |
| A viewport shows the wrong area | Run `acad_set_viewport_view` with the viewport's handle. |
| Objects show on screen but do not print | Check whether the layer is no-plot (`acad_set_layer_plot`). |

## MCP Guide builder

| IF | THEN |
|---|---|
| `generate_guide_v4.bat` closes at once when run by a script | It ends with `pause` and needs a console. Run `make_guide_dwg_v4.py` directly. |
| `... already exists ... Labels are never reused` | Pass a new label, or none to get the next one. |
| `the active drawing changed` | Someone switched drawings during the build. Run it again with a new label and leave AutoCAD alone until it finishes. |
| The build stops partway | Read the run note in `%LOCALAPPDATA%\ShimmyACAD2027\runs\`. Checkpoint drawings are in `Test\YYMMDD\scratch\`. |

## Still stuck

Open an issue with: AutoCAD version, what you asked Claude to do, the exact error, and the relevant log lines with private paths and drawing content removed.
