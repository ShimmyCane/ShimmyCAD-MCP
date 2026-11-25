# ShimmyCAD MCP

**Purpose:** An MCP server for driving AutoCAD 2026 and 2027 from Claude: geometry, text, dimensions, hatch, blocks, layouts, xrefs, and image and PDF underlays. Imperial units. No walls, doors or windows. It is a companion for drafters, not a replacement.

**Files:**
- `README.md` — setup and use
- `schematic.md` — scope, architecture, file breakdown
- `todo.md` — open work only
- `CHANGELOG.md` — version log; `docs/HISTORY.md` — detailed build record
- `docs/TOOLS.md`, `docs/TROUBLESHOOTING.md`, `SECURITY.md`
- `index.html` — how-to page, generated: edit the Markdown, then run `tools/make_site.py`
- `Releases.md`, `docs/USER_GUIDE.md` — for users; `packaging/` — files for the download
- `assets/guide/` — guide sheet images
- `security/` — `hash_check.py` and its record `HASH_CHECK.md` (written by the script; never edit by hand)
- `skills/` — public skills for other users (see below)

**Code:** `plugin/ShimmyBridge/` (C#, .NET 10), `server/shimmy_acad/` (Python, `mcp` 2.x), `tests/`.

**How to run:** See `README.md`. First time: `quick_start.bat`. After that: NETLOAD the DLL in AutoCAD, type `SHIMMYSTART`. Use the 64-bit venv in `.venv/`.

## Public `skills/` and private `.claude/skills/`
- `.claude/skills/` holds the skills used when working on this project. **They take priority.** The folder is not in git.
- `skills/` is a published copy for other people to pull into their own `.claude` folder or to reference. It is **subservient** to `.claude/skills/`.
- When working here, do not follow a skill in `skills/` in place of one in `.claude/skills/`. If they disagree, `.claude/skills/` wins.
- Treat `skills/` as public documentation. Change it when the user asks, usually with the "Skills - Update" skill.

## This repository is public
- Never add personal names, initials, email addresses, user or PC names, local folder paths, client names, tokens or real drawings to a tracked file. This includes guide text, PDFs and images.
- `archive/`, `Test/`, `.claude/` and `CLAUDE.local.md` stay out of git.
- Check any new drawing, PDF or image for embedded personal details before it is tracked.

## Rules
- Ask once per file per session. Ask again before touching any file outside this project folder or the agreed test folder.
- Never run raw AutoCAD commands (`SendCommand`) unless the config flag is enabled. Never enable the flag yourself.
- Destructive tools (erase, detach, bind, redefine, close without save) require `confirm=true`. Ask the user first.
- Bridge listens on `127.0.0.1` only and uses a per-run token. Never commit tokens, drawings or client files.
- Keep all deliverables inside this folder.
