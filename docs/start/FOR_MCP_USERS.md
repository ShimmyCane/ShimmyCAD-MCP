# For MCP users

You know MCP servers and how Claude uses tools. AutoCAD is new to you, or you only know it from the drafting floor.
This page shows how the pieces fit, and what to configure.

## How it fits together

```
Claude app  --MCP (stdio)-->  shimmy_acad server (Python)  --loopback socket + token-->  ShimmyBridge.dll (inside AutoCAD)
```

- **The server** (`server/shimmy_acad/`, Python, `mcp` 2.x) exposes the tools over stdio. It checks inputs, applies
  project-folder rules, and sends each call to the plug-in.
- **The plug-in** (`plugin/ShimmyBridge/`, C#, .NET 10) runs inside AutoCAD and uses the AutoCAD .NET API. It listens
  on `127.0.0.1` only and needs a per-run token.
- **The tools** are about 105 functions named `acad_*`. Each returns JSON. Refusals are plain-language errors.

Start points in the code: `server.py` (every tool), `policy.py` (input checks), `bridge_client.py` (the socket),
`review_depth.py` (result checks), `tool_groups.py` (which tools load), `ribbon.py` (the tab-and-panel catalogue).

## Tool groups

Every tool description is sent to the model on each turn. Loading fewer tools saves tokens. Set the groups with an
environment variable:

```
SHIMMY_TOOL_GROUPS=core,draw,edit
```

`core` is always loaded: connection, project, save and open tools. Groups are `draw`, `edit`, `blocks`, `sheets`,
`guide`, `raw`, plus `other` for anything not yet grouped. The default is `all`. Measured on the current build:
about 25,000 tokens of tool descriptions for all tools, about 8,000 to 11,000 for a typical group set (estimates,
characters divided by 4).

`acad_find_tool` searches the ribbon catalogue. It takes a drafter's words or an AutoCAD command name and says whether
each match is loaded. If a match is not loaded, it names the group to add.

## The ribbon catalogue (for models)

`docs/ribbon.json` lists every tool under AutoCAD-style tabs and panels, with its command names and plain-language
words. It is generated from `server/shimmy_acad/ribbon.py`. A model or a person can read it without running the server.
Tests check that every tool appears exactly once.

## Safety settings you should know

- **Confirm flags.** Tools that erase, overwrite, detach, bind or close without saving need `confirm=true`. The model
  must ask the user first.
- **Project folders.** Each chat works in its own folder under a main folder. Drawing changes are limited to it unless
  the user agrees to a specific outside file (`confirm_outside_root`).
- **Raw commands.** `acad_send_command` works only when `SHIMMY_ALLOW_SENDCOMMAND=1` is in the server's environment,
  and each call needs `confirm=true`. It bypasses the folder rules and the other confirm checks, and the tool does not
  report whether AutoCAD finished the command. Leave it off unless you need it.
- **Logs.** `SHIMMY_LOG_LEVEL` defaults to `DEBUG`, which records tool inputs. Set it to `INFO` on a shared machine.

## Result checks

`acad_review_depth` sets how much the server checks each result: `off`, `quick` (default), `standard` or `deep`. A
result that raises a flag gets a `review` field with the flags and a heuristic confidence. The confidence is a count of
passed checks, not a probability that the drawing is right. Treat flags as prompts to look, not as verdicts.

## Config

- Claude Desktop installs the extension from the `.mcpb` (see the README Quick start).
- Claude Code: the script `quick_start.bat` links the server; see the README "Link with Claude".
- Other MCP clients: point them at `python -m shimmy_acad` in the project's `.venv`. Check the client's own limit on
  the number of tools before you load all of them. See [other models](../OTHER_LLMS.md).

## Where to look when a call fails

1. The message names the tool and the step. Look in `server.log` and `bridge.log` (paths in `acad_diagnostics`).
2. Run `acad_ping`, then `acad_status`.
3. The [tool guide](../TOOLS.md) gives each tool's live status. Many tools have run in AutoCAD 2026; not all in 2027.
