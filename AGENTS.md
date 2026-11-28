# AGENTS.md

Guidance for AI coding agents and models working in this repository. Read this first. For Claude Code, the same rules
are in `CLAUDE.md`; keep the two in step.

## What this repository is

ShimmyCAD MCP: an MCP server that lets an AI model drive a running AutoCAD 2026 or 2027 on Windows. It is a companion
for drafters, not a replacement. Imperial units. No walls, doors or windows.

- `server/shimmy_acad/` Python MCP server (tools, input checks, project folders, result checks)
- `plugin/ShimmyBridge/` C# plug-in that runs inside AutoCAD (.NET 10). Cannot be built on Linux.
- `tests/` unit tests (run without AutoCAD) and live scripts (draw in AutoCAD: never run them on a client drawing)
- `tools/` builders: `quality_check.py`, `build_ribbon.py`, `make_release.py`, `make_site.py`
- `docs/start/` newcomer pages; `docs/TOOLS.md` tool guide; `docs/LIMITS.md` limits; `docs/ribbon.json` tool catalogue

## Commands

```bash
python -m pytest -q                       # unit tests (7 need matplotlib; 3 known failures, see todo.md)
python tools/quality_check.py quick       # no AutoCAD: compile, tests, groups, docs, privacy scan
python tools/build_ribbon.py              # regenerate docs/ribbon.json after changing ribbon.py
python tools/build_ribbon.py --check      # fail if docs/ribbon.json is out of date
```

## Rules you must follow

1. **Never add personal details** to a tracked file: names, initials, e-mail addresses, user or PC names, local folder
   paths, client names, tokens or real drawings. `quality_check.py quick` scans for the common cases.
2. **Destructive tools need `confirm=true`** and the model must ask the user first. Do not add a tool that erases,
   overwrites or detaches without that flag.
3. **Raw AutoCAD commands** (`acad_send_command`) stay off unless the user sets `SHIMMY_ALLOW_SENDCOMMAND=1`. Never
   turn that on yourself.
4. **Bridge listens on 127.0.0.1 only** with a per-run token. Never commit tokens.
5. **Drawing changes stay in the project folder** unless the user agrees to a named outside file.
6. **Do not edit `security/HASH_CHECK.md` or `index.html` by hand.** Scripts write them.
7. **Every tool belongs to a tool group** (`server/shimmy_acad/tool_groups.py`) and has one ribbon entry
   (`server/shimmy_acad/ribbon.py`). Tests fail otherwise.
8. **Keep `docs/TOOLS.md` in step** with the tool count. `quality_check.py` checks it.
9. **Keep `todo.md`'s HIGH PRIORITY to 8 bullets** of under 90 characters; the guide builder reads that section.

## Working style

- Make the change, run the unit tests, run `quality_check.py quick`, then say what you ran and what it showed.
- Say plainly which parts were checked only by unit tests and which need AutoCAD. Most AutoCAD behaviour is unverified
  until a person runs it live.
- Do not claim a feature works in AutoCAD because a unit test passes. The fake plug-in in
  `tests/test_offline_and_review.py` proves the server side only.

## Where to look

- New tool: write the function in `server.py` with the `@tool()` decorator, add it to a group in `tool_groups.py`, add
  its ribbon entry in `ribbon.py`, regenerate `docs/ribbon.json`, add a row in `docs/TOOLS.md`.
- Result checks: `review_depth.py`. Search: `ribbon.py` and `acad_find_tool`.
- Plans not yet built: `docs/REVIEW_MODE.md`, `docs/UPDATES.md`.
