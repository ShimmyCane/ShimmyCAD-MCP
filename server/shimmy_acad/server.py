"""ShimmyCAD MCP server (stdio).

Tools: connection, files, layers, lines, polylines, queries (v0.1); layouts, viewports, markups, geometry,
PDF output and diagnostics (added 2026-11-23).

Module map: server.py (tools, this file) -> policy.py (input checks) -> bridge_client.py (talks to AutoCAD)
-> ShimmyBridge.dll inside AutoCAD. sheet.py renders the PDF. log.py sets up the log file.

Units: drawing units. Imperial drawings use inches. Tools never convert units.
Logs: %LOCALAPPDATA%\\ShimmyACAD2027\\logs\\server.log and bridge.log (the plugin's log).
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import json
import logging
import ntpath
import sys
import time
from datetime import date as date_type
from pathlib import Path
from typing import Any, Callable, TypeVar, cast

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

from . import dst, review, review_runner, sheet_profiles, sheetset, sheetset_paths, __version__, log as shimmy_log, policy, projects, review_depth, ribbon, tool_groups
from .bridge_client import BridgeClient, BridgeError, BridgeUnavailable, default_info_path

log = logging.getLogger("shimmy_acad.server")

INSTRUCTIONS = """Project folders. Each chat works inside its own project folder.
Before the first action in a chat that changes a drawing or uses a file:
1. Call acad_project_status.
2. If no main folder is set, ask the user where project folders should go, then call acad_set_projects_folder with
   confirm=true. It is remembered.
3. Ask the user what to call this chat's project. Offer the default name; they may use their own convention. To
   continue an earlier project, call acad_start_project with its name and resume=true.
4. Pass the project_id from acad_start_project to every tool that has that parameter. Never use another chat's ID.
Drawings may be changed only when they sit in the project folder. A new drawing: save it there first with
acad_save_as. A drawing from elsewhere: after the user agrees, open it (confirm_outside_root=true), save a copy into
the project with acad_save_as, close it without saving, and open the copy.
Use confirm_outside_root or confirm_outside_drawing only after the user agrees to that exact file."""

mcp = MCPServer("shimmycad-mcp", instructions=INSTRUCTIONS)
_bridge = BridgeClient()
F = TypeVar("F", bound=Callable[..., Any])


def registered_tool_names() -> set[str]:
    """Names of every tool the server exposes (used by tests)."""
    return {tool.name for tool in asyncio.run(mcp.list_tools())}


# Every registered tool and its docstring, for the MCP Guide.
TOOL_DOCS: dict[str, str] = {}


def _traced(func: F) -> F:
    """Logs every tool call: arguments, timing, and failures with a traceback for unexpected errors."""

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        started = time.perf_counter()
        log.debug("tool %s args=%s", func.__name__, kwargs or args)
        try:
            result = func(*args, **kwargs)
        except (BridgeError, BridgeUnavailable, policy.PolicyError, RuntimeError, ValueError) as exc:
            # Expected failures (bad input, AutoCAD said no). One line, no traceback.
            log.warning("tool %s refused after %.0f ms: %s",
                        func.__name__, (time.perf_counter() - started) * 1000, exc)
            raise
        except Exception as exc:
            log.error("tool %s crashed after %.0f ms: %s", func.__name__,
                      (time.perf_counter() - started) * 1000, exc, exc_info=True)
            raise RuntimeError(f"Unexpected error in {func.__module__}.{func.__name__}: {exc}. "
                               f"See {shimmy_log.log_path()}") from exc
        if isinstance(result, dict) and review_runner.is_tracking():
            extra = review_runner.maybe_track_add(_call, func.__name__, result, kwargs)
            if extra:
                result = {**result, **extra}
        if isinstance(result, dict):
            verdict = review_depth.assess(func.__name__, result, review_depth.current_depth())
            if verdict:
                result = {**result, "review": verdict}
        log.debug("tool %s ok in %.0f ms", func.__name__, (time.perf_counter() - started) * 1000)
        return result

    return wrapper  # type: ignore[return-value]


def _explained(func: F) -> F:
    """mcp 2.x hides the text of any exception except ToolError: the client would see only "Error executing tool".
    Expected failures carry the instruction Claude needs (ask the user, run SHIMMYSTART), so they are passed on.
    Unexpected errors arrive here as RuntimeError from _traced, naming the log file.
    """

    @functools.wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        try:
            return func(*args, **kwargs)
        except (BridgeError, BridgeUnavailable, policy.PolicyError, RuntimeError, ValueError) as exc:
            raise ToolError(str(exc)) from exc

    return wrapper  # type: ignore[return-value]


# Tools that need no project: they change no drawing and use no file the caller names.
NO_PROJECT_NEEDED = frozenset({
    "acad_ping", "acad_status", "acad_diagnostics", "acad_list_open_drawings", "acad_list_layers",
    "acad_list_layouts", "acad_layout_info", "acad_get_page_setup", "acad_count_entities", "acad_list_entities",
    "acad_get_extents", "acad_get_geometry", "acad_entity_extents", "acad_list_blocks", "acad_list_library",
    "acad_list_images", "acad_get_attributes", "acad_quick_select", "acad_select_by_properties", "acad_deselect",
    "acad_query_properties", "acad_mcp_guide_status", "acad_project_status", "acad_set_projects_folder",
    "acad_start_project", "acad_rename_project", "acad_review_depth", "acad_find_tool", "acad_review_status",
})
# Tools that need a project but not an active drawing inside it: they make, open, switch or save drawings (with their
# own folder checks), or do not touch the active drawing.
NEEDS_PROJECT_ONLY = frozenset({
    "acad_new_drawing", "acad_open", "acad_activate_drawing", "acad_save", "acad_save_as", "acad_close",
    "acad_list_file_blocks", "acad_build_mcp_guide", "acad_make_guide",
})
# Every other tool, including any added later, may change the active drawing, which must then be in the project.


def _drawing_outside(folder: Path) -> str | None:
    """Why the active drawing may not be changed from this project, or None if it may."""
    status = _call("get_status")
    active = status.get("active_document") or ""
    if "save_target" in status:
        target = status["save_target"]
    else:  # an older plugin: trust only a drawing's own file
        own = status.get("active_path") or ""
        target = own if ntpath.basename(own).lower() == ntpath.basename(active).lower() else None
    if policy.is_absolute_path(active) and not policy.is_inside(Path(active), folder):
        # AutoCAD's own Save would write that file, even after a copy was saved into the project.
        return f"The active drawing is the file '{active}', outside this chat's project folder '{folder}'."
    if not target or not policy.is_inside(Path(target), folder):
        return f"The active drawing '{active}' is not saved in this chat's project folder '{folder}'."
    return None


def _in_project(func: F) -> F:
    """What an MCP client calls: the tool, limited to the calling chat's project folder."""
    name = func.__name__
    if name in NO_PROJECT_NEEDED:
        return func
    edits_drawing = name not in NEEDS_PROJECT_ONLY

    @functools.wraps(func)
    def wrapper(*args: Any, project_id: str = "", **kwargs: Any) -> Any:
        confirmed = kwargs.pop("confirm_outside_drawing", False)
        folder = projects.folder_for(project_id)
        token = policy.set_chat_project(folder)
        try:
            if edits_drawing and confirmed is not True:
                reason = _drawing_outside(folder)
                if reason:
                    raise policy.PolicyError(
                        "outside_project",
                        f"Nothing was changed. {reason} Save it there with acad_save_as (for a drawing from elsewhere, "
                        "then close it and open the copy), or ask the user, then retry with confirm_outside_drawing=true.")
            return func(*args, **kwargs)
        finally:
            policy.reset_chat_project(token)

    signature = inspect.signature(func, eval_str=True)
    extra = [inspect.Parameter("project_id", inspect.Parameter.KEYWORD_ONLY, default="", annotation=str)]
    if edits_drawing:
        extra.append(inspect.Parameter("confirm_outside_drawing", inspect.Parameter.KEYWORD_ONLY, default=False,
                                       annotation=bool))
    wrapper.__signature__ = signature.replace(parameters=[*signature.parameters.values(), *extra])  # type: ignore[attr-defined]
    wrapper.__annotations__ = {**{p.name: p.annotation for p in wrapper.__signature__.parameters.values()},  # type: ignore[attr-defined]
                               "return": signature.return_annotation}
    note = "\n\nproject_id: this chat's ID from acad_start_project."
    if edits_drawing:
        note += (" The active drawing must be in the project folder; confirm_outside_drawing=true only after the user "
                 "agrees to change a drawing outside it.")
    wrapper.__doc__ = (func.__doc__ or "").rstrip() + note
    return wrapper  # type: ignore[return-value]


def tool() -> Callable[[F], F]:
    """Registers a tool with the MCP server, wrapped in tracing. Calls from an MCP client are also held to the chat's
    project folder. Direct Python callers (tests, the guide builder) are not, and get the original exceptions."""

    def decorator(func: F) -> F:
        TOOL_DOCS[func.__name__] = func.__doc__ or ""
        traced = _traced(func)
        if tool_groups.enabled(func.__name__):  # tools in groups the user did not load are not offered to Claude
            mcp.tool()(_explained(_in_project(traced)))
        return traced

    return decorator


