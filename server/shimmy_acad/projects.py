"""Project folders: one per chat, inside a main folder the user chooses once.

An MCP server is not told when a chat starts, and chats can share one running server. So there is no "current
project" here: each chat starts its own project and passes its project_id with every tool call that needs one.
The main folder and the list of projects are remembered in projects.json, outside any project folder.
"""

from __future__ import annotations

import json
import os
import re
import secrets
from datetime import date
from pathlib import Path
from typing import Any

from . import log as shimmy_log, policy

FORBIDDEN_NAME_CHARS = set('<>:"/\\|?*')
RESERVED_NAMES = {"CON", "PRN", "AUX", "NUL", *(f"{p}{n}" for p in ("COM", "LPT") for n in range(1, 10))}
MAX_NAME = 100


def settings_file() -> Path:
    return shimmy_log.log_dir().parent / "projects.json"


def _load() -> dict[str, Any]:
    path = settings_file()
    if not path.is_file():
        return {"main_folder": None, "projects": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return {"main_folder": data.get("main_folder"), "projects": dict(data.get("projects", {}))}
    except (OSError, ValueError, AttributeError) as exc:
        raise policy.PolicyError("bad_settings", f"The project settings file cannot be read: {path} ({exc}).") from exc


def _save(data: dict[str, Any]) -> None:
    path = settings_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(temporary, path)


def main_folder() -> Path | None:
    value = _load()["main_folder"]
    return Path(value) if value else None


def default_name(today: date | None = None) -> str:
    return f"Project_{today or date.today():%y%m%d}"


def validate_name(name: str) -> str:
    """One folder name, in whatever convention the user likes."""
    text = name.strip() if isinstance(name, str) else ""
    if not text or len(text) > MAX_NAME:
        raise policy.PolicyError("bad_request", f"A project name must be 1 to {MAX_NAME} characters.")
    if any(c in FORBIDDEN_NAME_CHARS or ord(c) < 32 for c in text):
        raise policy.PolicyError("bad_request", 'A project name is one folder name: it cannot hold < > : " / \\ | ? *')
    if text.endswith(".") or text.split(".")[0].upper() in RESERVED_NAMES:
        raise policy.PolicyError("bad_request", f"Windows does not allow the folder name '{text}'.")
    return text


def suggested_main_folder() -> str | None:
    """The drawing folder chosen when the extension was installed, offered as the first suggestion."""
    return next((p.strip().strip('"') for p in os.environ.get("SHIMMY_ALLOWED_ROOTS", "").split(";") if p.strip()), None)


def status() -> dict[str, Any]:
    """What to tell a chat before it starts a project. Project names only: another chat's ID is never listed."""
    folder = main_folder()
    existing = sorted(p.name for p in folder.iterdir() if p.is_dir()) if folder and folder.is_dir() else []
    return {
        "main_folder": str(folder) if folder else None,
        "main_folder_exists": bool(folder and folder.is_dir()),
        "suggested_main_folder": None if folder else suggested_main_folder(),
        "default_project_name": default_name(),
        "existing_projects": existing[-30:],
    }


def set_main_folder(path: str) -> Path:
    if not isinstance(path, str) or not path.strip() or "\x00" in path:
        raise policy.PolicyError("bad_request", "Path is empty or has an invalid character.")
    folder = Path(path.strip().strip('"'))
    if not folder.is_absolute():
        raise policy.PolicyError("bad_request", "The main project folder must be a full path.")
    folder = folder.resolve()
    if folder == Path(folder.anchor) or folder == Path.home().resolve():
        raise policy.PolicyError("bad_request", "Choose a folder for projects, not a whole drive or your user folder.")
    if not folder.is_dir():
        if not folder.parent.is_dir():
            raise policy.PolicyError("not_found", f"The folder it would go in does not exist: {folder.parent}")
        folder.mkdir()
    data = _load()
    data["main_folder"] = str(folder)
    _save(data)
    return folder


def _require_main_folder() -> Path:
    folder = main_folder()
    if folder is None or not folder.is_dir():
        raise policy.PolicyError(
            "no_main_folder",
            "No main project folder is set, or it is missing. Ask the user where project folders should go, then call "
            "acad_set_projects_folder with confirm=true.")
    return folder.resolve()


def _new_entry(data: dict[str, Any], folder: Path) -> str:
    for project_id, saved in data["projects"].items():
        if Path(saved) == folder:
            return project_id
    project_id = secrets.token_hex(4)
    data["projects"][project_id] = str(folder)
    return project_id


def start(name: str | None = None, resume: bool = False) -> dict[str, Any]:
    root = _require_main_folder()
    if name is None or not str(name).strip():
        if resume:
            raise policy.PolicyError("bad_request", "Give the name of the project to continue.")
        base = default_name()
        folder = root / base
        number = 2
        while folder.exists():
            folder = root / f"{base}_{number:02d}"
            number += 1
        folder.mkdir()
    else:
        folder = root / validate_name(name)
        if resume:
            if not folder.is_dir():
                raise policy.PolicyError("not_found", f"There is no project folder '{folder.name}' to continue.")
        elif folder.exists():
            raise policy.PolicyError(
                "exists", f"'{folder.name}' already exists. Ask the user: continue it (resume=true), or use another name?")
        else:
            folder.mkdir()
    folder = folder.resolve()
    if folder.parent != root:
        raise policy.PolicyError("bad_request", "The project folder must sit directly inside the main project folder.")
    data = _load()
    project_id = _new_entry(data, folder)
    _save(data)
    return {"project_id": project_id, "name": folder.name, "folder": str(folder)}


def folder_for(project_id: str) -> Path:
    """The folder of a chat's project. Refuses, with what to do next, if there is none."""
    how = ("Start one for this chat: call acad_project_status, ask the user for a project name (offer the default), "
           "then call acad_start_project and pass its project_id. Do not use another chat's ID.")
    if not isinstance(project_id, str) or not re.fullmatch(r"[0-9a-f]{8}", project_id.strip()):
        raise policy.PolicyError("no_project", f"This tool needs this chat's project_id. {how}")
    saved = _load()["projects"].get(project_id.strip())
    if saved is None:
        raise policy.PolicyError("no_project", f"There is no project with that ID. {how}")
    folder = Path(saved)
    if not folder.is_dir():
        raise policy.PolicyError("no_project", f"The project folder is missing: {folder}. {how}")
    return folder.resolve()


def rename(project_id: str, new_name: str, open_files: list[str]) -> dict[str, Any]:
    folder = folder_for(project_id)
    target = folder.parent / validate_name(new_name)
    if any(policy.is_inside(Path(f), folder) for f in open_files if Path(f).is_absolute()):
        raise policy.PolicyError("in_use", "A drawing in this project is open in AutoCAD. Close it, then rename.")
    if target.exists() and target.name.lower() != folder.name.lower():
        raise policy.PolicyError("exists", f"'{target.name}' already exists.")
    folder.rename(target)
    data = _load()
    data["projects"][project_id.strip()] = str(target.resolve())
    _save(data)
    return {"project_id": project_id.strip(), "name": target.name, "folder": str(target.resolve())}