def _call(method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """Call the plugin and turn failures into messages Claude can act on, with module and step."""
    try:
        return _bridge.call(method, params)
    except BridgeUnavailable as exc:
        raise RuntimeError(str(exc)) from exc
    except BridgeError as exc:
        raise RuntimeError(f"AutoCAD error [{exc.code}] in {exc.where()}: {exc.message}") from exc


def _drop_none(d: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in d.items() if v is not None}


# ---------- Connection and diagnostics ----------

@tool()
def acad_review_depth(depth: str | None = None) -> dict[str, Any]:
    """Set or show how carefully results are checked: off, quick (the default), standard or deep. Saved for next
    time. Does not touch AutoCAD. Without a value, shows the current depth and the choices."""
    if depth is None:
        return {"depth": review_depth.current_depth(), "choices": list(review_depth.DEPTHS)}
    try:
        saved = review_depth.set_depth(depth.strip().lower())
    except ValueError as exc:
        raise RuntimeError(str(exc)) from exc
    return {"depth": saved, "saved_to": str(review_depth.settings_file()),
            "note": "An environment variable, if set, overrides the saved depth."}


@tool()
def acad_find_tool(query: str, limit: int = 8) -> dict[str, Any]:
    """Find the tool for a job. Give a drafter's words ('round a corner', 'revision cloud') or an AutoCAD command
    name ('FILLET', 'PLINE'). Returns the best matches with their ribbon tab and panel, and whether each is loaded in
    this server (SHIMMY_TOOL_GROUPS). Does not touch AutoCAD."""
    if not query or not query.strip():
        raise RuntimeError("Say what you want to do, for example 'round a corner' or 'FILLET'.")
    matches = ribbon.find(query, TOOL_DOCS, max(1, min(int(limit), 25)))
    for m in matches:
        m["group"] = tool_groups.group_of(m["tool"])
        m["loaded"] = tool_groups.enabled(m["tool"])
    missing = sorted({m["group"] for m in matches if not m["loaded"]})
    out: dict[str, Any] = {"query": query, "matches": matches}
    if not matches:
        out["note"] = "Nothing matched. Try the AutoCAD command name, or a shorter phrase."
    elif missing:
        out["note"] = ("Some matches are not loaded. To load them, set SHIMMY_TOOL_GROUPS to include: "
                       + ", ".join(missing) + " (with core).")
    return out


@tool()
def acad_ping() -> dict[str, Any]:
    """Check that AutoCAD and the ShimmyBridge plugin respond."""
    return _call("ping")


@tool()
def acad_status() -> dict[str, Any]:
    """AutoCAD version, number of open drawings, active drawing name and path."""
    return _call("get_status")


@tool()
def acad_diagnostics(log_lines: int = 60) -> dict[str, Any]:
    """Where everything is: server and plugin files, log files, connection file, module map, versions,
    and the tail of the plugin log. Use this first when something fails.
    """
    server_side = {
        "server_version": __version__,
        "python": sys.version.split()[0],
        "server_log_file": str(shimmy_log.log_path()),
        "connection_file": str(default_info_path()),
        "connection_file_exists": default_info_path().is_file(),
        "project_folder": str(policy.project_root()),
        "allowed_roots": [str(r) for r in policy.allowed_roots()],
        "modules": {
            "server.py": "MCP tools (this file)",
            "policy.py": "input checks and file-path rules",
            "bridge_client.py": "talks to the plugin over 127.0.0.1",
            "sheet.py": "PDF and PNG renderer for drawing geometry",
            "log.py": "logging setup",
        },
    }
    try:
        plugin_side = _call("diagnose", {"log_lines": max(0, min(log_lines, 500))})
    except RuntimeError as exc:
        plugin_side = {"error": str(exc), "hint": "Open AutoCAD, NETLOAD ShimmyBridge.dll, type SHIMMYSTART."}
    return {"server": server_side, "plugin": plugin_side}


# ---------- Project folders (one per chat) ----------

@tool()
def acad_project_status() -> dict[str, Any]:
    """Call this before a chat's first change or file action. Reports the remembered main project folder, the default
    name for a new project, and the names of existing projects. Changes nothing.
    """
    return projects.status()


@tool()
def acad_set_projects_folder(path: str, confirm: bool = False) -> dict[str, Any]:
    """Set the main folder that project folders go in. It is remembered. Ask the user for the path first: confirm=true
    means the user chose this exact folder. The folder may be new if the folder holding it exists.
    """
    if not confirm:
        raise RuntimeError("Ask the user where project folders should go, then retry with that path and confirm=true.")
    return {"main_folder": str(projects.set_main_folder(path))}


@tool()
def acad_start_project(name: str | None = None, resume: bool = False) -> dict[str, Any]:
    """Make this chat's project folder inside the main folder, and return its project_id. Ask the user for a name
    first and offer the default (Project_YYMMDD); any naming convention that makes a valid folder name is fine.
    Leave name empty for the default; a second one the same day becomes Project_YYMMDD_02. To continue an earlier
    project, when the user asks to, give its name with resume=true.
    """
    return projects.start(name, resume)


@tool()
def acad_rename_project(project_id: str, new_name: str, confirm: bool = False) -> dict[str, Any]:
    """Rename this chat's project folder to the user's own convention. Ask first, then pass confirm=true. Close any
    drawing from the project before renaming. The project_id stays the same; file paths change.
    """
    if not confirm:
        raise RuntimeError("Renaming changes the paths of every file in the project. Ask the user, then retry with confirm=true.")
    open_files: list[str] = []
    try:
        open_files = [d.get("file") or d.get("name") or "" for d in _call("list_open_drawings").get("documents", [])]
    except RuntimeError as exc:
        log.info("rename: AutoCAD not connected (%s)", exc)
    return projects.rename(project_id, new_name, open_files)


# ---------- Files ----------

@tool()
def acad_open(path: str, confirm_outside_root: bool = False) -> dict[str, Any]:
    """Open a .dwg file. Absolute path required.

    If the file is outside the allowed folders, ask the user first, then pass confirm_outside_root=true.
    """
    checked = policy.check_dwg_path(path, must_exist=True, confirm_outside_root=confirm_outside_root)
    return _call("open_drawing", {"path": str(checked)})


def _check_save_target(confirm_outside_root: bool) -> None:
    """Apply the folder rules to the file that Save would overwrite, before the plugin writes it."""
    status = _call("get_status")
    if "save_target" in status:
        target = status["save_target"]
    else:
        # An older plugin keeps one save path for all drawings, and could write this drawing over another one.
        shared = status.get("last_save_as_path")
        own = status.get("active_path")
        active = status.get("active_document") or ""
        if shared and ntpath.basename(shared).lower() != ntpath.basename(active).lower():
            raise RuntimeError(
                f"Not saved. The loaded AutoCAD plugin is out of date and would write the active drawing '{active}' "
                f"over '{shared}'. Use acad_save_as with the intended path, or save in AutoCAD itself. Update "
                "ShimmyBridge.dll to fix this."
            )
        target = shared or own
    if not target or not target.lower().endswith(".dwg"):
        return  # no .dwg path yet: the plugin refuses and says to use save_as
    try:
        policy.check_dwg_path(target, must_exist=False, confirm_outside_root=confirm_outside_root)
    except policy.PolicyError as exc:
        if exc.code != "outside_allowed_folders":
            raise
        raise policy.PolicyError(exc.code, f"Save would overwrite '{target}'. {exc.message}") from exc


@tool()
def acad_save(confirm_outside_root: bool = False) -> dict[str, Any]:
    """Save the active drawing over its own file (or the path of its last acad_save_as).
    Refuses if the drawing has no .dwg path yet (use acad_save_as).

    If that file is outside the allowed folders, ask the user first, then pass confirm_outside_root=true.
    """
    _check_save_target(confirm_outside_root)
    return _call("save_drawing")


@tool()
def acad_save_as(path: str, confirm_outside_root: bool = False) -> dict[str, Any]:
    """Save the active drawing to a new .dwg path. Absolute path required.

    If the path is outside the allowed folders, ask the user first, then pass confirm_outside_root=true.
    """
    checked = policy.check_dwg_path(path, must_exist=False, confirm_outside_root=confirm_outside_root)
    return _call("save_as", {"path": str(checked)})


@tool()
def acad_close(save: bool = False, confirm: bool = False, confirm_outside_root: bool = False) -> dict[str, Any]:
    """Close the active drawing. Closing without saving discards changes, so it needs confirm=true.

    Ask the user before passing confirm=true. With save=true, a file outside the allowed folders also needs
    confirm_outside_root=true; ask the user first.
    """
    if not save and not confirm:
        raise RuntimeError(
            "Closing without saving discards changes. Ask the user, then retry with confirm=true "
            "(or save=true)."
        )
    if save:
        _check_save_target(confirm_outside_root)
    return _call("close_drawing", {"save": save})


def _checked_dst(path: str, confirm_outside_root: bool) -> Path:
    if not isinstance(path, str) or Path(path).suffix.lower() != ".dst":
        raise policy.PolicyError("bad_request", "That is not a .dst file.")
    if not policy.is_absolute_path(path):
        raise policy.PolicyError("bad_request", "Give the full path to the .dst file.")
    resolved = Path(path) if path.startswith("\\\\") else Path(path).resolve()
    if not policy.is_allowed(resolved) and not confirm_outside_root:
        raise RuntimeError("The sheet set is outside the project folder. Ask the user, then retry with "
                           "confirm_outside_root=true.")
    return resolved


def _read_sheetset(dst_path: Path) -> dict[str, Any]:
    return _call("sheetset_list", {"path": str(dst_path)})


@tool()
def acad_sheetset_probe() -> dict[str, Any]:
    """Check whether AutoCAD's Sheet Set Manager is available through COM on this PC, and which of its classes are
    registered. Changes nothing. Run this first on a new PC."""
    return _call("sheetset_probe")


@tool()
def acad_sheetset_list(path: str, profile: str | None = None, confirm_outside_root: bool = False) -> dict[str, Any]:
    """Read a sheet set (.dst) through AutoCAD's Sheet Set Manager: its sheets (number, title, name, revision, drawing
    file), subsets, the folder where new sheets are created, the template layout, and how the drawing files sit in
    folders. Checks for duplicate numbers, missing titles and missing files. Read only. profile names a company
    numbering profile to record these sheets in (see acad_sheet_profile). A file outside the project folder needs
    confirm_outside_root=true; ask the user first."""
    resolved = _checked_dst(path, confirm_outside_root)
    data = _read_sheetset(resolved)
    rows = data.get("rows", [])
    out: dict[str, Any] = {
        "name": data.get("name"), "description": data.get("description"),
        "sheet_count": len(sheetset.sheets_only(rows)),
        "rows": rows,
        "problems": sheetset.validate(rows),
        "new_sheet_location": data.get("new_sheet_location"),
        "template": {"file": data.get("template_file"), "layout": data.get("template_layout")},
        "folders": sheetset_paths.analyse(str(resolved), data.get("new_sheet_location"), rows),
        "notes": data.get("notes", []),
    }
    if profile:
        try:
            prof = sheet_profiles.observe(sheet_profiles.load(profile), sheetset.sheets_only(rows), resolved.name)
            out["profile_saved"] = str(sheet_profiles.save(prof))
        except ValueError as exc:
            raise RuntimeError(str(exc)) from exc
    return out


@tool()
def acad_sheetset_add_sheet(
    path: str,
    number: str,
    title: str,
    name: str | None = None,
    description: str = "",
    subset: str | None = None,
    template_file: str | None = None,
    template_layout: str | None = None,
    new_sheet_dir: str | None = None,
    title_block_xref: str | None = None,
    xref_point: list[float] | None = None,
    confirm_outside_root: bool = False,
) -> dict[str, Any]:
    """Add a sheet to a sheet set through AutoCAD's Sheet Set Manager. In AutoCAD this creates a new drawing file for
    the sheet, from the sheet set's template layout. number and title are required; name defaults to 'number title'
    (it becomes the file name). subset puts it in a named subset. template_file (a .dwt or .dwg) and template_layout
    set the template layout for new sheets (it stays set for later sheets); new_sheet_dir sets the folder for new
    sheets. title_block_xref attaches a title block drawing to the new sheet as an xref, at xref_point (default 0,0).
    A dated backup of the .dst is made first. Reports the new drawing's path and whether the file exists. Unverified:
    try it on a copy of a sheet set."""
    resolved = _checked_dst(path, confirm_outside_root)
    rows = _read_sheetset(resolved).get("rows", [])
    try:
        chosen = sheetset.validate_new_sheet(rows, number, title, name)
    except ValueError as exc:
        raise RuntimeError(str(exc)) from exc
    params: dict[str, Any] = {"path": str(resolved), "number": number.strip(), "title": title.strip(), "name": chosen,
                              "description": description}
    if subset:
        params["subset"] = subset
    if new_sheet_dir:
        params["new_sheet_dir"] = new_sheet_dir
    if template_file or template_layout:
        if not (template_file and template_layout):
            raise RuntimeError("Give both template_file and template_layout, or neither.")
        if Path(template_file).suffix.lower() not in (".dwt", ".dwg"):
            raise RuntimeError("template_file must be a .dwt or .dwg file.")
        params["template_file"], params["template_layout"] = template_file, template_layout
    result = _call("sheetset_add_sheet", params)
    if title_block_xref:
        result["title_block"] = _attach_title_block(result, title_block_xref, xref_point, confirm_outside_root)
    return result


def _attach_title_block(added: dict[str, Any], xref: str, point: list[float] | None, outside: bool) -> dict[str, Any]:
    """Open the new sheet's drawing, attach the title block as an xref, save. Reported, never raised: the sheet
    already exists, so a failure here must not hide that."""
    file = added.get("file")
    if not file or added.get("file_exists") is not True:
        return {"done": False, "why": "The sheet's drawing file was not found, so the title block was not attached."}
    try:
        acad_open(file, confirm_outside_root=outside)
        attached = acad_attach_xref(xref, point or [0.0, 0.0], confirm_outside_root=outside)
        saved = _call("save_drawing")
        return {"done": True, "xref": attached.get("handle"), "saved": bool(saved)}
    except Exception as exc:  # noqa: BLE001  (reported to the caller)
        return {"done": False, "why": str(exc)}


@tool()
def acad_sheetset_renumber(path: str, changes: list[dict[str, Any]], confirm_outside_root: bool = False) -> dict[str, Any]:
    """Re-number or re-name sheets in a sheet set, through AutoCAD's Sheet Set Manager. changes is a list like
    [{"match": {"number": "A-101"}, "set": {"number": "A-1.1", "title": "Level 1 Plan"}}]. match uses number or name;
    set can hold number, title, name, description, revision, revision_date. Checked first: a missing sheet or a
    number clash stops everything before anything changes (swapping two numbers in one request is fine). One
    commit for all changes, and a dated backup of the .dst first. The drawing files are not renamed."""
    resolved = _checked_dst(path, confirm_outside_root)
    rows = _read_sheetset(resolved).get("rows", [])
    try:
        plan = sheetset.plan_changes(rows, changes)
    except ValueError as exc:
        raise RuntimeError(str(exc)) from exc
    sent = [{"match": {"name": p["name"]} if p["name"] else {"number": p["number"]}, "set": p["set"]} for p in plan]
    return {**_call("sheetset_renumber", {"path": str(resolved), "changes": sent}), "checked_changes": len(plan)}


@tool()
def acad_sheetset_table(path: str, point: list[float], col_width: float = 2.0, text_height: float = 0.125,
                        layer: str | None = None, table_style: str | None = None, sort: bool = False,
                        confirm_outside_root: bool = False) -> dict[str, Any]:
    """Draw a sheet set's index as a normal AutoCAD table at point (top-left): sheet, title, revision, date. Uses the
    drawing's current table style, or table_style (see acad_list_table_styles). Sheet set order is kept unless
    sort=true. Reads the sheet set through the Sheet Set Manager; check its problems first."""
    resolved = _checked_dst(path, confirm_outside_root)
    rows = _read_sheetset(resolved).get("rows", [])
    values = sheetset.table_values(rows, sort=sort)
    table = acad_add_table(point, len(values), 4, values, col_width=col_width, text_height=text_height,
                           layer=layer, table_style=table_style)
    return {**table, "sheets": len(values) - 1, "problems": sheetset.validate(rows)}


@tool()
def acad_sheet_profile(name: str, company: str | None = None,
                       meanings: dict[str, str] | None = None) -> dict[str, Any]:
    """Show, or update, a company's sheet numbering profile: the number formats seen and what each range holds
    (for example A-5xx). It fills in when acad_sheetset_list is given this profile name. meanings records what a range
    means, like {"A-5xx": "details"}. Profiles live on this PC, not in the repository."""
    try:
        prof = sheet_profiles.load(name)
        changed = False
        if company is not None:
            prof["company"] = company.strip()[:80]
            changed = True
        for key, meaning in (meanings or {}).items():
            sheet_profiles.set_meaning(prof, key, meaning)
            changed = True
        saved = str(sheet_profiles.save(prof)) if changed else None
    except ValueError as exc:
        raise RuntimeError(str(exc)) from exc
    return {**sheet_profiles.summary(prof), "saved_to": saved, "file": str(sheet_profiles.path_for(name))}


@tool()
def acad_dst_inspect(path: str, confirm_outside_root: bool = False) -> dict[str, Any]:
    """Look at a .dst file's format, size and hash without AutoCAD. Read only; the file is never changed. To read or
    change the sheets, use the acad_sheetset_* tools: Autodesk says a .dst must only be changed through the Sheet Set
    Manager."""
    resolved = _checked_dst(path, confirm_outside_root)
    try:
        return dst.inspect(resolved)
    except OSError as exc:
        raise RuntimeError(f"Could not read {resolved.name}: {exc}") from exc


# ---------- Review mode ----------

NOT_TRACKED = ("Tracked: adds, deletes, copies, moves (move, rotate, scale, mirror), layer changes, attribute text and "
               "find-and-replace text. "
               "NOT tracked yet, so reject will not restore them: fillet, trim, extend, break, chamfer, dimension "
               "text, block redefine, and erases done inside other tools.")


def _review_session() -> "review_runner.Session":
    session = review_runner._ACTIVE
    if session is None:
        raise RuntimeError("Review mode is not on. Turn it on with acad_review_mode(on=true).")
    return session


@tool()
def acad_review_mode(on: bool, confirm_outside_root: bool = False) -> dict[str, Any]:
    """Turn review mode on or off for the active drawing. The drawing must already be saved as a .dwg.

    On: saves a branch copy (<name>_BRANCH-review-on-<date-time>.dwg) so nothing is lost, then tracks every delete
    (moved to a MCP-DELETE layer instead of erased) and every add (marked with a rev cloud on a MCP-NEW-REV-CLOUD
    layer when the round closes). Off: closes the open round and saves a branch copy; changes stay pending until
    acad_review_accept or acad_review_reject. See docs/REVIEW_MODE.md. Moves and edits are not tracked yet.
    """
    status = _call("get_status")
    path = status.get("active_path") or ""
    if not path.lower().endswith(".dwg"):
        raise RuntimeError("Save the drawing as a .dwg first (acad_save_as), so the change log has a place to sit.")
    drawing = Path(path)
    now = datetime_now()
    session = review_runner._ACTIVE
    if session is None or str(session.drawing) != path:
        log = review.ChangeLog.load(review.log_path_for(drawing))
        log.drawing = drawing.name
        session = review_runner.Session(_call, drawing, log)
    if bool(on) == session.log.review_on:
        return {"review_on": session.log.review_on, "note": "Already " + ("on." if on else "off.")}
    closed = session.close_round() if not on else []
    branch = drawing.with_name(review.branch_name(drawing.stem, "on" if on else "off", now) + ".dwg")
    _check_save_target(confirm_outside_root)
    _call("save_drawing")
    _call("save_as", {"path": str(branch)})  # the branch file is a snapshot of this moment
    _call("save_as", {"path": str(drawing)})  # and the work carries on in the original file
    session.log.set_review(bool(on))
    session.save()
    review_runner.set_active(session if on else None)
    return {"review_on": bool(on), "not_tracked_yet": NOT_TRACKED, "branch_file": str(branch), "change_log": str(session.log_path),
            "clouds_drawn": closed, "pending_rounds": [r.number for r in session.log.open_rounds()]}


@tool()
def acad_review_round(label: str = "") -> dict[str, Any]:
    """Start a new review round for the next request. Closes the previous round (drawing its rev clouds) and freezes
    its review layers. Call it before each new request while review mode is on; label says what was asked, briefly."""
    session = _review_session()
    previous = session.log.current_round()
    round_ = session.begin_round(label)
    return {"round": round_.number, "label": round_.label,
            "previous_round": previous.number if previous else None}


@tool()
def acad_review_status() -> dict[str, Any]:
    """Show review mode: on or off, the open rounds, and the change log file. Does not change the drawing."""
    session = review_runner._ACTIVE
    if session is None:
        return {"review_on": False}
    return session.status()


def _manual_layers(report: dict[str, Any]) -> dict[str, Any]:
    """AutoCAD cannot delete a layer through this server yet, so the user does it. Say which, in plain words."""
    left = report.get("layers_left") or []
    if left:
        report["ask_user"] = ("Please delete these now-empty layers in AutoCAD (Layer Properties, select, delete, or "
                              "PURGE > Layers): " + ", ".join(left) + ". This server cannot delete layers yet.")
    return report


@tool()
def acad_review_accept(rounds: list[int] | None = None, confirm: bool = False) -> dict[str, Any]:
    """Accept review changes: deleted entities are erased for good; rev clouds and review layers are removed.
    All open rounds, or the ones listed. Destructive: ask the user, then pass confirm=true."""
    if not confirm:
        raise RuntimeError("Accepting erases the deleted entities for good. Ask the user, then retry with confirm=true.")
    return _manual_layers(_review_session().accept(rounds))


@tool()
def acad_review_reject(rounds: list[int] | None = None, confirm: bool = False) -> dict[str, Any]:
    """Reject review changes: deleted entities go back to their layers, added entities and clouds are erased.
    Newest rounds first; only the newest open rounds can be rejected. Ask the user, then pass confirm=true."""
    if not confirm:
        raise RuntimeError("Rejecting erases the added work. Ask the user, then retry with confirm=true.")
    return _manual_layers(_review_session().reject(rounds))


def datetime_now():
    from datetime import datetime
    return datetime.now()


# ---------- Layers ----------

def _layer_props(
    color_index: int | None,
    linetype: str | None,
    lineweight_hundredths_mm: int | None,
    on: bool | None,
    frozen: bool | None,
    locked: bool | None,
) -> dict[str, Any]:
    return _drop_none({
        "color_index": policy.validate_color_index(color_index, allow_zero=False),
        "linetype": linetype if linetype is None or linetype.strip() else None,
        "lineweight_hundredths_mm": policy.validate_lineweight(lineweight_hundredths_mm),
        "on": on,
        "frozen": frozen,
        "locked": locked,
    })


@tool()
def acad_create_layer(
    name: str,
    color_index: int | None = None,
    linetype: str | None = None,
    lineweight_hundredths_mm: int | None = None,
    on: bool | None = None,
    frozen: bool | None = None,
    locked: bool | None = None,
) -> dict[str, Any]:
    """Create a layer. color_index is an AutoCAD colour (1 red, 2 yellow, 3 green, 5 blue, 7 white/black).
    lineweight_hundredths_mm uses AutoCAD standard values (e.g. 25 = 0.25 mm). Linetype must already be loaded.
    """
    params = {"name": policy.validate_layer_name(name)}
    params.update(_layer_props(color_index, linetype, lineweight_hundredths_mm, on, frozen, locked))
    return _call("create_layer", params)


@tool()
def acad_set_layer(
    name: str,
    color_index: int | None = None,
    linetype: str | None = None,
    lineweight_hundredths_mm: int | None = None,
    on: bool | None = None,
    frozen: bool | None = None,
    locked: bool | None = None,
    make_current: bool | None = None,
) -> dict[str, Any]:
    """Change properties of an existing layer. Only the fields you pass are changed.

    Freezing the current layer fails in AutoCAD. Make another layer current first.
    """
    params = {"name": policy.validate_layer_name(name)}
    params.update(_layer_props(color_index, linetype, lineweight_hundredths_mm, on, frozen, locked))
    if make_current is not None:
        params["make_current"] = bool(make_current)
    return _call("set_layer", params)


@tool()
def acad_list_layers() -> dict[str, Any]:
    """List all layers with colour, linetype, lineweight and on/frozen/locked state."""
    return _call("list_layers")


# ---------- Geometry ----------

@tool()
def acad_add_line(
    start: list[float],
    end: list[float],
    layer: str | None = None,
    color_index: int | None = None,
) -> dict[str, Any]:
    """Add a line in model space. start and end are [x, y] or [x, y, z] in drawing units (inches).
    Returns the new entity's handle, which markups and dimensions use.
    """
    params = _drop_none({
        "start": policy.validate_point(start, "start"),
        "end": policy.validate_point(end, "end"),
        "layer": policy.validate_layer_name(layer) if layer is not None else None,
        "color_index": policy.validate_color_index(color_index, allow_zero=True),
    })
    return _call("add_line", params)


@tool()
def acad_add_polyline(
    vertices: list[list[float]],
    closed: bool = False,
    layer: str | None = None,
    color_index: int | None = None,
    width_in: float | None = None,
) -> dict[str, Any]:
    """Add a 2D polyline. vertices: [[x, y], ...] or [[x, y, bulge], ...]. A bulge other than 0 makes an arc
    to the next vertex (bulge = tan(angle/4)). closed=true joins the last vertex to the first.
    width_in: constant width along the whole polyline (0 to 100 in). Omit for a hairline.
    """
    params = _drop_none({
        "vertices": policy.validate_vertices(vertices),
        "closed": bool(closed),
        "layer": policy.validate_layer_name(layer) if layer is not None else None,
        "color_index": policy.validate_color_index(color_index, allow_zero=True),
        "width_in": policy.validate_number(width_in, "width_in", 0, 100) if width_in is not None else None,
    })
    return _call("add_polyline", params)


@tool()
def acad_add_spline(
    points: list[list[float]],
    layer: str | None = None,
    color_index: int | None = None,
) -> dict[str, Any]:
    """Add a smooth spline through fit points: points = [[x, y], ...] (3 to 10000). The curve passes through each point."""
    pts = policy.validate_vertices([[p[0], p[1]] for p in points]) if isinstance(points, list) else None
    if pts is None or len(pts) < 3:
        raise policy.PolicyError("bad_request", "A spline needs at least 3 fit points.")
    params = _drop_none({
        "points": [[p[0], p[1]] for p in pts],
        "layer": policy.validate_layer_name(layer) if layer is not None else None,
        "color_index": policy.validate_color_index(color_index, allow_zero=True),
    })
    return _call("add_spline", params)


@tool()
def acad_load_linetype(name: str) -> dict[str, Any]:
    """Load a linetype from acad.lin into the drawing (for example DASHED, CENTER, HIDDEN). Needed before a layer uses it."""
    return _call("load_linetype", {"name": policy.validate_layer_name(name)})


@tool()
def acad_get_geometry(space: str = "model", limit: int = 5000) -> dict[str, Any]:
    """Everything drawn in a space, with coordinates: lines, polylines (with bulges), circles, arcs, text,
    dimensions (with AutoCAD's measurement) and viewports. space is 'model' or a layout name.
    Use this to check results or to build a PDF.
    """
    if not isinstance(space, str) or not space.strip():
        raise policy.PolicyError("bad_request", "space must be 'model' or a layout name.")
    lim = policy.validate_limit(limit)
    return _call("get_geometry", {"space": space.strip(), "limit": lim})


# ---------- Layouts and viewports ----------

@tool()
def acad_list_layouts() -> dict[str, Any]:
    """List layouts (paper space tabs) and the current one."""
    return _call("list_layouts")


@tool()
def acad_create_layout(
    name: str,
    paper: str = "24x36",
    width_in: float | None = None,
    height_in: float | None = None,
    landscape: bool = True,
    make_current: bool = True,
) -> dict[str, Any]:
    """Create a layout with a paper size, set to the DWG To PDF plotter.

    paper: 24x36, 30x42, letter, tabloid, or custom (then give width_in and height_in).
    Sizes must exist in the PDF plotter. If one does not, the error lists what is available.
    """
    layout_name = policy.validate_layer_name(name)
    paper = policy.validate_paper(paper)
    custom = policy.validate_paper_size(width_in, height_in)
    if paper == "custom" and custom is None:
        raise policy.PolicyError("bad_request", "paper='custom' needs width_in and height_in.")
    params = _drop_none({
        "name": layout_name,
        "paper": paper,
        "width_in": custom[0] if custom else None,
        "height_in": custom[1] if custom else None,
        "landscape": bool(landscape),
        "make_current": bool(make_current),
    })
    return _call("create_layout", params)


@tool()
def acad_set_current_layout(name: str) -> dict[str, Any]:
    """Switch AutoCAD to a layout (paper space tab) by name."""
    return _call("set_current_layout", {"name": policy.validate_layer_name(name)})


@tool()
def acad_add_viewport(
    layout: str,
    center_in: list[float],
    width_in: float,
    height_in: float,
    scale_factor: float,
    model_center: list[float],
) -> dict[str, Any]:
    """Add a viewport to a layout. center_in and width/height are paper inches on the sheet.
    scale_factor = drawing units per paper inch (48 = 1/4 in = 1 ft). model_center = the drawing point to show.
    """
    params = {
        "layout": policy.validate_layer_name(layout),
        "center_in": policy.validate_point(center_in, "center_in"),
        "width_in": policy.validate_length(width_in, "width_in"),
        "height_in": policy.validate_length(height_in, "height_in"),
        "scale_factor": policy.validate_scale_factor(scale_factor),
        "model_center": policy.validate_point(model_center, "model_center"),
    }
    return _call("add_viewport", params)


# ---------- Markups ----------

@tool()
def acad_add_markup(
    kind: str,
    target_handle: str | None = None,
    offset_in: float | None = None,
    point: list[float] | None = None,
    start: list[float] | None = None,
    end: list[float] | None = None,
    text: str | None = None,
    height_in: float | None = None,
    layer: str | None = None,
    color_index: int | None = None,
) -> dict[str, Any]:
    """Mark up the drawing. Markups default to red (colour 1).

    kind='dimension': measure a LINE by its handle (target_handle). AutoCAD measures it; offset_in moves the
        dimension line away from the line (default 1 in).
    kind='label': text at point.
    kind='leader': arrow from start (tip, on the linework) to end (text at end), with text.
    height_in: text height in inches (default 0.25).
    """
    k = policy.validate_markup_kind(kind)
    params: dict[str, Any] = {"kind": k}
    if color_index is not None:
        params["color_index"] = policy.validate_color_index(color_index, allow_zero=False)
    if layer is not None:
        params["layer"] = policy.validate_layer_name(layer)
    if height_in is not None:
        params["height_in"] = policy.validate_height(height_in)

    if k == "dimension":
        if target_handle is None:
            raise policy.PolicyError("bad_request", "A dimension needs target_handle (from acad_add_line).")
        params["target_handle"] = policy.validate_handle(target_handle)
        if offset_in is not None:
            params["offset_in"] = policy.validate_offset(offset_in)
    elif k == "label":
        if point is None or text is None:
            raise policy.PolicyError("bad_request", "A label needs point and text.")
        params["point"] = policy.validate_point(point, "point")
        params["text"] = policy.validate_markup_text(text)
    else:  # leader
        if start is None or end is None or text is None:
            raise policy.PolicyError("bad_request", "A leader needs start, end and text.")
        params["start"] = policy.validate_point(start, "start")
        params["end"] = policy.validate_point(end, "end")
        params["text"] = policy.validate_markup_text(text)
    return _call("add_markup", params)


@tool()
def acad_set_transparency(handle: str, percent: float) -> dict[str, Any]:
    """Set an object's transparency: 0 = solid, 90 = very faint. Works on any entity (lines, polylines, hatches, images).
    Not verified live yet.
    """
    return _call("set_transparency", {
        "handle": policy.validate_handle(handle),
        "percent": policy.validate_number(percent, "percent", 0, 90),
    })


@tool()
def acad_convert_revision_cloud(
    handle: str,
    arc_length_in: float = 0.8,
    bulge: float = 0.5,
    erase_source: bool = False,
    confirm: bool = False,
) -> dict[str, Any]:
    """Turn a closed polyline into a revision cloud: scalloped arcs that bow OUTWARD. Draw the rectangle (or any
    closed shape) first with acad_add_polyline, closed=true. Works on any closed polyline, so any shape can become a cloud.

    arc_length_in: length of each bump (0.05 to 20 in). bulge: depth of each bump (0.05 to 1; 0.5 default, 1 = half-circles).
    The source polyline is kept unless erase_source=true, which removes it and needs confirm=true (ask the user first).
    """
    if erase_source and not confirm:
        raise RuntimeError("Erasing the source polyline removes it from the drawing. Ask the user, then retry with confirm=true.")
    return _call("convert_revision_cloud", {
        "handle": policy.validate_handle(handle),
        "arc_length_in": policy.validate_number(arc_length_in, "arc_length_in", 0.05, 20),
        "bulge": policy.validate_number(bulge, "bulge", 0.05, 1.0),
        "erase_source": bool(erase_source),
    })


# ---------- Queries ----------

@tool()
def acad_list_entities(
    entity_type: str | None = None,
    layer: str | None = None,
    limit: int = 200,
) -> dict[str, Any]:
    """List entities in model space. entity_type: line, polyline, circle, arc, text, mtext, insert, hatch, dimension."""
    params = _drop_none({
        "type": policy.validate_entity_type(entity_type),
        "layer": layer,
        "limit": policy.validate_limit(limit),
    })
    return _call("list_entities", params)


@tool()
def acad_count_entities(entity_type: str | None = None, layer: str | None = None) -> dict[str, Any]:
    """Count entities in model space, optionally by type and layer."""
    params = _drop_none({"type": policy.validate_entity_type(entity_type), "layer": layer})
    return _call("count_entities", params)


@tool()
def acad_get_extents() -> dict[str, Any]:
    """Bounding box of everything in model space (min and max points)."""
    return _call("get_extents")


# ---------- Edit, blocks, hatch (todo v0.3, v0.4, v0.5) ----------

@tool()
def acad_transform(
    handle: str,
    op: str,
    dx: float | None = None,
    dy: float | None = None,
    dz: float | None = None,
    base: list[float] | None = None,
    angle_deg: float | None = None,
    factor: float | None = None,
    p1: list[float] | None = None,
    p2: list[float] | None = None,
    confirm: bool = False,
) -> dict[str, Any]:
    """Move, copy, rotate, scale, mirror or erase one entity, by its handle.

    move / copy: dx, dy (dz optional). rotate: base and angle_deg. scale: base and factor.
    mirror: p1 and p2 define the mirror line. erase: needs confirm=true; ask the user first.
    """
    h = policy.validate_handle(handle)
    o = policy.validate_transform_op(op)
    params: dict[str, Any] = {"handle": h, "op": o}
    if o in ("move", "copy"):
        params["dx"] = policy.validate_number(dx if dx is not None else 0.0, "dx", -1e6, 1e6)
        params["dy"] = policy.validate_number(dy if dy is not None else 0.0, "dy", -1e6, 1e6)
        if dz is not None:
            params["dz"] = policy.validate_number(dz, "dz", -1e6, 1e6)
    elif o == "rotate":
        if base is None or angle_deg is None:
            raise policy.PolicyError("bad_request", "rotate needs base and angle_deg.")
        params["base"] = policy.validate_point(base, "base")
        params["angle_deg"] = policy.validate_number(angle_deg, "angle_deg", -360000, 360000)
    elif o == "scale":
        if base is None or factor is None:
            raise policy.PolicyError("bad_request", "scale needs base and factor.")
        params["base"] = policy.validate_point(base, "base")
        params["factor"] = policy.validate_number(factor, "factor", 1e-6, 1e6)
    elif o == "mirror":
        if p1 is None or p2 is None:
            raise policy.PolicyError("bad_request", "mirror needs p1 and p2 on the mirror line.")
        params["p1"] = policy.validate_point(p1, "p1")
        params["p2"] = policy.validate_point(p2, "p2")
    elif o == "erase":
        if not confirm:
            raise RuntimeError("Erasing removes the entity from the drawing. Ask the user, then retry with confirm=true.")
        tracked = review_runner.maybe_track_delete(_call, h)
        if tracked is not None:
            return tracked
    result = _call("transform_entity", params)
    if o != "erase" and review_runner.is_tracking():
        result = {**result, **review_runner.track_transform(_call, params, result)}
    return result


@tool()
def acad_insert_block(
    name: str,
    point: list[float],
    rotation_deg: float = 0.0,
    scale_x: float = 1.0,
    scale_y: float | None = None,
    scale_z: float | None = None,
    layer: str | None = None,
    attributes: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Insert a block that is already in the drawing (see acad_list_blocks), at a point.

    rotation_deg rotates it. scale_x sets the X scale; scale_y and scale_z default to scale_x.
    attributes: optional {tag: text} to fill the block's attributes (see acad_list_blocks for has_attributes;
    use acad_get_attributes on an insert to see the tags). Unknown tags refuse the insert.
    """
    block = policy.validate_block_name(name)
    params = _drop_none({
        "name": block,
        "point": policy.validate_point(point, "point"),
        "rotation_deg": policy.validate_number(rotation_deg, "rotation_deg", -360000, 360000),
        "scale_x": policy.validate_number(scale_x, "scale_x", 1e-6, 1e6),
        "scale_y": policy.validate_number(scale_y, "scale_y", 1e-6, 1e6) if scale_y is not None else None,
        "scale_z": policy.validate_number(scale_z, "scale_z", 1e-6, 1e6) if scale_z is not None else None,
        "layer": policy.validate_layer_name(layer) if layer is not None else None,
        "attributes": policy.validate_attribute_values(attributes) if attributes is not None else None,
    })
    return _call("insert_block", params)


@tool()
def acad_list_blocks() -> dict[str, Any]:
    """List the blocks defined in the drawing (the block library), skipping layout records."""
    return _call("list_blocks")


@tool()
def acad_get_attributes(handle: str) -> dict[str, Any]:
    """Read the attribute tags and text of a block reference, by its handle."""
    return _call("get_attributes", {"handle": policy.validate_handle(handle)})


@tool()
def acad_set_attributes(handle: str, values: dict[str, str]) -> dict[str, Any]:
    """Set attribute text on an existing block reference, by handle. Only the tags given change.

    values: {tag: text}. Constant attributes cannot be changed. A tag the block does not have refuses the whole call.
    """
    h = policy.validate_handle(handle)
    clean = policy.validate_attribute_values(values)
    old = review_runner.attributes_before(_call, h) if review_runner.is_tracking() else None
    result = _call("set_attributes", {"handle": h, "values": clean})
    if old is not None:
        result = {**result, **review_runner.track_attributes(_call, h, old, clean)}
    return result


@tool()
def acad_list_file_blocks(path: str, confirm_outside_root: bool = False) -> dict[str, Any]:
    """List the blocks in another .dwg file. Read only: the file is not opened in AutoCAD or changed.

    If the file is outside the allowed folders, ask the user first, then pass confirm_outside_root=true.
    """
    checked = policy.check_dwg_path(path, must_exist=True, confirm_outside_root=confirm_outside_root)
    return _call("list_file_blocks", {"path": str(checked)})


@tool()
def acad_list_library() -> dict[str, Any]:
    """List the .dwg files in the project's block library folder (library/). Read only, no AutoCAD needed.

    Then use acad_list_file_blocks on one of them to see its block names.
    """
    folder = policy.project_root() / "library"
    files = sorted(f.name for f in folder.glob("*.dwg")) if folder.is_dir() else []
    return {"folder": str(folder), "files": files, "count": len(files)}


@tool()
def acad_import_block(path: str, block_name: str, confirm_outside_root: bool = False) -> dict[str, Any]:
    """Copy one block definition from another .dwg into this drawing. The source file is only read.

    If this drawing already has a block with that name, the copy is named NAME_copy01 (then _copy02, ...).
    Use acad_list_file_blocks to get the name.
    If the file is outside the allowed folders, ask the user first, then pass confirm_outside_root=true.
    """
    checked = policy.check_dwg_path(path, must_exist=True, confirm_outside_root=confirm_outside_root)
    return _call("import_block", {
        "path": str(checked),
        "block_name": policy.validate_block_name(block_name),
    })


@tool()
def acad_add_mtext(
    point: list[float],
    text: str,
    height: float = 0.125,
    width: float = 10.0,
    layer: str | None = None,
    color_index: int | None = None,
    style: str = "Standard",
    layout: str | None = None,
) -> dict[str, Any]:
    """Add multi-line text (MTEXT) to model space, or to a layout's paper space when layout is given.
    point = [x, y] (top left), text up to 2000 characters.
    Put a new line with \\P in the text. height and width in inches. style must exist in the drawing,
    for example "Annotative" for the template text. Returns the entity handle.
    """
    params = _drop_none({
        "point": policy.validate_point(point, "point"),
        "text": policy.validate_mtext_text(text),
        "height": policy.validate_number(height, "height", 1e-6, 10.0),
        "width": policy.validate_number(width, "width", 1e-6, 100.0),
        "layer": layer,
        "color_index": color_index,
        "style": style,
        "layout": None if layout is None else policy.validate_layout_name(layout),
    })
    return _call("add_mtext", params)


PLOT_TYPES = ("layout", "extents", "limits", "display")


@tool()
def acad_new_drawing() -> dict[str, Any]:
    """Start a new blank drawing from the standard acad.dwt template (the same as QNEW). It becomes the
    active drawing. Use it at the start of a guide build instead of asking the user to open one.
    """
    return _call("new_drawing")


@tool()
def acad_regen() -> dict[str, Any]:
    """Regenerate the drawing display (the REGEN command). Use after many erase and add calls, when the screen looks stale."""
    return _call("regen")


@tool()
def acad_change_layer(handle: str, layer: str) -> dict[str, Any]:
    """Move an existing object to another layer, keeping the object and its handle. The layer must exist.
    Use this instead of erase and re-add.
    """
    h = policy.validate_handle(handle)
    name = policy.validate_layer_name(layer)
    old = review_runner.layer_before(_call, h) if review_runner.is_tracking() else None
    result = _call("change_layer", {"handle": h, "layer": name})
    if old is not None:
        result = {**result, **review_runner.track_layer_change(_call, h, old, name)}
    return result


@tool()
def acad_set_viewport_view(handle: str, view_center: list[float], scale: float) -> dict[str, Any]:
    """Set a layout viewport's view centre (in model units) and its scale (drawing units per paper inch;
    1 is 1:1). Use it so each layout's viewport shows only its own sheet.
    """
    return _call("set_viewport_view", {"handle": policy.validate_handle(handle),
                                       "view_center": policy.validate_point(view_center, "view_center"),
                                       "scale": policy.validate_number(scale, "scale", 1e-6, 1000.0)})


@tool()
def acad_create_block(
    name: str,
    handles: list[str],
    base_point: list[float],
    erase_originals: bool = False,
    insert: bool | None = None,
    confirm: bool = False,
) -> dict[str, Any]:
    """Define a block named name from existing objects (give their handles). base_point is the block's insertion
    point; the objects keep their positions in the drawing.

    insert=true also places one reference at base_point (it defaults to true when erase_originals is set).
    erase_originals=true removes the source objects: it needs confirm=true; ask the user first.
    """
    if not handles:
        raise policy.PolicyError("bad_request", "create_block needs at least one handle.")
    if erase_originals and not confirm:
        raise RuntimeError("Erasing the source objects removes them from the drawing. Ask the user, then retry with confirm=true.")
    params: dict[str, Any] = {
        "name": policy.validate_block_name(name),
        "handles": [policy.validate_handle(h) for h in handles],
        "base_point": policy.validate_point(base_point, "base_point"),
        "erase_originals": bool(erase_originals),
    }
    if insert is not None:
        params["insert"] = bool(insert)
    return _call("create_block", params)


@tool()
def acad_add_table(
    point: list[float],
    rows: int,
    cols: int,
    values: list[list[str]] | None = None,
    row_height: float = 0.3,
    col_width: float = 1.5,
    text_height: float = 0.125,
    layer: str | None = None,
    table_style: str | None = None,
) -> dict[str, Any]:
    """Draw a real AutoCAD table at point (top-left). rows and cols set the grid; values fills cells row by row.
    Sizes are in inches (drawing units). table_style names a table style in the drawing (see acad_list_table_styles);
    leave it out for the drawing's current style.
    """
    params: dict[str, Any] = {
        "point": policy.validate_point(point, "point"),
        "rows": int(policy.validate_number(rows, "rows", 1, 50)),
        "cols": int(policy.validate_number(cols, "cols", 1, 20)),
        "row_height": policy.validate_number(row_height, "row_height", 0.05, 20.0),
        "col_width": policy.validate_number(col_width, "col_width", 0.1, 50.0),
        "text_height": policy.validate_number(text_height, "text_height", 0.02, 5.0),
    }
    if values is not None:
        params["values"] = [[str(v) for v in row] for row in values]
    if layer is not None:
        params["layer"] = policy.validate_layer_name(layer)
    if table_style is not None:
        params["table_style"] = policy.validate_layer_name(table_style)  # same character rules as a layer name
    return _call("add_table", params)


@tool()
def acad_list_table_styles() -> dict[str, Any]:
    """List the table styles in the drawing and which one is current. Use a name with acad_add_table."""
    return _call("list_table_styles")


@tool()
def acad_add_array(handle: str, rows: int, cols: int, dx: float, dy: float) -> dict[str, Any]:
    """Rectangular array of one entity: rows x cols copies, dx apart across and dy apart up. The original stays at
    its place (row 0, column 0). Built from acad_transform copies, so it is at most 500 copies.
    """
    h = policy.validate_handle(handle)
    r = int(policy.validate_number(rows, "rows", 1, 50))
    c = int(policy.validate_number(cols, "cols", 1, 50))
    if r * c > 500:
        raise policy.PolicyError("bad_request", "An array can have at most 500 copies.")
    dxv = policy.validate_number(dx, "dx", -1e6, 1e6)
    dyv = policy.validate_number(dy, "dy", -1e6, 1e6)
    copies = []
    for i in range(r):
        for j in range(c):
            if i == 0 and j == 0:
                continue
            copies.append(_call("transform_entity", {"handle": h, "op": "copy", "dx": j * dxv, "dy": i * dyv}))
    return {"rows": r, "cols": c, "copies": copies, "count": len(copies)}


@tool()
def acad_attach_xref(path: str, point: list[float], name: str | None = None, layer: str | None = None,
                     confirm_outside_root: bool = False) -> dict[str, Any]:
    """Attach another DWG as an xref at point. The file must exist and end in .dwg. A file outside this project
    folder needs confirm_outside_root=true; ask the user first.
    """
    from pathlib import Path

    if not isinstance(path, str) or not path.lower().endswith(".dwg"):
        raise policy.PolicyError("bad_request", "The xref path must be a .dwg file.")
    resolved = Path(path).resolve()
    if not policy.is_allowed(resolved) and not confirm_outside_root:
        raise RuntimeError("The xref file is outside the project folder. Ask the user, then retry with confirm_outside_root=true.")
    params: dict[str, Any] = {"path": str(resolved), "point": policy.validate_point(point, "point")}
    if name is not None:
        params["name"] = policy.validate_block_name(name)
    if layer is not None:
        params["layer"] = policy.validate_layer_name(layer)
    return _call("attach_xref", params)


@tool()
def acad_polar_array(handle: str, center: list[float], count: int, total_angle_deg: float = 360.0) -> dict[str, Any]:
    """Polar array of one entity about center: count copies (the original is one of them), spread evenly over
    total_angle_deg (360 for a full ring). Counter-clockwise, in degrees. Built from transform copies and rotations,
    at most 200 items.
    """
    h = policy.validate_handle(handle)
    c = policy.validate_point(center, "center")
    n = int(policy.validate_number(count, "count", 2, 200))
    total = policy.validate_number(total_angle_deg, "total_angle_deg", -360.0, 360.0)
    if total == 0:
        raise policy.PolicyError("bad_request", "total_angle_deg cannot be zero.")
    step = total / n if abs(total) >= 360.0 else total / (n - 1)
    copies = []
    for k in range(1, n):
        copied = _call("transform_entity", {"handle": h, "op": "copy", "dx": 0.0, "dy": 0.0})
        copies.append(_call("transform_entity", {"handle": copied["handle"], "op": "rotate",
                                                 "base": c, "angle_deg": step * k}))
    return {"count": n, "copies": copies}


@tool()
def acad_match_properties(source_handle: str, target_handles: list[str]) -> dict[str, Any]:
    """Give each target the colour, layer, linetype, lineweight and linetype scale of the source object."""
    if not target_handles:
        raise policy.PolicyError("bad_request", "match_properties needs at least one target handle.")
    return _call("match_properties", {"source_handle": policy.validate_handle(source_handle),
                                      "targets": [policy.validate_handle(h) for h in target_handles]})


@tool()
def acad_set_layer_plot(layer: str, plottable: bool) -> dict[str, Any]:
    """Set whether a layer plots. plottable=false is the no-plot setting: objects stay on screen but do not print."""
    return _call("set_layer_plot", {"layer": policy.validate_layer_name(layer), "plottable": bool(plottable)})


@tool()
def acad_bind_xref(name: str, insert: bool = False, confirm: bool = False) -> dict[str, Any]:
    """Bind an attached xref into this drawing, so it becomes a normal block. insert=true uses the insert
    method (names become $0$ style); the default bind keeps the names. Binding cannot be undone from the MCP:
    it needs confirm=true; ask the user first.
    """
    if not confirm:
        raise RuntimeError("Binding an xref makes it part of this drawing and cannot be undone here. Ask the user, then retry with confirm=true.")
    return _call("bind_xref", {"name": policy.validate_block_name(name), "insert": bool(insert)})


@tool()
def acad_fillet_lines(handle1: str, handle2: str, radius: float) -> dict[str, Any]:
    """Fillet the corner of two lines with an arc of this radius (inches). The lines are trimmed to the arc's ends.
    The two lines must meet at a corner (they must not be parallel). Lines only.
    """
    return _call("fillet_lines", {"handle1": policy.validate_handle(handle1), "handle2": policy.validate_handle(handle2),
                                  "radius": policy.validate_number(radius, "radius", 1e-6, 1000.0)})


@tool()
def acad_trim_line(handle: str, cutting_handle: str, keep_point: list[float]) -> dict[str, Any]:
    """Trim a line where it crosses another line. The part on the keep_point side of the crossing is kept.
    Lines only; the cutting line is not changed.
    """
    return _call("trim_line", {"handle": policy.validate_handle(handle), "cutting_handle": policy.validate_handle(cutting_handle),
                               "keep_point": policy.validate_point(keep_point, "keep_point")})


@tool()
def acad_fillet_polyline_corner(handle: str, vertex_index: int, radius: float) -> dict[str, Any]:
    """Round one corner of a polyline: the corner vertex (0 is the first) becomes two tangent points joined by an arc
    of this radius. Both segments at the corner must be straight. The first and last vertex of an open polyline
    cannot be filleted.
    """
    idx = int(policy.validate_number(vertex_index, "vertex_index", 0, 100000))
    return _call("fillet_polyline_corner", {"handle": policy.validate_handle(handle), "vertex_index": idx,
                                            "radius": policy.validate_number(radius, "radius", 1e-6, 1000.0)})


@tool()
def acad_add_associative_hatch(boundary_handle: str, pattern: str = "SOLID", scale: float = 1.0,
                               angle_deg: float = 0.0, layer: str | None = None,
                               island_handles: list[str] | None = None) -> dict[str, Any]:
    """Hatch a closed boundary with an associative hatch. After moving the boundary, run acad_refresh_hatch: in live
    tests the hatch did not follow by itself.
    pattern: SOLID or an AutoCAD pattern name such as ANSI31.
    island_handles: optional closed boundaries inside the outer one that stay unhatched (islands).
    """
    params: dict[str, Any] = {
        "boundary_handle": policy.validate_handle(boundary_handle),
        "pattern": policy.validate_pattern(pattern),
        "scale": policy.validate_number(scale, "scale", 1e-6, 1000.0),
        "angle_deg": policy.validate_number(angle_deg, "angle_deg", -360.0, 360.0),
    }
    if layer is not None:
        params["layer"] = policy.validate_layer_name(layer)
    if island_handles:
        params["island_handles"] = [policy.validate_handle(h) for h in island_handles]
    return _call("add_associative_hatch", params)


@tool()
def acad_trim_arc(handle: str, cutting_handle: str, keep_point: list[float]) -> dict[str, Any]:
    """Trim an arc where a line crosses it once. The part of the arc on the keep_point side is kept.
    Arcs only (a circle must be an arc first). The line is not changed.
    """
    return _call("trim_arc", {"handle": policy.validate_handle(handle), "cutting_handle": policy.validate_handle(cutting_handle),
                              "keep_point": policy.validate_point(keep_point, "keep_point")})


@tool()
def acad_redefine_block(name: str, handles: list[str], base_point: list[float], confirm: bool = False) -> dict[str, Any]:
    """Replace the contents of an existing block with copies of the given objects (block attribute definitions are kept).
    Every insert of the block shows the new contents. Needs confirm=true; ask the user first.
    """
    if not confirm:
        raise RuntimeError("Redefining a block replaces what every insert of it shows. Ask the user, then retry with confirm=true.")
    if not handles:
        raise policy.PolicyError("bad_request", "redefine_block needs at least one handle.")
    return _call("redefine_block", {"name": policy.validate_block_name(name),
                                    "handles": [policy.validate_handle(h) for h in handles],
                                    "base_point": policy.validate_point(base_point, "base_point")})


SENDCOMMAND_FLAG = "SHIMMY_ALLOW_SENDCOMMAND"


@tool()
def acad_send_command(command: str, confirm: bool = False) -> dict[str, Any]:
    """Send one raw AutoCAD command line (SENDCOMMAND). OFF BY DEFAULT: it works only when the environment variable
    SHIMMY_ALLOW_SENDCOMMAND is set to 1 by the user, and each call needs confirm=true after the user has agreed to that
    exact command. Use it only when no tool does the job.
    """
    import os

    if os.environ.get(SENDCOMMAND_FLAG, "").strip() != "1":
        raise RuntimeError(f"Raw commands are off. The user must set {SENDCOMMAND_FLAG}=1 to allow them.")
    if not confirm:
        raise RuntimeError("A raw command runs in AutoCAD as typed. Ask the user about this exact command, then retry with confirm=true.")
    if not isinstance(command, str) or not command.strip() or "\n" in command or "\r" in command or len(command) > 200:
        raise policy.PolicyError("bad_request", "The command must be one line of up to 200 characters.")
    return _call("send_command", {"command": command.strip()})


@tool()
def acad_attach_image(path: str, point: list[float], width_in: float, layer: str | None = None,
                      confirm_outside_root: bool = False) -> dict[str, Any]:
    """Place a PNG or JPG under the drawing as an image, at point, width_in wide (height follows the picture's shape).
    A file outside this project folder needs confirm_outside_root=true; ask the user first.
    """
    from pathlib import Path

    if not isinstance(path, str) or Path(path).suffix.lower() not in (".png", ".jpg", ".jpeg"):
        raise policy.PolicyError("bad_request", "The image must be a .png, .jpg or .jpeg file.")
    resolved = Path(path).resolve()
    if not policy.is_allowed(resolved) and not confirm_outside_root:
        raise RuntimeError("The image is outside the project folder. Ask the user, then retry with confirm_outside_root=true.")
    params: dict[str, Any] = {"path": str(resolved), "point": policy.validate_point(point, "point"),
                              "width_in": policy.validate_number(width_in, "width_in", 1e-3, 1000.0)}
    if layer is not None:
        params["layer"] = policy.validate_layer_name(layer)
    return _call("attach_image", params)


@tool()
def acad_attach_pdf(path: str, point: list[float], width_in: float, layer: str | None = None,
                    confirm_outside_root: bool = False) -> dict[str, Any]:
    """Place a PDF under the drawing as an underlay, at point, width_in wide. The underlay shows the PDF's first page.
    A file outside this project folder needs confirm_outside_root=true; ask the user first.
    """
    from pathlib import Path

    if not isinstance(path, str) or Path(path).suffix.lower() != ".pdf":
        raise policy.PolicyError("bad_request", "The underlay must be a .pdf file.")
    resolved = Path(path).resolve()
    if not policy.is_allowed(resolved) and not confirm_outside_root:
        raise RuntimeError("The PDF is outside the project folder. Ask the user, then retry with confirm_outside_root=true.")
    params: dict[str, Any] = {"path": str(resolved), "point": policy.validate_point(point, "point"),
                              "width_in": policy.validate_number(width_in, "width_in", 1e-3, 1000.0)}
    if layer is not None:
        params["layer"] = policy.validate_layer_name(layer)
    return _call("attach_pdf", params)


@tool()
def acad_add_radial_dimension(handle: str, leader_in: float = 1.0, layer: str | None = None) -> dict[str, Any]:
    """Radius dimension ("R...") on a circle or arc, by its handle. leader_in is the leader length in inches."""
    params: dict[str, Any] = {"handle": policy.validate_handle(handle),
                              "leader_in": policy.validate_number(leader_in, "leader_in", 0.01, 100.0)}
    if layer is not None:
        params["layer"] = policy.validate_layer_name(layer)
    return _call("add_radial_dimension", params)


@tool()
def acad_add_diameter_dimension(handle: str, leader_in: float = 1.0, layer: str | None = None) -> dict[str, Any]:
    """Diameter dimension ("Ø...") on a circle or arc, by its handle. leader_in is the leader length in inches."""
    params: dict[str, Any] = {"handle": policy.validate_handle(handle),
                              "leader_in": policy.validate_number(leader_in, "leader_in", 0.01, 100.0)}
    if layer is not None:
        params["layer"] = policy.validate_layer_name(layer)
    return _call("add_diameter_dimension", params)


@tool()
def acad_add_rotated_dimension(p1: list[float], p2: list[float], dim_point: list[float], angle_deg: float = 0.0,
                               layer: str | None = None) -> dict[str, Any]:
    """Angled (rotated) linear dimension between p1 and p2, with the dimension line through dim_point.
    angle_deg is the direction of the dimension line, counter-clockwise from the X axis.
    """
    params: dict[str, Any] = {"p1": policy.validate_point(p1, "p1"), "p2": policy.validate_point(p2, "p2"),
                              "dim_point": policy.validate_point(dim_point, "dim_point"),
                              "angle_deg": policy.validate_number(angle_deg, "angle_deg", -360.0, 360.0)}
    if layer is not None:
        params["layer"] = policy.validate_layer_name(layer)
    return _call("add_rotated_dimension", params)


@tool()
def acad_extend_line(handle: str, boundary_handle: str) -> dict[str, Any]:
    """Extend a line's nearer end until it meets another line (the boundary). The boundary must lie beyond that end."""
    return _call("extend_line", {"handle": policy.validate_handle(handle),
                                 "boundary_handle": policy.validate_handle(boundary_handle)})


@tool()
def acad_break_line(handle: str, point1: list[float], point2: list[float]) -> dict[str, Any]:
    """Break a line: the part between point1 and point2 is removed, and the two outer parts stay as lines.
    Both points must lie on the line, inside its ends.
    """
    return _call("break_line", {"handle": policy.validate_handle(handle),
                                "point1": policy.validate_point(point1, "point1"),
                                "point2": policy.validate_point(point2, "point2")})


@tool()
def acad_chamfer_lines(handle1: str, handle2: str, distance1: float, distance2: float) -> dict[str, Any]:
    """Chamfer the corner of two lines: each line is cut back by its distance from the corner, and a line joins the cuts."""
    return _call("chamfer_lines", {"handle1": policy.validate_handle(handle1), "handle2": policy.validate_handle(handle2),
                                   "distance1": policy.validate_number(distance1, "distance1", 1e-6, 1000.0),
                                   "distance2": policy.validate_number(distance2, "distance2", 1e-6, 1000.0)})


@tool()
def acad_detach_xref(name: str, confirm: bool = False) -> dict[str, Any]:
    """Detach an attached xref from this drawing (it is removed from the drawing, the file is not touched).
    Needs confirm=true; ask the user first.
    """
    if not confirm:
        raise RuntimeError("Detaching an xref removes it from this drawing. Ask the user, then retry with confirm=true.")
    return _call("detach_xref", {"name": policy.validate_block_name(name)})


@tool()
def acad_reload_xref(name: str) -> dict[str, Any]:
    """Reload an attached xref from its file, so the drawing shows the file's current contents."""
    return _call("reload_xref", {"name": policy.validate_block_name(name)})


@tool()
def acad_add_arc(center: list[float], radius: float, start_deg: float, end_deg: float,
                 layer: str | None = None, color_index: int | None = None) -> dict[str, Any]:
    """Add a true arc (an ARC entity) counter-clockwise from start_deg to end_deg, in degrees (0 is +X).
    Less than a full turn; use acad_add_circle for a full circle. Arcs can be trimmed with acad_trim_arc.
    """
    params: dict[str, Any] = {
        "center": policy.validate_point(center, "center"),
        "radius": policy.validate_length(radius, "radius"),
        "start_deg": policy.validate_number(start_deg, "start_deg", -360000, 360000),
        "end_deg": policy.validate_number(end_deg, "end_deg", -360000, 360000),
    }
    if layer is not None:
        params["layer"] = policy.validate_layer_name(layer)
    if color_index is not None:
        params["color_index"] = policy.validate_color_index(color_index, allow_zero=False)
    return _call("add_arc", params)


@tool()
def acad_entity_extents(handle: str) -> dict[str, Any]:
    """Read the extents (min and max corners) of any entity by its handle. Use it to check a hatch or any object
    after a move: the extents move with the object.
    """
    return _call("entity_extents", {"handle": policy.validate_handle(handle)})


@tool()
def acad_list_images() -> dict[str, Any]:
    """List the pictures (raster images) in the active drawing: handle, file name, origin, width and height.
    Use the handle with acad_transform (move) to move a picture.
    """
    return _call("list_images")


@tool()
def acad_quick_select(mode: str = "window", corner1: list[float] | None = None, corner2: list[float] | None = None,
                      handles: list[str] | None = None, type: str | None = None, layer: str | None = None) -> dict[str, Any]:
    """Quick select: pick objects and return their handles. mode: 'window' (inside the box), 'crossing' (touching
    the box), 'all', or 'handles' (filter the given handles). Optional type (for example 'line') and layer filter.
    """
    if mode not in ("window", "crossing", "all", "handles"):
        raise policy.PolicyError("bad_request", "mode must be window, crossing, all or handles.")
    params: dict[str, Any] = {"mode": mode}
    if mode in ("window", "crossing"):
        if corner1 is None or corner2 is None:
            raise policy.PolicyError("bad_request", "window and crossing need corner1 and corner2.")
        params["corner1"] = policy.validate_point(corner1, "corner1")
        params["corner2"] = policy.validate_point(corner2, "corner2")
    if mode == "handles":
        if not handles:
            raise policy.PolicyError("bad_request", "handles mode needs a list of handles.")
        params["handles"] = [policy.validate_handle(h) for h in handles]
    if type is not None:
        params["type"] = policy.validate_entity_type(type)
    if layer is not None:
        params["layer"] = policy.validate_layer_name(layer)
    return _call("quick_select", params)


def _prop_params(type, layer, color, linetype, lineweight) -> dict[str, Any]:
    """The property filter shared by select_by_properties and deselect (only the given fields)."""
    out: dict[str, Any] = {}
    if type is not None:
        out["type"] = policy.validate_entity_type(type)
    if layer is not None:
        out["layer"] = policy.validate_layer_name(layer)
    if color is not None:
        out["color"] = policy.validate_color_index(color, allow_zero=False)
    if linetype is not None:
        out["linetype"] = policy.validate_layer_name(linetype)
    if lineweight is not None:
        out["lineweight"] = policy.validate_lineweight(lineweight)
    return out


@tool()
def acad_query_properties(handle: str) -> dict[str, Any]:
    """Read one object's properties: type, layer, colour, linetype and scale, lineweight, visibility and extents."""
    return _call("query_properties", {"handle": policy.validate_handle(handle)})


@tool()
def acad_select_by_properties(type: str | None = None, layer: str | None = None, color: int | None = None,
                              linetype: str | None = None, lineweight: int | None = None) -> dict[str, Any]:
    """Select every model-space object that matches all the given properties (give at least one).
    Returns the handles. Example: layer='G-GUIDE-DRAW-GREEN' and type='line'.
    """
    params = _prop_params(type, layer, color, linetype, lineweight)
    if not params:
        raise policy.PolicyError("bad_request", "Give at least one property: type, layer, color, linetype or lineweight.")
    return _call("select_by_properties", params)


@tool()
def acad_deselect(handles: list[str], type: str | None = None, layer: str | None = None, color: int | None = None,
                  linetype: str | None = None, lineweight: int | None = None) -> dict[str, Any]:
    """Remove from a list of handles every object that matches the given properties; the others are kept.
    Use it after a select to take out objects you do not want.
    """
    params = _prop_params(type, layer, color, linetype, lineweight)
    if not params:
        raise policy.PolicyError("bad_request", "Give at least one property to remove.")
    if not handles:
        raise policy.PolicyError("bad_request", "deselect needs a list of handles.")
    params["handles"] = [policy.validate_handle(h) for h in handles]
    return _call("deselect", params)


@tool()
def acad_list_open_drawings() -> dict[str, Any]:
    """List every open drawing: name, file path, whether it is the active one, and read-only."""
    return _call("list_open_drawings")


@tool()
def acad_activate_drawing(name: str) -> dict[str, Any]:
    """Make an open drawing the active one, by its file name (for example 'Drawing14.dwg'). Use it before acting
    on a drawing that is open but not active.
    """
    return _call("activate_drawing", {"name": policy.validate_layer_name(name) if False else str(name).strip()[:200]})


@tool()
def acad_evaluate_hatch(handle: str) -> dict[str, Any]:
    """Re-evaluate a hatch (after its boundary moved) and report whether it is associative, how many loops it has, and
    its extents. Use it in the hatch follow test.
    """
    return _call("evaluate_hatch", {"handle": policy.validate_handle(handle)})


@tool()
def acad_set_dimension_text(handle: str, text: str) -> dict[str, Any]:
    """Override the text a dimension shows (for example '4 TYP'). Use '<>' in text to keep the measured value
    with extra words around it; an empty text returns the measured value.
    """
    return _call("set_dimension_text", {"handle": policy.validate_handle(handle), "text": policy.validate_markup_text(text)})


@tool()
def acad_refresh_hatch(handle: str) -> dict[str, Any]:
    """Refresh an associative hatch from its linked boundary: its loops are rebuilt from the boundary's current shape,
    then the hatch is re-evaluated. Use it after the boundary moves, then check the extents with acad_entity_extents.
    """
    return _call("refresh_hatch", {"handle": policy.validate_handle(handle)})


@tool()
def acad_fillet_line_arc(line_handle: str, arc_handle: str, radius: float, keep_point: list[float]) -> dict[str, Any]:
    """Fillet a line and an arc with an arc of this radius. keep_point picks which of the possible fillets to make
    (the one nearest that point). Arcs only: trim a circle to an arc first.
    """
    return _call("fillet_line_arc", {"line_handle": policy.validate_handle(line_handle),
                                     "arc_handle": policy.validate_handle(arc_handle),
                                     "radius": policy.validate_number(radius, "radius", 1e-6, 1000.0),
                                     "keep_point": policy.validate_point(keep_point, "keep_point")})


@tool()
def acad_fillet_arc_arc(arc1_handle: str, arc2_handle: str, radius: float, keep_point: list[float]) -> dict[str, Any]:
    """Fillet two arcs with an arc of this radius, on the side nearest keep_point. Both arcs must be real arcs."""
    return _call("fillet_arc_arc", {"arc1_handle": policy.validate_handle(arc1_handle),
                                    "arc2_handle": policy.validate_handle(arc2_handle),
                                    "radius": policy.validate_number(radius, "radius", 1e-6, 1000.0),
                                    "keep_point": policy.validate_point(keep_point, "keep_point")})


@tool()
def acad_trim_circle(handle: str, cutting_handle: str, keep_point: list[float]) -> dict[str, Any]:
    """Trim a circle at its two crossings with a line. The circle is replaced by the arc on the keep_point side.
    The line must cross the circle at two points. The line is not changed.
    """
    return _call("trim_circle", {"handle": policy.validate_handle(handle), "cutting_handle": policy.validate_handle(cutting_handle),
                                 "keep_point": policy.validate_point(keep_point, "keep_point")})


@tool()
def acad_get_page_setup(layout: str) -> dict[str, Any]:
    """Read a layout's page setup: centred (Center the plot), plot type, paper, plotter and rotation."""
    return _call("get_page_setup", {"layout": policy.validate_layout_name(layout)})


@tool()
def acad_set_page_setup(layout: str, centred: bool | None = None, plot_type: str | None = None) -> dict[str, Any]:
    """Change a layout's page setup. centred=True turns on "Center the plot". plot_type is one of
    layout (the default for the guide), extents, limits or display. Give at least one of them.
    Returns the page setup after the change.
    """
    name = policy.validate_layout_name(layout)
    if centred is None and plot_type is None:
        raise policy.PolicyError("bad_request", "Give centred and/or plot_type.")
    if plot_type is not None and plot_type not in PLOT_TYPES:
        raise policy.PolicyError("bad_request", f"plot_type must be one of: {', '.join(PLOT_TYPES)}.")
    params = _drop_none({
        "layout": name,
        "centred": None if centred is None else bool(centred),
        "plot_type": plot_type,
    })
    return _call("set_page_setup", params)


@tool()
def acad_create_page_setup(
    name: str,
    plotter: str = "DWG To PDF.pc3",
    paper: str = "ARCH_E1_(30.00_x_42.00_Inches)",
    centred: bool = True,
) -> dict[str, Any]:
    """Create a named page setup (in the drawing's page setup list): plotter, paper, landscape, 1:1,
    layout area, and centred or not. It does not change any layout; use acad_apply_page_setup for that.
    Centring is greyed out in AutoCAD for plotters with no margins (DWG To PDF at 30 x 42 in).
    """
    clean = name.strip()
    if not clean or len(clean) > 64:
        raise policy.PolicyError("bad_request", "name must be 1 to 64 characters.")
    if any(c in clean for c in '<>/\\"?*|,;=`:'):
        raise policy.PolicyError("bad_request", "name has a character AutoCAD does not allow in a page setup name.")
    if not isinstance(plotter, str) or not plotter.strip():
        raise policy.PolicyError("bad_request", "plotter must be a plotter name, for example DWG To PDF.pc3.")
    if not isinstance(paper, str) or not paper.strip():
        raise policy.PolicyError("bad_request", "paper must be a paper name, for example ARCH_E1_(30.00_x_42.00_Inches).")
    return _call("create_page_setup", {"name": clean, "plotter": plotter.strip(), "paper": paper.strip(),
                                       "centred": bool(centred)})


@tool()
def acad_apply_page_setup(name: str, layouts: list[str]) -> dict[str, Any]:
    """Copy a named page setup (made with acad_create_page_setup) onto each layout listed.
    Changes those layouts' plot settings; ask the user first when the layouts are not the guide sheets.
    """
    if not layouts or len(layouts) > 50:
        raise policy.PolicyError("bad_request", "layouts must have 1 to 50 names.")
    names = [policy.validate_layout_name(n) for n in layouts]
    return _call("apply_page_setup", {"name": name.strip(), "layouts": names})


@tool()
def acad_add_sheet_text(layout: str, items: list[dict[str, Any]]) -> dict[str, Any]:
    """Put text on a layout's paper space (a title, a date, a version log). Not model space.

    items: list of {"text": str, "point": [x, y] in paper inches, "height_in": float (default 0.25)}.
    Up to 50 items per call. The layout must exist (see acad_create_layout).
    """
    name = policy.validate_layout_name(layout)
    checked = policy.validate_sheet_items(items)
    return _call("add_sheet_text", {"layout": name, "items": checked})


@tool()
def acad_change_text(find: str, replace: str = "", layout: str | None = None,
                     match_case: bool = True) -> dict[str, Any]:
    """Find and replace text that is already in the drawing (single-line and multi-line text).

    The text is changed in place: its position, layer, height and colour stay the same.
    Searches every layout, Model included, unless layout names one. Leave replace empty to delete the match.
    Returns how many text items changed, per layout. Example: find="OF X", replace="OF 5".
    """
    find_text, replace_text = policy.validate_change_text(find, replace)
    params: dict[str, Any] = {"find": find_text, "replace": replace_text, "match_case": bool(match_case)}
    if layout is not None:
        params["layout"] = policy.validate_layout_name(layout)
    result = _call("change_text", params)
    if review_runner.is_tracking():
        result = {**result, **review_runner.track_text_changes(_call, result)}
    return result


@tool()
def acad_add_sheet_outline(
    name: str,
    x_in: float,
    y_in: float,
    width_in: float = 36.0,
    height_in: float = 24.0,
) -> dict[str, Any]:
    """Draw a no-plot sheet outline in model space: a rectangle the size of a sheet, with its name above it.

    Use one per sheet so each sheet has its own area in model space. Put sheets side by side: for sheet n (from 0),
    x_in = n * (width_in + 6). y_in is the bottom edge. The outline is on layer SHIMMY_SHEET_OUTLINE, which does not plot.
    Default size 36 x 24 in (landscape).
    """
    checked_name = policy.validate_layout_name(name)
    return _call("add_sheet_outline", {
        "name": checked_name,
        "x_in": policy.validate_number(x_in, "x_in", -1e6, 1e6),
        "y_in": policy.validate_number(y_in, "y_in", -1e6, 1e6),
        "width_in": policy.validate_number(width_in, "width_in", 1, 1000),
        "height_in": policy.validate_number(height_in, "height_in", 1, 1000),
    })


@tool()
def acad_add_title_block(
    layout: str,
    title: str,
    date: str | None = None,
    version_log: list[str] | None = None,
    sheet_width_in: float = 36.0,
    sheet_height_in: float = 24.0,
) -> dict[str, Any]:
    """Add a simple title block to a sheet: title and date at top left, version log at bottom right.

    Positions are paper inches for a sheet of sheet_width_in by sheet_height_in (default 36 x 24, landscape).
    version_log: newest entry first, for example ["V1.09 2026-11-24 added title block"]. Up to 20 lines.
    """
    name = policy.validate_layout_name(layout)
    title_text = policy.validate_markup_text(title)
    date_text = policy.validate_markup_text(date if date is not None else date_type.today().isoformat())
    log = list(version_log or [])
    if len(log) > 20:
        raise policy.PolicyError("bad_request", "version_log can have at most 20 lines.")
    w = policy.validate_number(sheet_width_in, "sheet_width_in", 6, 200)
    h = policy.validate_number(sheet_height_in, "sheet_height_in", 6, 200)
    items: list[dict[str, Any]] = [
        {"text": title_text, "point": [0.75, h - 1.2], "height_in": 0.6},
        {"text": f"Date: {date_text}", "point": [0.75, h - 1.9], "height_in": 0.25},
    ]
    if log:
        x = w - 7.0
        items.append({"text": "VERSION LOG", "point": [x, 2.4], "height_in": 0.3})
        for i, line in enumerate(log):
            items.append({"text": policy.validate_markup_text(line), "point": [x, 2.4 - 0.4 * (i + 1)],
                          "height_in": 0.22})
    return _call("add_sheet_text", {"layout": name, "items": policy.validate_sheet_items(items)})


@tool()
def acad_build_capability_demo(
    layout: str = "MCP_GUIDE",
    sheet_number: str = "G",
    project: str = "ShimmyCAD MCP",
    date: str | None = None,
    save_dwg: str | None = None,
    plot_pdf: str | None = None,
    version_log: list[str] | None = None,
) -> dict[str, Any]:
    """Build the MCP Guide: four 42 x 30 in landscape sheets, on layouts <layout>_1 to <layout>_4.

    Sheet 1 is the drawing tools (boxes 1-9), sheet 2 annotation, text and underlays (boxes 10-18), sheet 3 layout
    mode (boxes 19-27), sheet 4 live module checks, model snapshot, wish list and how to use (boxes 28-31). Each
    sheet's drawing is in model space, one area per sheet, with a 1:1 viewport on its layout. Needs an open drawing
    with the bridge running. Things the MCP cannot do yet are listed in each box.

    save_dwg: .dwg path to save to. plot_pdf: base .pdf path; each sheet plots to <name>_1of4.pdf ... _4of4.pdf.
    version_log: up to 20 lines for the title block, newest first.
    """
    from . import guide_sheets

    name = policy.validate_layout_name(layout)
    log = [policy.validate_markup_text(line) for line in (version_log or [])]
    if len(log) > 20:
        raise policy.PolicyError("bad_request", "version_log can have at most 20 lines.")
    return guide_sheets.build(
        sys.modules[__name__], layout=name, sheet_prefix=sheet_number or "G", project=project,
        date=date, version_log=log, save_dwg=save_dwg, plot_pdf=plot_pdf,
    )


@tool()
def acad_build_sheet(
    layout: str,
    title: str,
    sheet_number: str = "",
    project: str = "",
    date: str | None = None,
    notes: list[str] | None = None,
    model_center: list[float] | None = None,
    scale_factor: float = 48.0,
    width_in: float = 36.0,
    height_in: float = 24.0,
) -> dict[str, Any]:
    """Draw a sheet on a layout: double border, title block on the right, notes column to its left, and a main
    viewport for plan and details in the middle.

    Paper is width_in by height_in (default 36 x 24, landscape). Use an existing layout (acad_create_layout).
    model_center: the drawing point the main viewport shows. scale_factor: drawing units per paper inch (48 = 1/4 in = 1 ft).
    notes: up to 30 short lines, numbered on the sheet. Keep each to one line that fits the notes column.
    """
    name = policy.validate_layout_name(layout)
    title_text = policy.validate_markup_text(title)
    sheet_no = policy.validate_markup_text(sheet_number) if sheet_number else ""
    project_text = policy.validate_markup_text(project) if project else ""
    date_text = policy.validate_markup_text(date if date is not None else date_type.today().isoformat())
    note_lines = [policy.validate_markup_text(n) for n in (notes or [])]
    if len(note_lines) > 30:
        raise policy.PolicyError("bad_request", "At most 30 notes.")
    w = policy.validate_number(width_in, "width_in", 6, 200)
    h = policy.validate_number(height_in, "height_in", 6, 200)
    scale = policy.validate_scale_factor(scale_factor)
    model_pt = policy.validate_point(model_center if model_center is not None else [0.0, 0.0], "model_center")

    frame = _call("build_sheet", {
        "layout": name, "title": title_text, "sheet_number": sheet_no, "project": project_text,
        "date": date_text, "notes": note_lines, "width_in": w, "height_in": h,
    })
    x0, y0, x1, y1 = frame["main_area"]
    viewport = _call("add_viewport", {
        "layout": name,
        "center_in": [(x0 + x1) / 2, (y0 + y1) / 2],
        "width_in": x1 - x0,
        "height_in": y1 - y0,
        "scale_factor": scale,
        "model_center": model_pt,
    })
    return {"layout": name, "main_area_in": frame["main_area"], "notes": frame["notes_count"],
            "viewport": viewport}


@tool()
def acad_layout_info(name: str) -> dict[str, Any]:
    """Report a layout's plot settings: paper size, rotation, plot origin, plot window, centring, scale and plotter.

    Use this to see why a layout plots in a corner or in the wrong orientation. Read-only.
    """
    return _call("layout_info", {"name": policy.validate_layout_name(name)})


@tool()
def acad_make_guide(label: str) -> dict[str, Any]:
    """Make the MCP Guide PDF: every tool, what it does, and what has been checked live.

    label: the next unused version, like V1.08. Written as MCP_Guide_<label>.pdf in this chat's project folder (from
    Python: Test/261123). Refuses to overwrite an existing label. Does not touch AutoCAD.
    """
    from . import guide

    rows = [(name, doc.strip().splitlines()[0] if doc and doc.strip() else "") for name, doc in TOOL_DOCS.items()]
    out = guide.write_guide(label, rows, policy.chat_project() or policy.project_root() / "Test" / "261123")
    return {"path": str(out), "tools": len(rows)}


@tool()
def acad_add_circle(
    center: list[float],
    radius: float,
    layer: str | None = None,
    color_index: int | None = None,
) -> dict[str, Any]:
    """Add a circle in model space. center = [x, y]; radius in drawing units (inches). Returns its handle."""
    params = _drop_none({
        "center": policy.validate_point(center, "center"),
        "radius": policy.validate_length(radius, "radius"),
        "layer": policy.validate_layer_name(layer) if layer is not None else None,
        "color_index": policy.validate_color_index(color_index, allow_zero=True),
    })
    return _call("add_circle", params)


@tool()
def acad_add_polyarc(
    center: list[float],
    radius: float,
    start_deg: float,
    end_deg: float,
    layer: str | None = None,
    color_index: int | None = None,
) -> dict[str, Any]:
    """Add an arc drawn as a polyline (a polyarc). Counter-clockwise from start_deg to end_deg, in degrees, 0 is
    to the right (+X). Less than a full turn; use acad_add_circle for a full circle.
    """
    params = _drop_none({
        "center": policy.validate_point(center, "center"),
        "radius": policy.validate_length(radius, "radius"),
        "start_deg": policy.validate_number(start_deg, "start_deg", -360000, 360000),
        "end_deg": policy.validate_number(end_deg, "end_deg", -360000, 360000),
        "layer": policy.validate_layer_name(layer) if layer is not None else None,
        "color_index": policy.validate_color_index(color_index, allow_zero=True),
    })
    return _call("add_polyarc", params)


@tool()
def acad_offset(handle: str, distance: float) -> dict[str, Any]:
    """Offset a line, polyline, circle or arc by distance (inches). Positive and negative go to the two sides.
    The offset copies go to model space on the same layer. Returns their handles.
    """
    d = policy.validate_number(distance, "distance", -1e6, 1e6)
    if d == 0:
        raise policy.PolicyError("bad_request", "distance must not be zero.")
    return _call("offset_entity", {"handle": policy.validate_handle(handle), "distance": d})


@tool()
def acad_add_text(
    point: list[float],
    text: str,
    height: float = 0.25,
    layer: str | None = None,
    color_index: int | None = None,
    style: str = "Standard",
) -> dict[str, Any]:
    """Add text (single-line) to model space. point = [x, y], text = string, height in inches.
    Returns the text entity handle.
    """
    params = _drop_none({
        "point": policy.validate_point(point, "point"),
        "text": policy.validate_markup_text(text),
        "height": policy.validate_number(height, "height", 1e-6, 10000),
        "layer": policy.validate_layer_name(layer) if layer else None,
        "color_index": policy.validate_color_index(color_index, allow_zero=True),
        "style": style,  # TODO: validate style name
    })
    return _call("add_text", params)


@tool()
def acad_add_hatch(
    boundary_handle: str,
    pattern: str = "SOLID",
    scale: float = 1.0,
    angle_deg: float = 0.0,
    layer: str | None = None,
    color_index: int | None = None,
) -> dict[str, Any]:
    """Hatch a closed polyline (give its handle). pattern: SOLID or an AutoCAD pattern name such as ANSI31.
    Associative hatch is not supported yet.
    """
    params = _drop_none({
        "boundary_handle": policy.validate_handle(boundary_handle),
        "pattern": policy.validate_pattern(pattern),
        "scale": policy.validate_number(scale, "scale", 1e-6, 1000),
        "angle_deg": policy.validate_number(angle_deg, "angle_deg", -360000, 360000),
        "layer": policy.validate_layer_name(layer) if layer is not None else None,
        "color_index": policy.validate_color_index(color_index, allow_zero=True),
    })
    return _call("add_hatch", params)


# ---------- PDF output ----------

@tool()
def acad_plot_pdf(layout: str, path: str, confirm_outside_root: bool = False) -> dict[str, Any]:
    """Plot a layout to PDF with AutoCAD's own plot engine (DWG To PDF). Absolute .pdf path required.
    If the path is outside the allowed folders, ask the user first, then pass confirm_outside_root=true.
    """
    layout_name = policy.validate_layer_name(layout)
    checked = policy.check_output_path(path, suffixes=(".pdf",), confirm_outside_root=confirm_outside_root)
    return _call("plot_pdf", {"layout": layout_name, "path": str(checked)})


@tool()
def acad_export_sheet_pdf(
    path: str,
    space: str = "model",
    run_label: str = "V1.02",
    title: str = "Capability sheet",
    unit_tests: str = "",
    live_tests: str = "",
    changes: list[str] | None = None,
    layout: str | None = None,
    results_json: str | None = None,
    confirm_outside_root: bool = False,
) -> dict[str, Any]:
    """Render what is drawn (from AutoCAD) to an 8.5 x 11 sheet with the version log in the lower right.

    Writes .pdf (or .png for a preview). The geometry comes from AutoCAD, so the sheet shows the real drawing,
    markups in red included. run_label names the run, e.g. V1.02. Absolute path required.
    """
    checked = policy.check_output_path(path, suffixes=(".pdf", ".png"), confirm_outside_root=confirm_outside_root)
    geometry = _call("get_geometry", {"space": space, "limit": 5000})
    layout_geo = None
    if layout:
        try:
            paper_geo = _call("get_geometry", {"space": layout, "limit": 5000})
            layout_geo = {
                "space": layout,
                "paper_size": paper_geo.get("paper_size"),
                "items": paper_geo.get("items", []),
                "model_items": geometry.get("items", []),
            }
        except RuntimeError as exc:
            # No layout page is better than no sheet. The reason goes to the log and the sheet says so.
            log.warning("sheet: layout '%s' not drawn, sheet has no layout page: %s", layout, exc)
    results = None
    if results_json:
        if not policy.is_allowed(Path(results_json)) and not confirm_outside_root:
            raise policy.PolicyError("outside_allowed_folders", "results_json is outside the allowed folders. Ask the "
                                     "user, then retry with confirm_outside_root=true.")
        try:
            results = json.loads(Path(results_json).read_text(encoding="utf-8")).get("results", [])
        except (OSError, ValueError) as exc:
            log.warning("sheet: could not read results %s: %s", results_json, exc)

    plugin = {}
    try:
        plugin = _call("diagnose", {"log_lines": 0})
    except RuntimeError as exc:
        log.warning("sheet: plugin version unavailable (%s)", exc)

    rows = [
        f"Sheet      {run_label}",
        f"Built      {date_type.today().isoformat()}",
        f"Drawing    {str(plugin.get('active_document', '-'))[:22]}",
        f"Space      {geometry.get('space')} ({geometry.get('count')} items)",
        f"Server     ShimmyCAD MCP {__version__}",
        f"Plugin     ShimmyBridge {plugin.get('plugin_build', '?')}",
        f"AutoCAD    {plugin.get('acad_version', '?')}",
        f"Unit tests {unit_tests or '-'}",
        f"Live tests {live_tests or '-'}",
    ]
    for change in (changes or [])[:4]:
        rows.append(f"+ {str(change)[:34]}")

    from . import sheet

    summary = sheet.render_sheet(
        geometry,
        checked,
        {
            "title": f"ShimmyCAD MCP {run_label} {title}",
            "subtitle": f"{title} · drawn in AutoCAD 2027, read back and marked up",
            "run_label": run_label,
            "log_rows": rows,
        },
        layout_geometry=layout_geo,
        results=results,
    )
    return summary


# ---------- MCP Guide: a build of the sample sheets, run in the background ----------

@tool()
def acad_build_mcp_guide(confirm: bool = False) -> dict[str, Any]:
    """mcp-guide: build the SHIMMYCAD MCP GUIDE, seven 42 x 30 in sample sheets drawn by these tools, saved as DWG
    and PDF. It runs in the background for a few minutes. It creates NEW drawings and takes over AutoCAD, so it needs
    confirm=true: first tell the user to save their work and not to click in AutoCAD during the build.
    """
    if not confirm:
        raise RuntimeError(
            "The guide build creates new drawings and takes over AutoCAD for a few minutes. Ask the user to save "
            "their work and leave AutoCAD alone during the build, then retry with confirm=true."
        )
    _call("get_status")  # fail now, not minutes later, if AutoCAD is not connected
    from . import guide_runner

    return guide_runner.start()


@tool()
def acad_mcp_guide_status() -> dict[str, Any]:
    """How the mcp-guide build is going: running, done (with the PDF and DWG paths) or failed. Does not touch AutoCAD."""
    from . import guide_runner

    return guide_runner.status()


@mcp.prompt(name="mcp-check", title="Check the AutoCAD connection")
def mcp_check_prompt() -> str:
    """Check that Claude can reach AutoCAD, and which drawing and versions it sees. Changes nothing."""
    return (
        "Run the ShimmyCAD mcp-check. Only read: change, save, open and switch nothing.\n"
        "1. Call acad_ping. If it fails, say why, help me connect (open AutoCAD, NETLOAD ShimmyBridge.dll, type "
        "SHIMMYSTART in one window) and stop.\n"
        "2. Call acad_status, acad_list_open_drawings and acad_diagnostics with log_lines=0.\n"
        "3. Report, briefly: whether AutoCAD replied; the active CAD file name and the other open drawings; where Save "
        "would write (save_target); the AutoCAD version; the MCP server version; and the plugin build.\n"
        "4. Warn me first if the server version and the version at the start of plugin_build differ, or if "
        "acad_status has no save_target: that older plugin can save one drawing over another, so do not use "
        "acad_save or close with save.\n"
        "5. Other AutoCAD windows share one connection file: you see only the window that ran SHIMMYSTART last. "
        "Ask me to confirm that this is the drawing to work in."
    )


@mcp.prompt(name="mcp-guide", title="Build the MCP Guide")
def mcp_guide_prompt() -> str:
    """Build the sample sheets that show what these tools can do. A good first test."""
    return (
        "Run the ShimmyCAD mcp-guide.\n"
        "1. Call acad_ping and acad_status. If AutoCAD is not connected, help me connect and stop. Then start this "
        "chat's project if it has none (acad_project_status, ask me, acad_start_project): the guide is saved in it.\n"
        "2. Tell me the build creates new drawings and takes over AutoCAD. Ask me to save my work and not to click "
        "in AutoCAD until it finishes. Wait for my yes.\n"
        "3. Call acad_build_mcp_guide with confirm=true, then tell me to come back after a quick coffee break. "
        "Do not call other AutoCAD tools while it runs.\n"
        "4. When I come back, call acad_mcp_guide_status. If it is done, give me the PDF path and ask me to open it "
        "and check it by eye. If it failed, report the recent log lines and do not retry without asking."
    )


from . import stubs  # noqa: E402,F401  (registers the untested stub tools in their own group)


def main() -> None:
    shimmy_log.setup_logging()
    log.info("starting shimmycad-mcp MCP server %s", __version__)
    mcp.run()
